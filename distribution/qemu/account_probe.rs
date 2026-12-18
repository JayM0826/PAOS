//! CI-only guest check. Never write a handshake or read beyond the first byte.
#![forbid(unsafe_code)]

use std::io::{self, Read};
use std::os::unix::net::UnixStream;
use std::sync::mpsc;
use std::time::{Duration, Instant};

// Stay below the daemon's two-second initial frame timeout.
const BUDGET: Duration = Duration::from_secs(1);

fn remaining(deadline: Instant) -> io::Result<Duration> {
    let left = deadline.saturating_duration_since(Instant::now());
    if left.is_zero() {
        return Err(io::ErrorKind::TimedOut.into());
    }
    Ok(left)
}

fn expect_eof(connection: io::Result<UnixStream>, deadline: Instant) -> io::Result<()> {
    let mut stream = connection?;
    stream.set_read_timeout(Some(remaining(deadline)?))?;
    let count = stream.read(&mut [0_u8; 1])?;
    // Kernel timeouts can round up. Even a zero-byte result must be timely.
    remaining(deadline)?;
    if count != 0 {
        return Err(io::ErrorKind::InvalidData.into());
    }
    Ok(())
}

fn main() -> io::Result<()> {
    let boot = std::fs::read_to_string("/proc/sys/kernel/random/boot_id")?;
    let status = std::fs::read_to_string("/proc/self/status")?;
    for (label, id) in [("Uid:", "1103"), ("Gid:", "1200")] {
        let ids = status
            .lines()
            .find_map(|line| line.strip_prefix(label))
            .unwrap_or_default();
        if !ids.split_whitespace().eq([id; 4]) {
            return Err(io::ErrorKind::PermissionDenied.into());
        }
    }
    // UnixStream has no connect_timeout. Process exit also stops a blocked connect.
    let deadline = Instant::now() + BUDGET;
    let (tx, rx) = mpsc::channel();
    let _connector = std::thread::spawn(move || {
        let _ = tx.send(UnixStream::connect("/state/access/local.sock"));
    });
    let stream = rx
        .recv_timeout(remaining(deadline)?)
        .map_err(|err| match err {
            mpsc::RecvTimeoutError::Timeout => io::ErrorKind::TimedOut,
            mpsc::RecvTimeoutError::Disconnected => io::ErrorKind::BrokenPipe,
        })?;
    expect_eof(stream, deadline)?;
    println!(r#"{{"boot":"{}","read":"EOF"}}"#, boot.trim());
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Write;

    const LIMIT: Duration = Duration::from_millis(100);

    #[test]
    fn closed_before_handshake() {
        let (client, peer) = UnixStream::pair().unwrap();
        drop(peer);
        expect_eof(Ok(client), Instant::now() + LIMIT).unwrap();
    }

    #[test]
    fn first_byte_is_exposure_even_if_peer_closes() {
        let (client, mut peer) = UnixStream::pair().unwrap();
        peer.write_all(&[0]).unwrap();
        drop(peer);
        assert_eq!(
            expect_eof(Ok(client), Instant::now() + LIMIT)
                .unwrap_err()
                .kind(),
            io::ErrorKind::InvalidData
        );
    }

    #[test]
    fn silent_peer_times_out() {
        let (client, _peer) = UnixStream::pair().unwrap();
        assert!(matches!(
            expect_eof(Ok(client), Instant::now() + LIMIT)
                .unwrap_err()
                .kind(),
            io::ErrorKind::WouldBlock | io::ErrorKind::TimedOut
        ));
    }

    #[test]
    fn delayed_close_is_not_peer_rejection() {
        let (client, peer) = UnixStream::pair().unwrap();
        assert!(BUDGET < Duration::from_secs(2));
        let deadline = Instant::now() + BUDGET;
        let closer = std::thread::spawn(move || {
            std::thread::sleep(Duration::from_secs(2));
            drop(peer);
        });
        let result = expect_eof(Ok(client), deadline);
        closer.join().unwrap();
        assert!(matches!(
            result.unwrap_err().kind(),
            io::ErrorKind::WouldBlock | io::ErrorKind::TimedOut
        ));
    }

    #[test]
    fn expired_connect_budget_rejects_ready_eof() {
        let (client, peer) = UnixStream::pair().unwrap();
        drop(peer);
        assert_eq!(
            expect_eof(Ok(client), Instant::now()).unwrap_err().kind(),
            io::ErrorKind::TimedOut
        );
    }

    #[test]
    fn connection_error_is_fatal() {
        let failure = Err(io::Error::from(io::ErrorKind::ConnectionRefused));
        assert_eq!(
            expect_eof(failure, Instant::now() + LIMIT)
                .unwrap_err()
                .kind(),
            io::ErrorKind::ConnectionRefused
        );
    }
}
