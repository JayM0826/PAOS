//! Count guest interfaces only. This says nothing about link state or reachability.
//! 只统计来宾接口数量，不能据此判断链路状态或网络可达性。

use std::collections::BTreeSet;
use std::fs::File;
use std::io::Read;

const LIMIT: u64 = 64 * 1024;
const UNAVAILABLE: &str = "pc_net_unavailable";
const INVALID: &str = "pc_net_invalid";

pub(crate) fn observe() -> Result<u32, &'static str> {
    if !cfg!(target_os = "linux") {
        return Err(UNAVAILABLE);
    }
    count(File::open("/proc/net/dev").map_err(|_| UNAVAILABLE)?)
}

fn count(input: impl Read) -> Result<u32, &'static str> {
    // Read one extra byte to detect truncation. Never return names or counters.
    // 多读一字节以检测超限，接口名称和流量计数均不对外返回。
    let mut bytes = Vec::new();
    let size = input
        .take(LIMIT + 1)
        .read_to_end(&mut bytes)
        .map_err(|_| UNAVAILABLE)?;
    if size as u64 > LIMIT
        || !bytes
            .iter()
            .all(|b| matches!(b, b' '..=b'~' | b'\n' | b'\t'))
    {
        return Err(INVALID);
    }
    let text = std::str::from_utf8(&bytes).map_err(|_| INVALID)?;
    let mut rows = text.strip_suffix('\n').ok_or(INVALID)?.split('\n');
    for header in [
        ["Inter-", "Receive", "Transmit"],
        [
            "face",
            "bytes packets errs drop fifo frame compressed multicast",
            "bytes packets errs drop fifo colls carrier compressed",
        ],
    ] {
        let mut columns = rows.next().ok_or(INVALID)?.split('|');
        for expected in header {
            let column = columns.next().ok_or(INVALID)?;
            if !column
                .split_ascii_whitespace()
                .eq(expected.split_ascii_whitespace())
            {
                return Err(INVALID);
            }
        }
        if columns.next().is_some() {
            return Err(INVALID);
        }
    }

    let mut names = BTreeSet::new();
    for row in rows {
        let (name, stats) = row.trim_start().split_once(':').ok_or(INVALID)?;
        if matches!(name, "" | "." | "..")
            || name.len() > 15
            || name.contains('/')
            || !name.bytes().all(|b| b.is_ascii_graphic())
            || !names.insert(name)
        {
            return Err(INVALID);
        }
        let mut fields = stats.split_ascii_whitespace();
        for _ in 0..16 {
            let value = fields.next().ok_or(INVALID)?;
            if !value.bytes().all(|b| b.is_ascii_digit()) || value.parse::<u64>().is_err() {
                return Err(INVALID);
            }
        }
        if fields.next().is_some() {
            return Err(INVALID);
        }
    }
    // The PC guest retains the kernel's default loopback name, even when offline.
    // PC 来宾即使离线也保留内核默认的 lo，缺失时拒绝报告接口数。
    if !names.remove("lo") {
        return Err(INVALID);
    }
    u32::try_from(names.len()).map_err(|_| INVALID)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::{self, Cursor};

    const HEADER: &str = "Inter-|   Receive                                                |  Transmit\n face |bytes    packets errs drop fifo frame compressed multicast|bytes    packets errs drop fifo colls carrier compressed\n";
    const ZERO: &str = "0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0";

    fn fixture(names: &[&str]) -> String {
        let mut text = String::from(HEADER);
        for name in names {
            text.push_str(&format!("{name:>6}: {ZERO}\n"));
        }
        text
    }

    #[test]
    fn loopback_only_is_zero_and_idle_interfaces_still_count() {
        // Check the API without sampling a host. / 只核对签名，不读取宿主。
        let _: fn() -> Result<u32, &'static str> = observe;
        assert_eq!(count(fixture(&["lo"]).as_bytes()), Ok(0));
        let input = fixture(&["eth0.7", "lo", "br-test", "wlan0"]);
        assert_eq!(count(input.as_bytes()), Ok(3));
        let busy = input.replacen(": 0", ":18446744073709551615", 1);
        assert_eq!(count(busy.as_bytes()), Ok(3));
    }

    #[test]
    fn reject_missing_duplicate_or_invalid_names() {
        for names in [
            vec![],
            vec!["eth0"],
            vec!["lo", "lo"],
            vec!["lo", "eth0", "eth0"],
            vec!["lo", ""],
            vec!["lo", "a b"],
            vec!["lo", "a/b"],
            vec!["lo", "a:b"],
            vec!["lo", "0123456789abcdef"],
        ] {
            assert_eq!(count(fixture(&names).as_bytes()), Err(INVALID));
        }
    }

    #[test]
    fn reject_partial_or_corrupt_snapshot_without_public_details() {
        let input = fixture(&["lo", "private"]);
        for bad in [
            String::new(),
            input.replace("Transmit", "Receive"),
            input.replace("carrier", "unknown"),
            input.replace("private:", "private"),
            input.trim_end().to_string(),
            format!("{input}\n"),
            input.replace(ZERO, "0 0 0"),
            input.replace(ZERO, &format!("{ZERO} 0")),
            input.replace(": 0", ": -1"),
            input.replace(": 0", ": +1"),
            input.replace(": 0", ": 18446744073709551616"),
            input.replace(": 0", ": 0\0"),
        ] {
            assert_eq!(count(bad.as_bytes()), Err(INVALID));
        }
        assert_eq!(count(&[0xff, 0x0a][..]), Err(INVALID));
    }

    #[test]
    fn bounded_even_when_input_never_ends() {
        let input = fixture(&["lo"]);
        let padding = " ".repeat(LIMIT as usize - input.len());
        let mut stream = Cursor::new(format!("{padding}{input}"));
        assert_eq!(count(&mut stream), Ok(0));
        stream.set_position(0);
        assert_eq!(count((&mut stream).chain(io::repeat(b' '))), Err(INVALID));
        let mut oversized = Cursor::new(vec![b' '; LIMIT as usize + 32]);
        assert_eq!(count(&mut oversized), Err(INVALID));
        assert_eq!(oversized.position(), LIMIT + 1);
    }

    #[test]
    fn no_partial_count_on_io_error() {
        struct Failed;
        impl Read for Failed {
            fn read(&mut self, _: &mut [u8]) -> io::Result<usize> {
                Err(io::Error::other("private interface detail"))
            }
        }
        assert_eq!(
            count(fixture(&["lo"]).as_bytes().chain(Failed)),
            Err(UNAVAILABLE)
        );
    }
}
