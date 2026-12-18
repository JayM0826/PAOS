#![cfg(target_os = "linux")]
#![forbid(unsafe_code)]

use nix::sys::signal::{kill, Signal};
use nix::sys::socket::{getsockopt, sockopt};
use nix::unistd::Pid;
use paos_core::Core;
use rusqlite::Connection;
use serde_json::{json, Value};
use std::fs::{self, DirBuilder, OpenOptions};
use std::io::{self, Read, Write};
use std::net::Shutdown;
use std::os::fd::AsFd;
use std::os::unix::fs::{DirBuilderExt, FileTypeExt, MetadataExt, OpenOptionsExt, PermissionsExt};
use std::os::unix::net::UnixStream;
use std::os::unix::process::ExitStatusExt;
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::mpsc;
use std::thread;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};
use time::{format_description::well_known::Rfc3339, OffsetDateTime};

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
        Self::start_with_max_calls(1)
    }

    fn start_with_max_calls(max_calls: i64) -> Self {
        let mut fixture = Self::prepare_with_max_calls(max_calls);
        fixture.start_process();
        fixture
    }

    fn prepare() -> Self {
        Self::prepare_with_max_calls(1)
    }

    fn prepare_with_max_calls(max_calls: i64) -> Self {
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
            core.issue_demo_grant(GRANT_ID, now(), 300, max_calls)
                .unwrap();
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
        self.stop();
        self.start_process();
    }

    fn stop(&mut self) {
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

    fn client_command(&self) -> Command {
        let mut command = Command::new(env!("CARGO_BIN_EXE_paos-locald"));
        command.arg("call").arg(&self.socket).args([
            GRANT_ID,
            RUN_ID,
            "inv:client-test",
            "key:client-test",
        ]);
        command
    }
}

#[test]
fn shutdown_closes_idle_sessions_before_the_read_timeout() {
    let mut fixture = Fixture::start();
    let mut idle_session = fixture.connect();
    let started = Instant::now();

    fixture.stop();

    assert!(
        started.elapsed() < Duration::from_secs(2),
        "shutdown waited for an idle session timeout: {:?}",
        started.elapsed()
    );
    let mut byte = [0; 1];
    assert_eq!(idle_session.read(&mut byte).unwrap(), 0);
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
    let sent_at = OffsetDateTime::now_utc().format(&Rfc3339).unwrap();
    request_at(id, &sent_at)
}

fn request_at(id: &str, sent_at: &str) -> Value {
    let fixture: Value = serde_json::from_str(include_str!(
        "../../../spec/proposals/wp-002-envelope-examples.json"
    ))
    .unwrap();
    let mut request = fixture["messages"]["invoke-request"].clone();
    request["id"] = json!(id);
    request["sent_at"] = json!(sent_at);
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
fn stale_and_future_messages_are_rejected_before_quota_or_dispatch() {
    let mut fixture = Fixture::start();
    let audit_before = Core::read_audit_page(&fixture.db, 0, 100).unwrap()["events"]
        .as_array()
        .unwrap()
        .len();
    let now = OffsetDateTime::now_utc();
    let stale_at = (now - time::Duration::seconds(40))
        .format(&Rfc3339)
        .unwrap();
    let future_at = (now + time::Duration::seconds(10))
        .format(&Rfc3339)
        .unwrap();

    for (id, sent_at) in [
        ("msg:stale", stale_at.as_str()),
        ("msg:future", future_at.as_str()),
    ] {
        let request = request_at(id, sent_at);
        let mut stream = fixture.connect();
        send(&mut stream, &request);
        let reply = receive(&mut stream).unwrap();
        assert_reply_matches(&request, &reply);
        assert_eq!(reply["body"]["error"]["code"], "INVALID_ARGUMENT");
        assert_eq!(reply["body"]["error"]["retryable"], false);
        assert_eq!(fixture.status()["completed_invocations"], 0);
        assert_eq!(fixture.status()["consumed_calls"], 0);
    }

    let events = Core::read_audit_page(&fixture.db, 0, 100).unwrap()["events"].clone();
    let transport_events = events
        .as_array()
        .unwrap()
        .iter()
        .filter(|event| event["action"] == "transport.request.reject")
        .collect::<Vec<_>>();
    assert_eq!(transport_events.len(), 2);
    assert_eq!(events.as_array().unwrap().len(), audit_before + 2);
    assert_eq!(transport_events[0]["request_id"], "msg:stale");
    assert_eq!(transport_events[0]["outcome"], "STALE");
    assert_eq!(transport_events[1]["request_id"], "msg:future");
    assert_eq!(transport_events[1]["outcome"], "FUTURE");
    for event in &transport_events {
        assert_eq!(event["actor_id"], "principal:demo-agent");
        assert_eq!(event["domain_id"], "domain:demo");
        assert_eq!(event["action"], "transport.request.reject");
        assert!(event.get("grant_id").is_none());
        assert!(event.get("arguments").is_none());
        assert!(event.get("temperature").is_none());
    }
    let mut exported = Vec::new();
    Core::write_audit_export(&fixture.db, &mut exported).unwrap();
    let exported: Value = serde_json::from_slice(&exported).unwrap();
    let exported_transport_events = exported["events"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|event| event["action"] == "transport.request.reject")
        .count();
    assert_eq!(exported_transport_events, 2);
    let invocation_rows: i64 = Connection::open(&fixture.db)
        .unwrap()
        .query_row("SELECT count(*) FROM invocations", [], |row| row.get(0))
        .unwrap();
    assert_eq!(invocation_rows, 0);

    fixture.restart();
    let after_reopen = Core::read_audit_page(&fixture.db, 0, 100).unwrap()["events"].clone();
    assert_eq!(after_reopen, events);

    // The same logical invocation can proceed with a fresh message timestamp;
    // rejected messages did not claim its idempotency binding or consume quota.
    let request = request("msg:fresh-after-rejection");
    let mut stream = fixture.connect();
    send(&mut stream, &request);
    let reply = receive(&mut stream).unwrap();
    assert_reply_matches(&request, &reply);
    assert_eq!(
        reply["body"]["result"]["invocation_id"],
        request["body"]["invocation_id"]
    );
    assert_eq!(fixture.status()["completed_invocations"], 1);
    assert_eq!(fixture.status()["consumed_calls"], 1);
}

#[test]
fn transport_rejection_audit_failure_fails_closed() {
    let fixture = Fixture::start();
    Connection::open(&fixture.db)
        .unwrap()
        .execute_batch(
            "CREATE TRIGGER fail_transport_rejection_audit
             BEFORE INSERT ON audit
             WHEN NEW.action='transport.request.reject'
             BEGIN SELECT RAISE(ABORT,'forced audit failure'); END",
        )
        .unwrap();

    let stale_at = (OffsetDateTime::now_utc() - time::Duration::seconds(40))
        .format(&Rfc3339)
        .unwrap();
    let request = request_at("msg:audit-write-failure", &stale_at);
    let mut stream = fixture.connect();
    send(&mut stream, &request);
    let reply = receive(&mut stream).unwrap();
    assert_reply_matches(&request, &reply);
    assert_eq!(reply["body"]["error"]["code"], "UNAVAILABLE");
    assert_eq!(reply["body"]["error"]["retryable"], true);
    assert_eq!(fixture.status()["completed_invocations"], 0);
    assert_eq!(fixture.status()["consumed_calls"], 0);
    let invocation_rows: i64 = Connection::open(&fixture.db)
        .unwrap()
        .query_row("SELECT count(*) FROM invocations", [], |row| row.get(0))
        .unwrap();
    assert_eq!(invocation_rows, 0);
    let transport_events = Core::read_audit_page(&fixture.db, 0, 100).unwrap()["events"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|event| event["action"] == "transport.request.reject")
        .count();
    assert_eq!(transport_events, 0);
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
        .prepare_local_run("run:over-quota")
        .unwrap();
    let mut over_quota = request("msg:linux-over-quota");
    over_quota["body"]["run_id"] = json!("run:over-quota");
    over_quota["body"]["invocation_id"] = json!("inv:over-quota");
    over_quota["body"]["idempotency_key"] = json!("key:over-quota");
    let denied = {
        let mut stream = fixture.connect();
        send(&mut stream, &over_quota);
        receive(&mut stream).unwrap()
    };
    assert_reply_matches(&over_quota, &denied);
    assert_eq!(denied["body"]["error"]["code"], "RESOURCE_EXHAUSTED");
    assert_eq!(denied["body"]["error"]["retryable"], false);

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
fn established_session_rechecks_grant_after_revocation() {
    let fixture = Fixture::start_with_max_calls(2);
    let mut stream = fixture.connect();

    let first_request = request("msg:session-before-revoke");
    send(&mut stream, &first_request);
    let first_reply = receive(&mut stream).unwrap();
    assert_reply_matches(&first_request, &first_reply);
    assert!(first_reply["body"].get("result").is_some());
    assert_eq!(fixture.status()["completed_invocations"], 1);
    assert_eq!(fixture.status()["consumed_calls"], 1);

    Core::open(&fixture.db)
        .unwrap()
        .revoke_demo_grant(GRANT_ID, now())
        .unwrap();

    let mut second_request = request("msg:session-after-revoke");
    second_request["body"]["invocation_id"] = json!("inv:session-after-revoke");
    second_request["body"]["idempotency_key"] = json!("key:session-after-revoke");
    send(&mut stream, &second_request);
    let second_reply = receive(&mut stream).unwrap();
    assert_reply_matches(&second_request, &second_reply);
    assert_eq!(second_reply["body"]["error"]["code"], "REVOKED");
    assert_eq!(second_reply["body"]["error"]["retryable"], false);
    assert_eq!(fixture.status()["completed_invocations"], 1);
    assert_eq!(fixture.status()["consumed_calls"], 1);
}

#[test]
fn same_uid_child_inherits_the_session_but_revocation_still_applies() {
    const CHILD_PHASE: &str = "PAOS_TEST_INHERITED_SOCKET_PHASE";
    if let Ok(phase) = std::env::var(CHILD_PHASE) {
        // The test harness receives only the connected socket on stdin. Use
        // the existing session directly, without connecting or sending hello.
        let mut stream = UnixStream::from(io::stdin().as_fd().try_clone_to_owned().unwrap());
        let server = getsockopt(&stream, sockopt::PeerCredentials).unwrap();
        assert_eq!(server.uid(), nix::unistd::geteuid().as_raw());
        let replay = match phase.as_str() {
            "replay" => true,
            "revoked" => false,
            _ => panic!("unexpected inherited socket test phase"),
        };
        let message = request(&format!("msg:inherited-{phase}"));
        send(&mut stream, &message);
        let reply = receive(&mut stream).unwrap();
        assert_reply_matches(&message, &reply);
        if replay {
            let receipt = &reply["body"]["result"];
            assert_eq!(receipt["replayed"], true);
            assert_eq!(receipt["run_id"], RUN_ID);
            assert_eq!(receipt["invocation_id"], message["body"]["invocation_id"]);
        } else {
            assert_eq!(reply["body"]["error"]["code"], "REVOKED");
            assert!(reply["body"].get("result").is_none());
        }
        return;
    }

    let fixture = Fixture::start();
    let mut stream = fixture.connect();
    let first = request("msg:parent");
    send(&mut stream, &first);
    let reply = receive(&mut stream).unwrap();
    assert_reply_matches(&first, &reply);
    assert_eq!(reply["body"]["result"]["replayed"], false);

    let hand_off = |phase: &str| {
        let child = Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "same_uid_child_inherits_the_session_but_revocation_still_applies",
            ])
            .env(CHILD_PHASE, phase)
            .stdin(Stdio::from(stream.as_fd().try_clone_to_owned().unwrap()))
            .output()
            .unwrap();
        assert!(
            child.status.success(),
            "{phase}: {}{}",
            String::from_utf8_lossy(&child.stdout),
            String::from_utf8_lossy(&child.stderr)
        );
    };
    hand_off("replay");
    Core::open_existing(&fixture.db)
        .unwrap()
        .revoke_demo_grant(GRANT_ID, now())
        .unwrap();
    hand_off("revoked");

    let status = fixture.status();
    assert_eq!(status["completed_invocations"], 1);
    assert_eq!(status["consumed_calls"], 1);
    let audit = Core::read_audit_page(&fixture.db, 0, 10).unwrap();
    let events = audit["events"].as_array().unwrap();
    assert_eq!(events.len(), 6);
    assert_eq!(events[3]["action"], "invocation.replay");
    assert_eq!(events[4]["action"], "grant.revoke");
    assert_eq!(events[5]["action"], "invocation.deny");
    assert_eq!(events[5]["outcome"], "REVOKED");
}

#[test]
fn invocation_retries_after_daemon_is_killed_before_acquiring_database_writer() {
    let mut fixture = Fixture::start();
    let initial_status = fixture.status();
    let live_socket = fs::symlink_metadata(&fixture.socket).unwrap();
    assert!(live_socket.file_type().is_socket());

    let blocker = Connection::open(&fixture.db).unwrap();
    blocker.execute_batch("BEGIN IMMEDIATE").unwrap();
    let streams = [fixture.connect(), fixture.connect()];
    let requests = [request("msg:crash-first"), request("msg:crash-second")];
    let started = Instant::now();
    thread::scope(|scope| {
        let (responses, pending) = mpsc::channel();
        for (index, (mut stream, request)) in streams.into_iter().zip(&requests).enumerate() {
            let responses = responses.clone();
            scope.spawn(move || {
                send(&mut stream, request);
                let _ = responses.send((index, receive(&mut stream)));
            });
        }
        drop(responses);

        // The refused request proves its peer owns the dispatch mutex. The
        // independently held SQLite writer prevents either request from committing.
        let (refused, reply) = pending
            .recv_timeout(Duration::from_secs(2))
            .expect("one request must be refused before SQLite's writer timeout");
        let reply = reply.unwrap();
        assert_reply_matches(&requests[refused], &reply);
        assert_eq!(reply["body"]["error"]["code"], "RESOURCE_EXHAUSTED");
        assert_eq!(reply["body"]["error"]["retryable"], true);

        let child = fixture.child.as_mut().unwrap();
        child.kill().unwrap();
        let status = child.wait().unwrap();
        assert_eq!(status.signal(), Some(Signal::SIGKILL as i32));
        assert!(started.elapsed() < Duration::from_secs(3));
        fixture.child = None;
        let (interrupted, reply) = pending.recv_timeout(IO_TIMEOUT).unwrap();
        assert_ne!(interrupted, refused);
        let error = reply.expect_err("the interrupted request must lose its connection");
        assert!(matches!(
            error.kind(),
            io::ErrorKind::UnexpectedEof | io::ErrorKind::ConnectionReset
        ));
    });

    blocker.execute_batch("ROLLBACK").unwrap();
    drop(blocker);
    assert_eq!(fixture.status(), initial_status);

    let stale_socket = fs::symlink_metadata(&fixture.socket).unwrap();
    assert!(stale_socket.file_type().is_socket());
    assert_eq!(
        (stale_socket.dev(), stale_socket.ino(), stale_socket.uid()),
        (live_socket.dev(), live_socket.ino(), live_socket.uid())
    );
    fs::remove_file(&fixture.socket).unwrap();
    fixture.start_process();

    let retry = request("msg:crash-retry");
    let mut stream = fixture.connect();
    send(&mut stream, &retry);
    let reply = receive(&mut stream).unwrap();
    assert_reply_matches(&retry, &reply);
    let mut receipt = reply["body"]["result"].clone();
    assert_eq!(receipt["invocation_id"], retry["body"]["invocation_id"]);
    assert_eq!(receipt["run_id"], RUN_ID);
    assert_eq!(receipt["result"]["temperature"], json!(25.3));
    assert_eq!(receipt["replayed"], false);

    let replay = request("msg:crash-replay");
    send(&mut stream, &replay);
    let reply = receive(&mut stream).unwrap();
    assert_reply_matches(&replay, &reply);
    receipt["replayed"] = json!(true);
    assert_eq!(reply["body"]["result"], receipt);
    assert_eq!(fixture.status()["completed_invocations"], 1);
    assert_eq!(fixture.status()["consumed_calls"], 1);
}

#[test]
fn committed_invocation_replays_after_client_loses_socket_reply() {
    let mut fixture = Fixture::start();
    let original = request("msg:lost-socket-reply");
    let mut stream = fixture.connect();

    // Keep the request direction open and disable reply delivery before sending.
    stream.shutdown(Shutdown::Read).unwrap();
    send(&mut stream, &original);
    assert_eq!(stream.read(&mut [0]).unwrap(), 0);

    let deadline = Instant::now() + IO_TIMEOUT;
    loop {
        let status = fixture.status();
        if status["completed_invocations"] == 1 {
            assert_eq!(status["consumed_calls"], 1);
            break;
        }
        assert!(
            Instant::now() < deadline,
            "invocation did not commit after the client stopped receiving replies"
        );
        thread::sleep(Duration::from_millis(10));
    }
    drop(stream);
    fixture.restart();

    let retry = request("msg:lost-socket-retry");
    let mut stream = fixture.connect();
    send(&mut stream, &retry);
    let reply = receive(&mut stream).unwrap();
    assert_reply_matches(&retry, &reply);
    let receipt = &reply["body"]["result"];
    let invocation_id = &original["body"]["invocation_id"];
    assert_eq!(&receipt["invocation_id"], invocation_id);
    assert_eq!(receipt["run_id"], RUN_ID);
    assert_eq!(receipt["result"]["temperature"], json!(25.3));
    assert_eq!(receipt["result"]["simulated"], true);
    assert_eq!(receipt["replayed"], true);
    assert_eq!(fixture.status()["completed_invocations"], 1);
    assert_eq!(fixture.status()["consumed_calls"], 1);

    let audit = Core::read_audit_page(&fixture.db, 0, 10).unwrap();
    let actions: Vec<_> = audit["events"]
        .as_array()
        .unwrap()
        .iter()
        .filter(|event| &event["request_id"] == invocation_id)
        .map(|event| event["action"].as_str().unwrap())
        .collect();
    assert_eq!(
        actions,
        [
            "invocation.authorize",
            "invocation.complete",
            "invocation.replay"
        ]
    );
}

#[test]
fn one_hundred_daemon_replays_keep_one_receipt_and_reject_rebinding() {
    let mut fixture = Fixture::start();
    let first = request("msg:mass-original");
    let mut stream = fixture.connect();
    send(&mut stream, &first);
    let response = receive(&mut stream).unwrap();
    assert_reply_matches(&first, &response);
    let mut expected = response["body"]["result"].clone();
    assert_eq!(expected["replayed"], false);
    assert_eq!(expected["result"]["temperature"], json!(25.3));
    expected["replayed"] = json!(true);
    drop(stream);

    for batch in 0..10 {
        if batch == 5 {
            fixture.restart();
        }
        let mut stream = fixture.connect();
        for index in batch * 10..(batch + 1) * 10 {
            let mut retry = first.clone();
            retry["id"] = json!(format!("msg:mass-replay-{index}"));
            retry["correlation_id"] = json!(format!("corr:mass-replay-{index}"));
            send(&mut stream, &retry);
            let response = receive(&mut stream).unwrap();
            assert_reply_matches(&retry, &response);
            assert_eq!(response["body"]["result"], expected, "replay {index}");
        }
    }

    let mut malformed = request("msg:mass-other-unit");
    malformed["body"]["arguments"]["unit"] = json!("fahrenheit");
    let mut stream = fixture.connect();
    send(&mut stream, &malformed);
    let error = receive(&mut stream).expect_err("unsupported arguments must close the session");
    assert!(matches!(
        error.kind(),
        io::ErrorKind::UnexpectedEof | io::ErrorKind::ConnectionReset
    ));
    drop(stream);

    Core::open(&fixture.db)
        .unwrap()
        .prepare_local_run("run:mass-other")
        .unwrap();
    let mut rebound = request("msg:mass-rebound");
    rebound["body"]["run_id"] = json!("run:mass-other");
    let mut stream = fixture.connect();
    send(&mut stream, &rebound);
    let response = receive(&mut stream).unwrap();
    assert_reply_matches(&rebound, &response);
    assert_eq!(response["body"]["error"]["code"], "CONFLICT");

    let status = fixture.status();
    assert_eq!(status["completed_invocations"], 1);
    assert_eq!(status["consumed_calls"], 1);
    let other = Core::read_run_status(&fixture.db, "run:mass-other").unwrap();
    assert_eq!(other["run_status"], "queued");
    assert!(other["invocation_id"].is_null());

    let audit = Core::read_audit_page(&fixture.db, 0, 100).unwrap();
    let events = audit["events"].as_array().unwrap();
    assert_eq!(events.len(), 100);
    let cursor = events.last().unwrap()["seq"].as_i64().unwrap();
    let tail = Core::read_audit_page(&fixture.db, cursor, 100).unwrap();
    let tail = tail["events"].as_array().unwrap();
    let actions: Vec<_> = events
        .iter()
        .chain(tail)
        .map(|event| event["action"].as_str().unwrap())
        .collect();
    assert_eq!(
        &actions[..3],
        ["grant.issue", "invocation.authorize", "invocation.complete"]
    );
    assert_eq!(&actions[3..103], ["invocation.replay"; 100]);
    assert_eq!(&actions[103..], ["invocation.deny"]);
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
fn saturated_connections_retry_after_an_oversize_frame_releases_a_slot() {
    let fixture = Fixture::start();
    let mut sessions: Vec<_> = (0..8).map(|_| fixture.connect()).collect();

    let denied = fixture.client_command().output().unwrap();
    assert_eq!(denied.status.code(), Some(1));
    let error: Value = serde_json::from_slice(&denied.stderr).unwrap_or_else(|cause| {
        panic!(
            "expected retryable JSON, got {cause}: {}",
            String::from_utf8_lossy(&denied.stderr)
        )
    });
    assert_eq!(error["code"], "UNAVAILABLE");
    assert_eq!(error["retryable"], true);
    assert_eq!(fixture.status()["consumed_calls"], 0);

    let mut oversize = sessions.pop().unwrap();
    let prefix = u32::try_from(PREFIX_BOUND + 1).unwrap().to_be_bytes();
    oversize.write_all(&prefix).unwrap();
    let error = receive(&mut oversize).expect_err("oversize frame must close the session");
    assert!(matches!(
        error.kind(),
        io::ErrorKind::UnexpectedEof | io::ErrorKind::ConnectionReset
    ));
    assert_eq!(fixture.status()["completed_invocations"], 0);

    let retry_by = Instant::now() + IO_TIMEOUT;
    let receipt = loop {
        let attempt = fixture.client_command().output().unwrap();
        if attempt.status.success() {
            break serde_json::from_slice::<Value>(&attempt.stdout).unwrap();
        }
        let error: Value = serde_json::from_slice(&attempt.stderr).unwrap();
        assert_eq!(error["code"], "UNAVAILABLE");
        assert_eq!(error["retryable"], true);
        assert!(Instant::now() < retry_by, "daemon did not release the slot");
        thread::sleep(Duration::from_millis(10));
    };
    assert_eq!(receipt["invocation_id"], "inv:client-test");
    assert_eq!(receipt["replayed"], false);
    let completed = fixture.status();
    assert_eq!(completed["completed_invocations"], 1);
    assert_eq!(completed["consumed_calls"], 1);
}

#[test]
fn operator_client_gets_retryable_error_when_sqlite_writer_times_out() {
    let fixture = Fixture::start();
    let before = fixture.status();
    let audit = Core::read_audit_page(&fixture.db, 0, 10).unwrap();
    let blocker = Connection::open(&fixture.db).unwrap();
    blocker.execute_batch("BEGIN IMMEDIATE").unwrap();

    let output = fixture.client_command().output().unwrap();
    assert_eq!(output.status.code(), Some(1));
    assert!(output.stdout.is_empty());
    let error: Value = serde_json::from_slice(&output.stderr).unwrap_or_else(|_| {
        panic!(
            "expected structured error: {}",
            String::from_utf8_lossy(&output.stderr)
        )
    });
    assert_eq!(error["code"], "UNAVAILABLE");
    assert_eq!(error["retryable"], true);
    assert_eq!(fixture.status(), before);
    assert_eq!(Core::read_audit_page(&fixture.db, 0, 10).unwrap(), audit);

    blocker.execute_batch("ROLLBACK").unwrap();
    let retry = fixture.client_command().output().unwrap();
    assert!(
        retry.status.success(),
        "{}",
        String::from_utf8_lossy(&retry.stderr)
    );
    let receipt: Value = serde_json::from_slice(&retry.stdout).unwrap();
    assert_eq!(receipt["invocation_id"], "inv:client-test");
    assert_eq!(receipt["replayed"], false);
    assert_eq!(fixture.status()["completed_invocations"], 1);
    assert_eq!(fixture.status()["consumed_calls"], 1);
}

#[test]
fn operator_client_recovers_committed_receipt_after_stdout_breaks() {
    let fixture = Fixture::start();
    let (reader, writer) = io::pipe().unwrap();
    drop(reader);
    let failed = fixture.client_command().stdout(writer).output().unwrap();
    assert_eq!(failed.status.code(), Some(1));
    let error: Value = serde_json::from_slice(&failed.stderr).unwrap_or_else(|_| {
        panic!(
            "expected structured error: {}",
            String::from_utf8_lossy(&failed.stderr)
        )
    });
    assert_eq!(error["code"], "UNAVAILABLE");
    assert_eq!(error["retryable"], true);
    assert!(error["correlation_id"]
        .as_str()
        .unwrap()
        .starts_with("corr:client-"));
    let committed = fixture.status();
    assert_eq!(committed["completed_invocations"], 1);
    assert_eq!(committed["consumed_calls"], 1);

    let retry = fixture.client_command().output().unwrap();
    assert!(
        retry.status.success(),
        "{}",
        String::from_utf8_lossy(&retry.stderr)
    );
    let receipt: Value = serde_json::from_slice(&retry.stdout).unwrap();
    assert_eq!(receipt["invocation_id"], "inv:client-test");
    assert_eq!(receipt["run_id"], RUN_ID);
    assert_eq!(receipt["replayed"], true);
    let status = fixture.status();
    assert_eq!(status["completed_invocations"], 1);
    assert_eq!(status["consumed_calls"], 1);
    let audit = Core::read_audit_page(&fixture.db, 0, 10).unwrap();
    let actions: Vec<_> = audit["events"]
        .as_array()
        .unwrap()
        .iter()
        .map(|event| event["action"].as_str().unwrap())
        .collect();
    assert_eq!(
        actions,
        [
            "grant.issue",
            "invocation.authorize",
            "invocation.complete",
            "invocation.replay"
        ]
    );
}

#[test]
fn operator_client_calls_the_background_process() {
    let fixture = Fixture::start();
    for replayed in [false, true] {
        let output = fixture.client_command().output().unwrap();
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
fn operator_client_reports_missing_daemon_as_structured_retryable_error() {
    let fixture = Fixture::prepare();
    let output = fixture.client_command().output().unwrap();
    assert_eq!(output.status.code(), Some(1));
    let error: Value = serde_json::from_slice(&output.stderr).unwrap();
    assert_eq!(error["code"], "UNAVAILABLE");
    assert_eq!(error["retryable"], true);
    assert!(error["correlation_id"]
        .as_str()
        .unwrap()
        .starts_with("corr:client-"));
    assert!(error["message"].as_str().unwrap().len() > 1);
    assert_eq!(error.as_object().unwrap().len(), 4);
}

#[test]
fn operator_client_reports_retryable_handshake_failure_with_correlation_id() {
    let fixture = Fixture::prepare();
    let listener = std::os::unix::net::UnixListener::bind(&fixture.socket).unwrap();
    fs::set_permissions(&fixture.socket, fs::Permissions::from_mode(0o600)).unwrap();
    let peer = thread::spawn(move || {
        let (mut stream, _) = listener.accept().unwrap();
        let hello = receive(&mut stream).unwrap();
        assert_eq!(hello["kind"], "hello");
        // Drop the admitted connection without completing the handshake.
    });

    let output = fixture.client_command().output().unwrap();
    peer.join().unwrap();
    assert_eq!(output.status.code(), Some(1));
    let error: Value = serde_json::from_slice(&output.stderr).unwrap();
    assert_eq!(error["code"], "UNAVAILABLE");
    assert_eq!(error["retryable"], true);
    assert!(error["correlation_id"]
        .as_str()
        .unwrap()
        .starts_with("corr:client-"));
    assert_eq!(error.as_object().unwrap().len(), 4);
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
