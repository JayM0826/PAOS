//! CI-only guest check. Never write a handshake or read beyond the first byte.
#![forbid(unsafe_code)]

use std::io::{self, Read};
use std::os::unix::net::UnixStream;
use std::time::Duration;

fn expect_eof(connection: io::Result<UnixStream>, timeout: Duration) -> io::Result<()> {
    let mut stream = connection?;
    stream.set_read_timeout(Some(timeout))?;
    match stream.read(&mut [0_u8; 1])? {
        0 => Ok(()),
        _ => Err(io::Error::from(io::ErrorKind::InvalidData)),
    }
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
    let stream = UnixStream::connect("/state/access/local.sock");
    expect_eof(stream, Duration::from_secs(3))?;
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
        expect_eof(Ok(client), LIMIT).unwrap();
    }

    #[test]
    fn first_byte_is_exposure_even_if_peer_closes() {
        let (client, mut peer) = UnixStream::pair().unwrap();
        peer.write_all(&[0]).unwrap();
        drop(peer);
        assert_eq!(
            expect_eof(Ok(client), LIMIT).unwrap_err().kind(),
            io::ErrorKind::InvalidData
        );
    }

    #[test]
    fn silent_peer_times_out() {
        let (client, _peer) = UnixStream::pair().unwrap();
        assert!(matches!(
            expect_eof(Ok(client), LIMIT).unwrap_err().kind(),
            io::ErrorKind::WouldBlock | io::ErrorKind::TimedOut
        ));
    }

    #[test]
    fn connection_error_is_fatal() {
        let failure = Err(io::Error::from(io::ErrorKind::ConnectionRefused));
        assert_eq!(
            expect_eof(failure, LIMIT).unwrap_err().kind(),
            io::ErrorKind::ConnectionRefused
        );
    }
}
