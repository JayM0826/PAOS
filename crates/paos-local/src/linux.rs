use crate::protocol::{self, FreshnessFailure, InvocationEnvelope, InvocationFailure};
use nix::errno::Errno;
use nix::poll::{poll, PollFd, PollFlags};
use nix::sys::socket::{getsockopt, sockopt};
use nix::sys::stat::{umask, Mode};
use nix::unistd::geteuid;
use paos_core::{Core, LocalTransportRejection, DEMO_INSTANCE};
use paos_types::{valid_id, Code, Request, ACTOR, CAPABILITY, DOMAIN, PROVIDER, TASK, VERSION};
use serde_json::json;
use std::collections::HashSet;
use std::error::Error;
use std::fs;
use std::io::{self, Read, Write};
use std::net::Shutdown;
use std::os::fd::AsFd;
use std::os::unix::fs::{FileTypeExt, MetadataExt, PermissionsExt};
use std::os::unix::net::{UnixListener, UnixStream};
use std::path::{Path, PathBuf};
use std::process::ExitCode;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Mutex, TryLockError};
use std::thread;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};
use time::{format_description::well_known::Rfc3339, OffsetDateTime};

const FRAME_TIME: Duration = Duration::from_secs(2);
const IDLE_TIME: Duration = Duration::from_secs(5);
const LIFETIME: Duration = Duration::from_secs(30);
const SESSION_LIMIT: usize = 8;
const REQUEST_LIMIT: usize = 16;
const PROFILE: &str = "paos-local-mock";
const USAGE: &str = concat!(
    "Usage:\n  paos-locald prepare <db> <run-id>\n",
    "  paos-locald serve <db> <socket> [--client-uid <uid> --socket-gid <gid>]\n",
    "  paos-locald call <socket> <grant-id> <run-id> <invocation-id> <idempotency-key> ",
    "[--server-uid <uid> --socket-gid <gid>]\n\n",
    "Omit both account options for the existing same-account profile. Supply both options ",
    "to opt in to the separate-account profile."
);

type AnyResult<T> = Result<T, Box<dyn Error>>;

pub(crate) fn run() -> AnyResult<ExitCode> {
    let args: Vec<String> = std::env::args_os()
        .skip(1)
        .map(|arg| arg.into_string().map_err(|_| Code::InvalidArgument))
        .collect::<Result<_, _>>()?;
    match args.as_slice() {
        [] => writeln!(io::stdout().lock(), "{USAGE}")?,
        [help] if help == "-h" || help == "--help" => writeln!(io::stdout().lock(), "{USAGE}")?,
        [cmd, db, run] if cmd == "prepare" => {
            let uid = unprivileged_uid()?;
            let db = Path::new(db);
            check_database(db, uid)?;
            Core::open_existing(db)?.prepare_local_run(run)?;
        }
        [cmd, db, socket] if cmd == "serve" => serve(Path::new(db), Path::new(socket))?,
        [cmd, db, socket, client_flag, client_uid, group_flag, socket_gid]
            if cmd == "serve" && client_flag == "--client-uid" && group_flag == "--socket-gid" =>
        {
            serve_split(
                Path::new(db),
                Path::new(socket),
                parse_account_id(client_uid)?,
                parse_account_id(socket_gid)?,
            )?;
        }
        [cmd, socket, grant, run, invocation, key] if cmd == "call" => {
            return call(Path::new(socket), grant, run, invocation, key);
        }
        [cmd, socket, grant, run, invocation, key, server_flag, server_uid, group_flag, socket_gid]
            if cmd == "call" && server_flag == "--server-uid" && group_flag == "--socket-gid" =>
        {
            return call_split(
                Path::new(socket),
                grant,
                run,
                invocation,
                key,
                parse_account_id(server_uid)?,
                parse_account_id(socket_gid)?,
            );
        }
        _ => return Err(Code::InvalidArgument.into()),
    }
    Ok(ExitCode::SUCCESS)
}

fn parse_account_id(value: &str) -> Result<u32, Code> {
    // Rust's unsigned parser also accepts a leading '+'. Account options
    // take decimal digits only, including zero padding from launch scripts.
    if !value.bytes().all(|byte| byte.is_ascii_digit()) {
        return Err(Code::InvalidArgument);
    }
    value.parse().map_err(|_| Code::InvalidArgument)
}

fn unprivileged_uid() -> AnyResult<u32> {
    let uid = geteuid().as_raw();
    if uid == 0 {
        return Err(Code::PermissionDenied.into());
    }
    Ok(uid)
}

fn checked_parent(path: &Path, uid: u32) -> AnyResult<&Path> {
    let parent = checked_absolute_parent(path)?;
    let directory = fs::symlink_metadata(parent)?;
    if !directory.is_dir() || directory.uid() != uid || directory.mode() & 0o7777 != 0o700 {
        return Err(Code::PermissionDenied.into());
    }
    check_safe_ancestors(parent, uid)?;
    Ok(parent)
}

fn checked_absolute_parent(path: &Path) -> AnyResult<&Path> {
    let parent = path
        .parent()
        .filter(|p| p.is_absolute())
        .ok_or(Code::InvalidArgument)?;
    if path.file_name().is_none() || fs::canonicalize(parent)? != parent {
        return Err(Code::InvalidArgument.into());
    }
    Ok(parent)
}

fn check_safe_ancestors(parent: &Path, uid: u32) -> AnyResult<()> {
    for ancestor in parent.ancestors().skip(1) {
        let meta = fs::symlink_metadata(ancestor)?;
        if (meta.uid() != 0 && meta.uid() != uid)
            || (meta.mode() & 0o022 != 0 && meta.mode() & 0o1000 == 0)
        {
            return Err(Code::PermissionDenied.into());
        }
    }
    Ok(())
}

fn checked_split_socket_parent(path: &Path, service_uid: u32, socket_gid: u32) -> AnyResult<&Path> {
    let parent = checked_absolute_parent(path)?;
    let directory = fs::symlink_metadata(parent)?;
    if !directory.is_dir()
        || directory.uid() != service_uid
        || directory.gid() != socket_gid
        || directory.mode() & 0o7777 != 0o2710
    {
        return Err(Code::PermissionDenied.into());
    }
    check_safe_ancestors(parent, service_uid)?;
    Ok(parent)
}

fn check_database(path: &Path, uid: u32) -> AnyResult<&Path> {
    let parent = checked_parent(path, uid)?;
    let meta = fs::symlink_metadata(path)?;
    if !meta.is_file() || meta.uid() != uid || meta.mode() & 0o7777 != 0o600 || meta.nlink() != 1 {
        return Err(Code::PermissionDenied.into());
    }
    Core::read_status(path)?;
    Ok(parent)
}

fn check_socket(path: &Path, uid: u32) -> AnyResult<fs::Metadata> {
    let meta = fs::symlink_metadata(path)?;
    if !meta.file_type().is_socket() || meta.uid() != uid {
        return Err(Code::PermissionDenied.into());
    }
    Ok(meta)
}

fn check_socket_profile(
    path: &Path,
    socket_uid: u32,
    socket_gid: u32,
    expected_mode: u32,
) -> AnyResult<fs::Metadata> {
    let meta = check_socket(path, socket_uid)?;
    if meta.gid() != socket_gid || meta.mode() & 0o7777 != expected_mode {
        return Err(Code::PermissionDenied.into());
    }
    Ok(meta)
}

struct SocketPath {
    path: PathBuf,
    device: u64,
    inode: u64,
}

impl Drop for SocketPath {
    fn drop(&mut self) {
        if fs::symlink_metadata(&self.path).is_ok_and(|meta| {
            meta.file_type().is_socket() && meta.dev() == self.device && meta.ino() == self.inode
        }) {
            let _ = fs::remove_file(&self.path);
        }
    }
}

struct Shared {
    core: Mutex<Core>,
    stopping: AtomicBool,
    response_seq: AtomicU64,
}

struct Session {
    stream: UnixStream,
    worker: thread::JoinHandle<()>,
}

fn serve(db: &Path, socket: &Path) -> AnyResult<()> {
    let uid = unprivileged_uid()?;
    if check_database(db, uid)? != checked_parent(socket, uid)? {
        return Err(Code::InvalidArgument.into());
    }
    serve_checked(db, socket, uid, uid, None)
}

fn serve_split(db: &Path, socket: &Path, client_uid: u32, socket_gid: u32) -> AnyResult<()> {
    let service_uid = unprivileged_uid()?;
    validate_account_pair(service_uid, client_uid, socket_gid)?;
    check_database(db, service_uid)?;
    checked_split_socket_parent(socket, service_uid, socket_gid)?;
    serve_checked(db, socket, service_uid, client_uid, Some(socket_gid))
}

fn validate_account_pair(service_uid: u32, client_uid: u32, socket_gid: u32) -> AnyResult<()> {
    // Neither root nor the all-ones UID/GID sentinel can identify a pilot account.
    if service_uid == client_uid
        || [service_uid, client_uid, socket_gid]
            .into_iter()
            .any(|id| id == 0 || id == u32::MAX)
    {
        return Err(Code::InvalidArgument.into());
    }
    Ok(())
}

fn serve_checked(
    db: &Path,
    socket: &Path,
    service_uid: u32,
    peer_uid: u32,
    socket_gid: Option<u32>,
) -> AnyResult<()> {
    umask(Mode::from_bits_truncate(0o077));
    let shared = Arc::new(Shared {
        core: Mutex::new(Core::open_for_local_daemon(db)?),
        stopping: AtomicBool::new(false),
        response_seq: AtomicU64::new(1),
    });
    let on_signal = Arc::clone(&shared);
    ctrlc::set_handler(move || on_signal.stopping.store(true, Ordering::Relaxed))?;

    // bind fails if the path already exists; a stale pathname is never removed.
    let listener = UnixListener::bind(socket)?;
    let bound = check_socket(socket, service_uid)?;
    let _socket_path = SocketPath {
        path: socket.to_owned(),
        device: bound.dev(),
        inode: bound.ino(),
    };
    if socket_gid.is_some_and(|gid| bound.gid() != gid) {
        return Err(Code::PermissionDenied.into());
    }
    let published_mode = if socket_gid.is_some() { 0o620 } else { 0o600 };
    fs::set_permissions(socket, fs::Permissions::from_mode(published_mode))?;
    match socket_gid {
        Some(gid) => {
            check_socket_profile(socket, service_uid, gid, published_mode)?;
        }
        None => {
            if check_socket(socket, service_uid)?.mode() & 0o7777 != published_mode {
                return Err(Code::PermissionDenied.into());
            }
        }
    }
    listener.set_nonblocking(true)?;

    let mut sessions: Vec<Session> = Vec::new();
    while !shared.stopping.load(Ordering::Relaxed) {
        retire_finished(&mut sessions);
        match listener.accept() {
            Ok((stream, _)) if sessions.len() < SESSION_LIMIT => {
                if let Some(session) = start_session(stream, peer_uid, &shared)? {
                    sessions.push(session);
                }
            }
            Ok(_) => {}
            Err(error) if error.kind() == io::ErrorKind::WouldBlock => {
                // Wake as soon as a client connects. The timeout still bounds
                // how long an idle listener waits to observe a shutdown signal.
                let mut fds = [PollFd::new(listener.as_fd(), PollFlags::POLLIN)];
                match poll(&mut fds, 20u16) {
                    Ok(0) | Err(Errno::EINTR) => {}
                    Ok(_)
                        if fds[0]
                            .revents()
                            .is_some_and(|flags| flags.contains(PollFlags::POLLIN)) => {}
                    Ok(_) => return Err(Code::Unavailable.into()),
                    Err(error) => return Err(error.into()),
                }
            }
            Err(error) if error.kind() == io::ErrorKind::Interrupted => {}
            Err(error) => return Err(error.into()),
        }
    }
    drop(listener);

    // Idle session workers may be waiting for their five-second read timeout.
    // Closing their socket clones wakes them immediately so shutdown can drain
    // every worker within the documented budget.
    for session in &sessions {
        let _ = session.stream.shutdown(Shutdown::Both);
    }

    let drain_deadline = Instant::now() + Duration::from_secs(5);
    while !sessions.is_empty() && Instant::now() < drain_deadline {
        retire_finished(&mut sessions);
        thread::sleep(Duration::from_millis(20));
    }
    if sessions.is_empty() {
        Ok(())
    } else {
        Err(Code::Unavailable.into())
    }
}

fn start_session(
    stream: UnixStream,
    peer_uid: u32,
    shared: &Arc<Shared>,
) -> io::Result<Option<Session>> {
    // The socket group can include other UIDs. Reject a mismatch or unavailable
    // credentials before cloning the descriptor or allocating a worker and slot.
    if verify_peer(&stream, peer_uid).is_err() {
        return Ok(None);
    }
    let shutdown_stream = stream.try_clone()?;
    let shared = Arc::clone(shared);
    let worker = thread::Builder::new().spawn(move || {
        let _ = session(stream, &shared);
    })?;
    Ok(Some(Session {
        stream: shutdown_stream,
        worker,
    }))
}

fn retire_finished(sessions: &mut Vec<Session>) {
    let mut index = 0;
    while index < sessions.len() {
        if sessions[index].worker.is_finished() {
            let session = sessions.swap_remove(index);
            let _ = session.worker.join();
        } else {
            index += 1;
        }
    }
}

fn verify_peer(stream: &UnixStream, uid: u32) -> AnyResult<()> {
    if getsockopt(stream, sockopt::PeerCredentials)?.uid() != uid {
        return Err(Code::Unauthenticated.into());
    }
    Ok(())
}

fn system_utc_now() -> Result<OffsetDateTime, Code> {
    utc_from_system_time(SystemTime::now())
}

fn utc_from_system_time(now: SystemTime) -> Result<OffsetDateTime, Code> {
    let elapsed = now
        .duration_since(UNIX_EPOCH)
        .map_err(|_| Code::Unavailable)?;
    let nanos = i128::try_from(elapsed.as_nanos()).map_err(|_| Code::Unavailable)?;
    OffsetDateTime::from_unix_timestamp_nanos(nanos).map_err(|_| Code::Unavailable)
}

#[cfg(test)]
fn dispatch_after_freshness<T>(
    request: &InvocationEnvelope,
    now: Result<OffsetDateTime, Code>,
    dispatch: impl FnOnce() -> T,
) -> Result<T, Code> {
    request.validate_freshness(now?)?;
    Ok(dispatch())
}

fn audit_transport_rejection(
    shared: &Shared,
    request: &InvocationEnvelope,
    rejection: LocalTransportRejection,
) -> Result<(), Code> {
    let mut core = shared.core.try_lock().map_err(|_| Code::Unavailable)?;
    if shared.stopping.load(Ordering::Relaxed) {
        return Err(Code::Unavailable);
    }
    core.record_local_transport_rejection(&request.id, rejection)
}

fn session(stream: UnixStream, shared: &Shared) -> AnyResult<()> {
    stream.set_nonblocking(false)?;
    let expires = Instant::now() + LIFETIME;
    let hello = read_frame(&stream, Instant::now() + FRAME_TIME)?;
    let ack = protocol::accept_hello(&hello)?;
    write_frame(&stream, &ack, expires)?;

    let mut seen = HashSet::new();
    for _ in 0..REQUEST_LIMIT {
        if shared.stopping.load(Ordering::Relaxed) {
            return Ok(());
        }
        let bytes = read_established_frame(&stream, expires)?;
        let request = protocol::parse_request(&bytes)?;
        if request.sender_id != ACTOR
            || request.domain_id != DOMAIN
            || request.recipient_id != PROVIDER
        {
            return Err(Code::PermissionDenied.into());
        }
        if !seen.insert(request.id.clone()) {
            return Err(Code::Conflict.into());
        }

        if Instant::now() >= expires {
            return Err(Code::Unavailable.into());
        }
        let freshness_now = system_utc_now().map_err(|_| Code::Unavailable)?;
        let result = match request.freshness_failure(freshness_now) {
            Ok(()) => dispatch(shared, &request),
            Err(failure @ (FreshnessFailure::Stale | FreshnessFailure::Future)) => {
                let rejection = match failure {
                    FreshnessFailure::Stale => LocalTransportRejection::Stale,
                    FreshnessFailure::Future => LocalTransportRejection::Future,
                    FreshnessFailure::InvalidArgument | FreshnessFailure::Unavailable => {
                        unreachable!("matched a transport rejection")
                    }
                };
                let code = if audit_transport_rejection(shared, &request, rejection).is_ok() {
                    Code::InvalidArgument
                } else {
                    Code::Unavailable
                };
                Err(InvocationFailure::Rejected(code))
            }
            Err(FreshnessFailure::Unavailable) => return Err(Code::Unavailable.into()),
            Err(FreshnessFailure::InvalidArgument) => {
                Err(InvocationFailure::Rejected(Code::InvalidArgument))
            }
        };
        let sent_at = system_utc_now()
            .map_err(|_| Code::Unavailable)?
            .format(&Rfc3339)?;
        let seq = shared.response_seq.fetch_add(1, Ordering::Relaxed);
        let response_id = format!("msg:daemon-{}-{seq}", std::process::id());
        let bytes = protocol::response(&request, &response_id, &sent_at, result);
        write_frame(&stream, &bytes, expires)?;
    }
    Ok(())
}

fn dispatch(
    shared: &Shared,
    envelope: &InvocationEnvelope,
) -> Result<paos_types::Receipt, InvocationFailure> {
    let mut core = shared.core.try_lock().map_err(|err| match err {
        TryLockError::WouldBlock => InvocationFailure::DispatchBusy,
        TryLockError::Poisoned(_) => InvocationFailure::Rejected(Code::Internal),
    })?;
    if shared.stopping.load(Ordering::Relaxed) {
        return Err(InvocationFailure::Rejected(Code::Unavailable));
    }
    let body = &envelope.body;
    let request = Request {
        id: body.invocation_id.clone(),
        domain_id: DOMAIN.into(),
        actor_id: ACTOR.into(),
        grant_id: body.grant_id.clone(),
        capability_id: body.capability_id.clone(),
        capability_version: body.capability_version.clone(),
        task_id: TASK.into(),
        unit: "celsius".into(),
    };
    core.invoke_local_now(
        &request,
        &body.run_id,
        &body.instance_id,
        &body.idempotency_key,
    )
    .map_err(InvocationFailure::Rejected)
}

struct Deadline<'a> {
    stream: &'a UnixStream,
    at: Instant,
}

impl Deadline<'_> {
    fn remaining(&self) -> io::Result<Duration> {
        self.at
            .checked_duration_since(Instant::now())
            .filter(|duration| !duration.is_zero())
            .ok_or_else(|| io::Error::new(io::ErrorKind::TimedOut, "frame deadline"))
    }
}

impl Read for Deadline<'_> {
    fn read(&mut self, bytes: &mut [u8]) -> io::Result<usize> {
        self.stream.set_read_timeout(Some(self.remaining()?))?;
        self.stream.read(bytes)
    }
}

impl Write for Deadline<'_> {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        self.stream.set_write_timeout(Some(self.remaining()?))?;
        self.stream.write(bytes)
    }

    fn flush(&mut self) -> io::Result<()> {
        self.remaining()?;
        self.stream.flush()
    }
}

fn read_frame(stream: &UnixStream, at: Instant) -> io::Result<Vec<u8>> {
    protocol::read_frame(&mut Deadline { stream, at })
}

fn read_established_frame(stream: &UnixStream, expires: Instant) -> io::Result<Vec<u8>> {
    let mut first = [0];
    Deadline {
        stream,
        at: expires.min(Instant::now() + IDLE_TIME),
    }
    .read_exact(&mut first)?;
    let deadline = Deadline {
        stream,
        at: expires.min(Instant::now() + FRAME_TIME),
    };
    protocol::read_frame(&mut first.as_slice().chain(deadline))
}

fn write_frame(stream: &UnixStream, bytes: &[u8], expires: Instant) -> io::Result<()> {
    protocol::write_frame(
        &mut Deadline {
            stream,
            at: expires.min(Instant::now() + FRAME_TIME),
        },
        bytes,
    )
}

fn report_client_error(
    code: Code,
    message: &str,
    retryable: bool,
    correlation_id: &str,
) -> AnyResult<ExitCode> {
    let error = json!({
        "code": code.as_str(),
        "message": message,
        "retryable": retryable,
        "correlation_id": correlation_id,
    });
    writeln!(io::stderr().lock(), "{}", serde_json::to_string(&error)?)?;
    Ok(ExitCode::FAILURE)
}

fn report_client_failure(
    error: &(dyn Error + 'static),
    message: &str,
    correlation_id: &str,
) -> AnyResult<ExitCode> {
    let (code, retryable) = classify_client_failure(error);
    report_client_error(code, message, retryable, correlation_id)
}

fn classify_client_failure(error: &(dyn Error + 'static)) -> (Code, bool) {
    if let Some(code) = error.downcast_ref::<Code>() {
        return (
            *code,
            matches!(*code, Code::Unavailable | Code::ResourceExhausted),
        );
    }
    if let Some(error) = error.downcast_ref::<io::Error>() {
        return match error.kind() {
            io::ErrorKind::PermissionDenied => (Code::PermissionDenied, false),
            io::ErrorKind::InvalidInput | io::ErrorKind::InvalidData => {
                (Code::InvalidArgument, false)
            }
            io::ErrorKind::OutOfMemory => (Code::ResourceExhausted, true),
            _ => (Code::Unavailable, true),
        };
    }
    (Code::Unavailable, true)
}

fn call(socket: &Path, grant: &str, run: &str, invocation: &str, key: &str) -> AnyResult<ExitCode> {
    call_with_profile(socket, grant, run, invocation, key, None)
}

fn call_split(
    socket: &Path,
    grant: &str,
    run: &str,
    invocation: &str,
    key: &str,
    server_uid: u32,
    socket_gid: u32,
) -> AnyResult<ExitCode> {
    call_with_profile(
        socket,
        grant,
        run,
        invocation,
        key,
        Some((server_uid, socket_gid)),
    )
}

fn call_with_profile(
    socket: &Path,
    grant: &str,
    run: &str,
    invocation: &str,
    key: &str,
    account_profile: Option<(u32, u32)>,
) -> AnyResult<ExitCode> {
    let nonce = OffsetDateTime::now_utc().unix_timestamp_nanos();
    let message = format!("msg:client-{nonce}");
    let correlation = format!("corr:client-{nonce}");
    if ![grant, run, invocation, key].iter().all(|id| valid_id(id)) {
        return report_client_error(
            Code::InvalidArgument,
            "The local invocation contains an invalid identifier.",
            false,
            &correlation,
        );
    }
    let uid = match unprivileged_uid() {
        Ok(uid) => uid,
        Err(error) => {
            return report_client_failure(
                error.as_ref(),
                "The local daemon is not available to this process identity.",
                &correlation,
            );
        }
    };
    let (peer_uid, socket_gid, expected_mode) = match account_profile {
        Some((server_uid, socket_gid)) => {
            if validate_account_pair(server_uid, uid, socket_gid).is_err() {
                return report_client_error(
                    Code::InvalidArgument,
                    "The separate-account socket identity is invalid.",
                    false,
                    &correlation,
                );
            }
            (server_uid, Some(socket_gid), 0o620)
        }
        None => (uid, None, 0o600),
    };
    let parent_result = match socket_gid {
        Some(gid) => checked_split_socket_parent(socket, peer_uid, gid).map(|_| ()),
        None => checked_parent(socket, uid).map(|_| ()),
    };
    if let Err(error) = parent_result {
        return report_client_failure(
            error.as_ref(),
            "The local daemon socket path is unavailable or its directory permissions are not authorized.",
            &correlation,
        );
    }
    let socket_result = match socket_gid {
        Some(gid) => check_socket_profile(socket, peer_uid, gid, expected_mode),
        None => check_socket(socket, uid),
    };
    let socket_metadata = match socket_result {
        Ok(metadata) => metadata,
        Err(error) => {
            return report_client_failure(
                error.as_ref(),
                "The local daemon socket is unavailable or not authorized.",
                &correlation,
            );
        }
    };
    if socket_metadata.mode() & 0o7777 != expected_mode {
        return report_client_error(
            Code::PermissionDenied,
            "The local daemon socket permissions do not match the configured profile.",
            false,
            &correlation,
        );
    }
    let stream = match UnixStream::connect(socket) {
        Ok(stream) => stream,
        Err(error) => {
            return report_client_failure(
                &error,
                "The local daemon is unavailable or the connection could not be opened. Retry with the same invocation ID and idempotency key when the failure is temporary.",
                &correlation,
            );
        }
    };
    if let Err(error) = verify_peer(&stream, peer_uid) {
        return report_client_failure(
            error.as_ref(),
            "The local daemon peer identity could not be verified.",
            &correlation,
        );
    }
    let expires = Instant::now() + LIFETIME;
    let hello = json!({
        "kind":"hello", "profile":PROFILE, "protocol_version":"0.1",
        "required_features":["capability.invoke"]
    });
    let hello = serde_json::to_vec(&hello)?;
    let ack = match write_frame(&stream, &hello, expires)
        .and_then(|()| read_frame(&stream, Instant::now() + FRAME_TIME))
    {
        Ok(ack) => ack,
        Err(_) => {
            return report_client_error(
                Code::Unavailable,
                "The local handshake did not complete. Back off and retry with the same invocation ID and idempotency key.",
                true,
                &correlation,
            );
        }
    };
    if let Err(code) = protocol::verify_ack(&ack) {
        return report_client_error(
            code,
            "The local daemon returned an unsupported or invalid protocol acknowledgement.",
            false,
            &correlation,
        );
    }
    let now = match system_utc_now() {
        Ok(now) => now,
        Err(code) => {
            return report_client_error(
                code,
                "The local UTC clock is unavailable; the invocation was not sent.",
                true,
                &correlation,
            );
        }
    };
    let request = json!({
        "kind":"envelope", "schema_version":"0.1", "protocol_version":"0.1",
        "message_type":"request", "id":message, "correlation_id":correlation,
        "domain_id":DOMAIN, "sender_id":ACTOR, "recipient_id":PROVIDER,
        "sent_at":now.format(&Rfc3339)?, "method":"capability.invoke",
        "body":{
            "invocation_id":invocation, "idempotency_key":key, "run_id":run,
            "capability_id":CAPABILITY, "instance_id":DEMO_INSTANCE, "capability_version":VERSION,
            "grant_id":grant, "arguments":{"unit":"celsius"}
        }
    });
    let request_bytes = serde_json::to_vec(&request)?;
    let request = protocol::parse_request(&request_bytes)?;
    let response = match write_frame(&stream, &request_bytes, expires)
        .and_then(|()| read_established_frame(&stream, expires))
    {
        Ok(response) => response,
        Err(_) => {
            return report_client_error(
                Code::Unavailable,
                "The invocation reply was not received. Retry with the same invocation ID and idempotency key.",
                true,
                &correlation,
            );
        }
    };

    let response_now = match system_utc_now() {
        Ok(now) => now,
        Err(code) => {
            return report_client_error(
                code,
                "The local UTC clock is unavailable; the invocation outcome could not be verified.",
                true,
                &correlation,
            );
        }
    };
    let reply = match protocol::parse_response(&response, &request, response_now) {
        Ok(reply) => reply,
        Err(code) => {
            return report_client_error(
                code,
                "The local daemon response could not be validated. If the outcome is unknown, retry with the same invocation ID and idempotency key.",
                code == Code::Unavailable,
                &correlation,
            );
        }
    };
    let error = match reply {
        protocol::Reply::Success(receipt) => {
            let receipt = serde_json::to_string_pretty(&receipt)?;
            let mut out = io::stdout().lock();
            if writeln!(out, "{receipt}").and_then(|_| out.flush()).is_ok() {
                return Ok(ExitCode::SUCCESS);
            }
            json!({
                "code": Code::Unavailable.as_str(),
                "message": "Could not write the committed receipt. Retry with the same invocation ID and idempotency key.",
                "retryable": true,
                "correlation_id": request.correlation_id,
            })
        }
        protocol::Reply::Failure(error) => error,
    };
    writeln!(io::stderr().lock(), "{}", serde_json::to_string(&error)?)?;
    Ok(ExitCode::FAILURE)
}

#[cfg(test)]
mod freshness_tests {
    use super::*;
    use serde_json::Value;
    use std::cell::Cell;

    fn request() -> InvocationEnvelope {
        let request: Value = serde_json::from_str(include_str!(
            "../../../spec/proposals/wp-002-envelope-examples.json"
        ))
        .unwrap();
        let mut envelope = request["messages"]["invoke-request"].clone();
        envelope["sent_at"] = json!("2023-11-14T22:14:00Z");
        protocol::parse_request(&serde_json::to_vec(&envelope).unwrap()).unwrap()
    }

    #[test]
    fn freshness_or_clock_failure_prevents_dispatch() {
        let request = request();
        let now = OffsetDateTime::parse("2023-11-14T22:14:00Z", &Rfc3339).unwrap();
        let called = Cell::new(false);
        assert_eq!(
            dispatch_after_freshness(&request, Ok(now + time::Duration::seconds(31)), || {
                called.set(true)
            }),
            Err(Code::InvalidArgument)
        );
        assert!(!called.get());

        assert_eq!(
            dispatch_after_freshness(&request, Err(Code::Unavailable), || called.set(true)),
            Err(Code::Unavailable)
        );
        assert!(!called.get());
    }

    #[test]
    fn system_clock_before_unix_epoch_is_unavailable() {
        let before_epoch = UNIX_EPOCH - Duration::from_secs(1);
        assert_eq!(utc_from_system_time(before_epoch), Err(Code::Unavailable));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn client_failure_classification_preserves_canonical_error_semantics() {
        let cases = [
            (
                io::Error::from(io::ErrorKind::PermissionDenied),
                (Code::PermissionDenied, false),
            ),
            (
                io::Error::from(io::ErrorKind::InvalidInput),
                (Code::InvalidArgument, false),
            ),
            (
                io::Error::from(io::ErrorKind::OutOfMemory),
                (Code::ResourceExhausted, true),
            ),
            (
                io::Error::from(io::ErrorKind::ConnectionRefused),
                (Code::Unavailable, true),
            ),
        ];
        for (error, expected) in cases {
            assert_eq!(classify_client_failure(&error), expected);
        }
        assert_eq!(
            classify_client_failure(&Code::Unauthenticated),
            (Code::Unauthenticated, false)
        );
    }

    #[test]
    fn kernel_peer_credentials_must_match_the_configured_uid() {
        let (_other, peer) = UnixStream::pair().unwrap();
        let uid = geteuid().as_raw();
        assert!(verify_peer(&peer, uid).is_ok());
        assert!(verify_peer(&peer, uid ^ 1).is_err());
    }

    #[test]
    fn wrong_peer_uid_is_closed_without_a_session_before_handshake() {
        let shared = Arc::new(Shared {
            core: Mutex::new(Core::open(":memory:").unwrap()),
            stopping: AtomicBool::new(false),
            response_seq: AtomicU64::new(1),
        });
        let uid = geteuid().as_raw();
        for _ in 0..SESSION_LIMIT {
            let (mut client, peer) = UnixStream::pair().unwrap();
            assert!(start_session(peer, uid ^ 1, &shared).unwrap().is_none());
            // EOF must be immediate even when the client has sent no hello.
            client.set_nonblocking(true).unwrap();
            assert_eq!(client.read(&mut [0]).unwrap(), 0);
        }

        let (client, peer) = UnixStream::pair().unwrap();
        let admitted = start_session(peer, uid, &shared).unwrap().unwrap();
        let hello = json!({
            "kind": "hello", "profile": PROFILE, "protocol_version": "0.1",
            "required_features": ["capability.invoke"]
        });
        let deadline = Instant::now() + FRAME_TIME;
        write_frame(&client, &serde_json::to_vec(&hello).unwrap(), deadline).unwrap();
        protocol::verify_ack(&read_frame(&client, deadline).unwrap()).unwrap();
        drop(client);
        admitted.worker.join().unwrap();
    }

    #[test]
    fn account_options_accept_only_unsigned_decimal_digits() {
        assert_eq!(parse_account_id("001002"), Ok(1002));
        assert_eq!(parse_account_id("4294967294"), Ok(u32::MAX - 1));
        for value in [
            "",
            "+1001",
            "-1",
            " 1001",
            "1001 ",
            "1_001",
            "0x10",
            "１２",
            "4294967296",
        ] {
            assert_eq!(
                parse_account_id(value),
                Err(Code::InvalidArgument),
                "{value:?}"
            );
        }
    }

    #[test]
    fn separate_account_profile_rejects_reserved_ids_and_equal_uids() {
        assert!(validate_account_pair(1000, 1001, 1002).is_ok());
        assert!(validate_account_pair(1000, 1000, 1002).is_err());
        for reserved in [0, u32::MAX] {
            assert!(validate_account_pair(reserved, 1001, 1002).is_err());
            assert!(validate_account_pair(1000, reserved, 1002).is_err());
            assert!(validate_account_pair(1000, 1001, reserved).is_err());
        }
    }
}
