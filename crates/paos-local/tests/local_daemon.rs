#![cfg(target_os = "linux")]
#![forbid(unsafe_code)]

use nix::sys::signal::{kill, Signal};
use nix::unistd::Pid;
use paos_core::Core;
use serde_json::{json, Value};
use std::fs::{self, DirBuilder, OpenOptions};
use std::io::{self, Read, Write};
use std::os::unix::fs::{DirBuilderExt, OpenOptionsExt, PermissionsExt};
use std::os::unix::net::UnixStream;
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::thread;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

const GRANT_ID: &str = "grant:linux-test";
const RUN_ID: &str = "run:linux-test";
const PREFIX_BOUND: usize = 16_384;
const IO_TIMEOUT: Duration = Duration::from_secs(4);
static NEXT_FIXTURE: AtomicUsize = AtomicUsize::new(0);

struct Fixture {
    dir: PathBuf,
    db: PathBuf,
    socket: PathBuf,
    child: Option<Child>,
}

impl Fixture {
    fn start() -> Self {
        let mut fixture = Self::prepare();
        fixture.start_process();
        fixture
    }

    fn prepare() -> Self {
        let base = std::env::temp_dir().canonicalize().unwrap();
        let dir = loop {
            let n = NEXT_FIXTURE.fetch_add(1, Ordering::Relaxed);
            let candidate = base.join(format!("paos-local-{}-{n}", std::process::id()));
            match DirBuilder::new().mode(0o700).create(&candidate) {
                Ok(()) => break candidate,
                Err(error) if error.kind() == io::ErrorKind::AlreadyExists => continue,
                Err(error) => panic!("create fixture directory: {error}"),
            }
        };
        let fixture = Self {
            db: dir.join("pilot.db"),
            socket: dir.join("local.sock"),
            dir,
            child: None,
        };

        OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(0o600)
            .open(&fixture.db)
            .unwrap();
        {
            let mut core = Core::open(&fixture.db).unwrap();
            core.bootstrap_demo().unwrap();
            core.issue_demo_grant(GRANT_ID, now(), 300, 1).unwrap();
        }

        let prepared = Command::new(env!("CARGO_BIN_EXE_paos-locald"))
            .arg("prepare")
            .arg(&fixture.db)
            .arg(RUN_ID)
            .output()
            .unwrap();
        assert!(
            prepared.status.success(),
            "{}",
            String::from_utf8_lossy(&prepared.stderr)
        );

        fixture
    }

    fn serve_command(&self) -> Command {
        let mut command = Command::new(env!("CARGO_BIN_EXE_paos-locald"));
        command
            .arg("serve")
            .arg(&self.db)
            .arg(&self.socket)
            .stdin(Stdio::null())
            .stdout(Stdio::null());
        command
    }

    fn start_process(&mut self) {
        self.child = Some(self.serve_command().spawn().unwrap());

        let ready_by = Instant::now() + IO_TIMEOUT;
        loop {
            let child = self.child.as_mut().unwrap();
            if let Some(status) = child.try_wait().unwrap() {
                panic!("daemon exited before accepting connections: {status}");
            }
            if let Ok(metadata) = fs::symlink_metadata(&self.socket) {
                if metadata.permissions().mode() & 0o777 == 0o600 {
                    break;
                }
            }
            assert!(
                Instant::now() < ready_by,
                "daemon socket did not become ready"
            );
            thread::sleep(Duration::from_millis(10));
        }
    }

    fn startup_error(&mut self) -> String {
        self.child = Some(
            self.serve_command()
                .env("LC_ALL", "C")
                .stderr(Stdio::piped())
                .spawn()
                .unwrap(),
        );
        let deadline = Instant::now() + IO_TIMEOUT;
        loop {
            if let Some(status) = self.child.as_mut().unwrap().try_wait().unwrap() {
                assert!(
                    !status.success(),
                    "daemon unexpectedly accepted the fixture"
                );
                let output = self.child.take().unwrap().wait_with_output().unwrap();
                return String::from_utf8(output.stderr).unwrap();
            }
            assert!(Instant::now() < deadline, "daemon did not reject startup");
            thread::sleep(Duration::from_millis(10));
        }
    }

    fn restart(&mut self) {
        let child = self.child.as_mut().unwrap();
        kill(
            Pid::from_raw(child.id().try_into().unwrap()),
            Signal::SIGTERM,
        )
        .unwrap();
        let deadline = Instant::now() + Duration::from_secs(6);
        loop {
            if let Some(status) = child.try_wait().unwrap() {
                assert!(status.success(), "daemon shutdown failed: {status}");
                break;
            }
            assert!(
                Instant::now() < deadline,
                "daemon did not stop within its shutdown budget"
            );
            thread::sleep(Duration::from_millis(10));
        }
        self.child = None;
        assert!(
            !self.socket.exists(),
            "orderly shutdown left the socket behind"
        );
        self.start_process();
    }

    fn connect(&self) -> UnixStream {
        let mut stream = UnixStream::connect(&self.socket).unwrap();
        stream.set_read_timeout(Some(IO_TIMEOUT)).unwrap();
        stream.set_write_timeout(Some(IO_TIMEOUT)).unwrap();
        send(
            &mut stream,
            &json!({
                "kind": "hello",
                "profile": "paos-local-mock",
                "protocol_version": "0.1",
                "required_features": ["capability.invoke"],
            }),
        );
        let ack = receive(&mut stream).unwrap();
        assert_eq!(
            ack,
            json!({
                "kind": "hello-ack",
                "profile": "paos-local-mock",
                "protocol_version": "0.1",
                "features": ["capability.invoke"],
            })
        );
        stream
    }

    fn status(&self) -> Value {
        Core::read_status(&self.db).unwrap()
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        if let Some(child) = &mut self.child {
            let _ = child.kill();
            let _ = child.wait();
        }
        let _ = fs::remove_dir_all(&self.dir);
    }
}

fn now() -> i64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_secs()
        .try_into()
        .unwrap()
}

fn request(id: &str) -> Value {
    let fixture: Value = serde_json::from_str(include_str!(
        "../../../spec/proposals/wp-002-envelope-examples.json"
    ))
    .unwrap();
    let mut request = fixture["messages"]["invoke-request"].clone();
    request["id"] = json!(id);
    request["body"]["grant_id"] = json!(GRANT_ID);
    request["body"]["run_id"] = json!(RUN_ID);
    request
}

fn send(stream: &mut UnixStream, message: &Value) {
    let payload = serde_json::to_vec(message).unwrap();
    let len = u32::try_from(payload.len()).unwrap();
    stream.write_all(&len.to_be_bytes()).unwrap();
    stream.write_all(&payload).unwrap();
}

fn receive(stream: &mut UnixStream) -> io::Result<Value> {
    let mut prefix = [0; 4];
    stream.read_exact(&mut prefix)?;
    let length = u32::from_be_bytes(prefix) as usize;
    assert!(
        (1..=PREFIX_BOUND).contains(&length),
        "daemon returned an invalid frame length: {length}"
    );
    let mut payload = vec![0; length];
    stream.read_exact(&mut payload)?;
    serde_json::from_slice(&payload)
        .map_err(|error| io::Error::new(io::ErrorKind::InvalidData, error))
}

fn assert_reply_matches(request: &Value, reply: &Value) {
    assert_eq!(reply["message_type"], "response");
    assert_eq!(reply["method"], request["method"]);
    assert_eq!(reply["correlation_id"], request["correlation_id"]);
    assert_eq!(reply["domain_id"], request["domain_id"]);
    assert_eq!(reply["sender_id"], request["recipient_id"]);
    assert_eq!(reply["recipient_id"], request["sender_id"]);
}

#[test]
fn authorized_invocation_replays_durably_and_denies_after_revocation() {
    let mut fixture = Fixture::start();
    let request_one = request("msg:linux-first");
    let first = {
        let mut stream = fixture.connect();
        send(&mut stream, &request_one);
        receive(&mut stream).unwrap()
    };
    assert_reply_matches(&request_one, &first);
    let mut receipt = first["body"]["result"].clone();
    assert_eq!(
        receipt["invocation_id"],
        request_one["body"]["invocation_id"]
    );
    assert_eq!(receipt["run_id"], RUN_ID);
    assert_eq!(receipt["result"]["temperature"], json!(25.3));
    assert_eq!(receipt["result"]["simulated"], true);
    assert_eq!(receipt["replayed"], false);

    fixture.restart();
    let request_two = request("msg:linux-retry");
    let replay = {
        let mut stream = fixture.connect();
        send(&mut stream, &request_two);
        receive(&mut stream).unwrap()
    };
    assert_reply_matches(&request_two, &replay);
    receipt["replayed"] = json!(true);
    assert_eq!(replay["body"]["result"], receipt);
    assert_eq!(fixture.status()["completed_invocations"], 1);
    assert_eq!(fixture.status()["consumed_calls"], 1);

    Core::open(&fixture.db)
        .unwrap()
        .revoke_demo_grant(GRANT_ID, now())
        .unwrap();
    let request_three = request("msg:linux-after-revoke");
    let denied = {
        let mut stream = fixture.connect();
        send(&mut stream, &request_three);
        receive(&mut stream).unwrap()
    };
    assert_reply_matches(&request_three, &denied);
    assert_eq!(denied["body"]["error"]["code"], "REVOKED");
    assert_eq!(
        denied["body"]["error"]["correlation_id"],
        request_three["correlation_id"]
    );
    assert!(denied["body"].get("result").is_none());
    assert_eq!(fixture.status()["completed_invocations"], 1);
    assert_eq!(fixture.status()["consumed_calls"], 1);
}

#[test]
fn invalid_routes_and_administrative_methods_never_dispatch() {
    let fixture = Fixture::start();
    for (field, value) in [
        ("sender_id", "principal:demo-operator"),
        ("domain_id", "domain:unbound"),
        ("method", "grant.issue"),
        ("method", "grant.revoke"),
    ] {
        let mut stream = fixture.connect();
        let mut request = request("msg:linux-denied");
        request[field] = json!(value);
        send(&mut stream, &request);

        match receive(&mut stream) {
            Ok(response) => {
                let body = &response["body"];
                assert!(body.get("result").is_none(), "{response}");
                assert!(
                    matches!(
                        body["error"]["code"].as_str(),
                        Some(
                            "UNAUTHENTICATED"
                                | "PERMISSION_DENIED"
                                | "UNSUPPORTED"
                                | "INVALID_ARGUMENT"
                        )
                    ),
                    "expected a denial for {field}={value}, received {response}"
                );
            }
            Err(error) => assert!(
                matches!(
                    error.kind(),
                    io::ErrorKind::UnexpectedEof | io::ErrorKind::ConnectionReset
                ),
                "expected an error or connection close for {field}={value}, got {error}"
            ),
        }
    }
    let status = fixture.status();
    assert_eq!(status["grants"], 1);
    assert_eq!(status["revoked_grants"], 0);
    assert_eq!(status["completed_invocations"], 0);
    assert_eq!(status["consumed_calls"], 0);
}

#[test]
fn operator_client_calls_the_background_process() {
    let fixture = Fixture::start();
    for replayed in [false, true] {
        let output = Command::new(env!("CARGO_BIN_EXE_paos-locald"))
            .arg("call")
            .arg(&fixture.socket)
            .args([GRANT_ID, RUN_ID, "inv:client-test", "key:client-test"])
            .output()
            .unwrap();
        assert!(
            output.status.success(),
            "{}",
            String::from_utf8_lossy(&output.stderr)
        );
        let receipt: Value = serde_json::from_slice(&output.stdout).unwrap();
        assert_eq!(receipt["invocation_id"], "inv:client-test");
        assert_eq!(receipt["run_id"], RUN_ID);
        assert_eq!(receipt["replayed"], replayed);
    }
    assert_eq!(fixture.status()["consumed_calls"], 1);
}

#[test]
fn startup_leaves_an_occupied_socket_path_untouched() {
    let mut fixture = Fixture::prepare();
    let marker = b"stand-in for an existing operator file\n";
    fs::write(&fixture.socket, marker).unwrap();

    let diagnostic = fixture.startup_error();
    assert!(
        diagnostic.contains("Address already in use"),
        "{diagnostic}"
    );
    assert!(fs::symlink_metadata(&fixture.socket).unwrap().is_file());
    assert_eq!(fs::read(&fixture.socket).unwrap(), marker);
}

#[test]
fn startup_rejects_exposed_storage_without_creating_a_socket() {
    let mut fixture = Fixture::prepare();
    fs::set_permissions(&fixture.db, fs::Permissions::from_mode(0o644)).unwrap();
    assert_eq!(fixture.startup_error().trim(), "PERMISSION_DENIED");
    assert!(!fixture.socket.exists());

    fs::set_permissions(&fixture.db, fs::Permissions::from_mode(0o600)).unwrap();
    fs::set_permissions(&fixture.dir, fs::Permissions::from_mode(0o755)).unwrap();
    assert_eq!(fixture.startup_error().trim(), "PERMISSION_DENIED");
    assert!(!fixture.socket.exists());
}
