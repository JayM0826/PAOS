//! PC Live storage counters, observed in this process's Linux namespace.
//! PC Live 存储计数仅反映当前进程的 Linux 命名空间，不打开设备或返回路径。

const UNAVAILABLE: &str = "PC storage unavailable";

/// No caller-selected paths or mounts. PID 1 still owns the safety checks.
/// 不接受外部路径或挂载参数，安全检查仍由 PID 1 执行。
pub(crate) fn observe() -> Result<(u32, u32, u64), &'static str> {
    #[cfg(target_os = "linux")]
    {
        use std::fs::File;
        let mounts = File::open("/proc/self/mountinfo").map_err(|_| UNAVAILABLE)?;
        let swaps = File::open("/proc/swaps").map_err(|_| UNAVAILABLE)?;
        tables::summary(mounts, swaps)
    }
    #[cfg(not(target_os = "linux"))]
    Err(UNAVAILABLE)
}

#[cfg(any(target_os = "linux", test))]
mod tables {
    use super::UNAVAILABLE;
    use std::collections::BTreeSet;
    use std::io::Read;
    use std::str::FromStr;

    const MAX_BYTES: usize = 128 * 1024;
    const MAX_LINE: usize = 4096;
    const MAX_ROWS: usize = 512;

    // Proc files need not have a useful stat size. Reject a truncated last row.
    // proc 文件的 stat 大小不足以限流，单独限制读取量并拒绝末行截断。
    fn table(reader: impl Read) -> Option<String> {
        let mut text = String::new();
        reader
            .take(MAX_BYTES as u64 + 1)
            .read_to_string(&mut text)
            .ok()?;
        if text.len() > MAX_BYTES
            || !text.ends_with('\n')
            || text
                .bytes()
                .any(|b| b.is_ascii_control() && !matches!(b, b'\n' | b'\t'))
            || text
                .lines()
                .any(|line| line.is_empty() || line.len() > MAX_LINE)
            || text.lines().count() > MAX_ROWS
        {
            return None;
        }
        Some(text)
    }

    fn decimal<T: FromStr>(field: &str) -> Option<T> {
        if field.is_empty()
            || (field.len() > 1 && field.starts_with('0'))
            || !field.bytes().all(|b| b.is_ascii_digit())
        {
            return None;
        }
        field.parse().ok()
    }

    // Escaped spaces, tabs, newlines and backslashes remain opaque.
    // 保留内核的路径转义，禁止歧义写法，不解析或访问路径所指对象。
    fn absolute(field: &str) -> bool {
        field == "/"
            || (field.starts_with('/')
                && field[1..].split('/').all(|p| !matches!(p, "" | "." | ".."))
                && field.split('\\').skip(1).all(|part| {
                    ["040", "011", "012", "134"]
                        .iter()
                        .any(|prefix| part.starts_with(prefix))
                }))
    }

    fn options(field: &str) -> bool {
        let mut parts = field.split(',');
        matches!(parts.next(), Some("ro" | "rw"))
            && parts.all(|item| !matches!(item, "" | "ro" | "rw"))
    }

    fn optional_tag(field: &str) -> bool {
        matches!(field, "unbindable" | "idmapped")
            || field.split_once(':').is_some_and(|(tag, number)| {
                matches!(tag, "shared" | "master" | "propagate_from")
                    && decimal::<u32>(number).is_some_and(|n| n > 0)
            })
    }

    fn mounts(text: &str) -> Option<(u32, u64)> {
        let mut ids = BTreeSet::new();
        let mut count = 0;
        let mut kib = None;
        for line in text.lines() {
            let fields: Vec<_> = line.split_ascii_whitespace().collect();
            let [id, parent, device, root, target, flags, tags @ .., "-", fs, source, super_opts] =
                fields.as_slice()
            else {
                return None;
            };
            let id = decimal::<u32>(id)?;
            decimal::<u32>(parent)?;
            let (major, minor) = device.split_once(':')?;
            let major = decimal::<u32>(major)?;
            decimal::<u32>(minor)?;
            if id == 0
                || !ids.insert(id)
                || !absolute(root)
                || !absolute(target)
                || !options(flags)
                || !options(super_opts)
                || !tags.iter().all(|tag| optional_tag(tag))
                || *target == "/sys/firmware/efi/efivars"
            {
                return None;
            }

            // Same nonzero-major rule as init.sh. Count mounts, not unique devices.
            // 与 init.sh 采用相同的非零主设备号判断，按挂载记录而非设备去重。
            count += u32::from(major != 0);
            if *target != "/state" {
                continue;
            }
            if kib.is_some()
                || major != 0
                || *root != "/"
                || *fs != "tmpfs"
                || *source != "tmpfs"
                || flags
                    .split(',')
                    .any(|item| item == "size" || item.starts_with("size="))
                || super_opts.split(',').any(|item| item == "size")
            {
                return None;
            }
            // tmpfs reports its configured limit in KiB after the separator.
            // 分隔符之后才是 tmpfs 的容量配置，不能以已用量或默认值替代。
            let mut sizes = super_opts
                .split(',')
                .filter_map(|opt| opt.strip_prefix("size="));
            let size = decimal::<u64>(sizes.next()?.strip_suffix('k')?)?;
            if size == 0 || sizes.next().is_some() {
                return None;
            }
            kib = Some(size);
        }
        Some((count, kib?))
    }

    fn swaps(text: &str) -> Option<u32> {
        let mut rows = text.lines();
        if !rows
            .next()?
            .split_ascii_whitespace()
            .eq(["Filename", "Type", "Size", "Used", "Priority"])
        {
            return None;
        }
        let mut seen = BTreeSet::new();
        for line in rows {
            let mut cols = line.split_ascii_whitespace();
            let name = cols.next()?;
            let kind = cols.next()?;
            let size = decimal::<u64>(cols.next()?)?;
            let used = decimal::<u64>(cols.next()?)?;
            let priority = cols.next()?;
            if !absolute(name)
                || name == "/"
                || !seen.insert(name)
                || !matches!(kind, "file" | "partition")
                || size == 0
                || used > size
                || priority.parse::<i32>().ok()?.to_string() != priority
                || cols.next().is_some()
            {
                return None;
            }
        }
        u32::try_from(seen.len()).ok()
    }

    pub(super) fn summary(m: impl Read, s: impl Read) -> Result<(u32, u32, u64), &'static str> {
        let (count, kib) = table(m).and_then(|text| mounts(&text)).ok_or(UNAVAILABLE)?;
        let swap_count = table(s).and_then(|text| swaps(&text)).ok_or(UNAVAILABLE)?;
        Ok((count, swap_count, kib))
    }

    #[cfg(test)]
    mod tests {
        use super::*;

        const STATE: &str = "18 1 0:23 / /state rw,nosuid,nodev,noexec,relatime - tmpfs tmpfs rw,size=65536k,nr_inodes=1024,mode=700,uid=1101,gid=1101\n";
        const HEADER: &str = "Filename\t\t\t\tType\t\tSize\t\tUsed\t\tPriority\n";

        #[test]
        fn live_defaults_and_volatile_state() {
            let input = format!(
                "15 1 0:5 / /dev rw,nosuid,noexec - devtmpfs devtmpfs rw,size=123k\n\
                                 16 1 0:6 / /proc rw,nosuid,nodev,noexec - proc proc rw\n\
                                 17 1 0:7 / /sys rw,nosuid,nodev,noexec - sysfs sysfs rw\n{STATE}"
            );
            assert_eq!(
                summary(input.as_bytes(), HEADER.as_bytes()),
                Ok((0, 0, 65536))
            );
        }

        #[test]
        fn counts_records_and_preserves_observed_capacity() {
            let mounts = b"1 0 8:1 / / ro shared:9 - ext4 /dev/example ro,errors=remount-ro\n\
                           2 1 8:1 /folder\\040one /again rw master:9 - ext4 /dev/example rw\n\
                           3 1 0:7 / /state rw - tmpfs tmpfs rw,mode=700,size=32768k\n";
            let swaps = format!(
                "{HEADER}/dev/example2\tpartition 1024 0 -2\n/swap\\040file file 4096 1 20\n"
            );
            assert_eq!(summary(&mounts[..], swaps.as_bytes()), Ok((2, 2, 32768)));
        }

        #[test]
        fn missing_ambiguous_or_incompatible_state() {
            for invalid in [
                String::new(),
                STATE.repeat(2),
                format!("{STATE}{}", STATE.replacen("18 ", "19 ", 1)),
                STATE.replace("/state", "/state2"),
                STATE.replace("0:23", "8:1"),
                STATE.replace("0:23", "+0:23"),
                STATE.replace("0:23", "0:"),
                STATE.replace("tmpfs tmpfs", "tmpfs none"),
                STATE.replace("tmpfs tmpfs", "ext4 tmpfs"),
                STATE.replace("/ /state", "/sub /state"),
                STATE.replace(" - ", " "),
                STATE.replace(" - ", " shared:bad - "),
                STATE.replace(" - ", " - - "),
                STATE.replace("size=65536k,", ""),
                STATE.replace("rw,nosuid", "rw,size=1k,nosuid"),
                STATE.replace("65536k", "65536k,size=1k"),
                STATE.replace("65536k", "65536k,size"),
                STATE.replace("65536k", "0k"),
                STATE.replace("65536k", "64%"),
                STATE.replace("65536k", "18446744073709551616k"),
                format!("{STATE}19 1 0:4 / /sys/firmware/efi/efivars rw - efivarfs efivarfs rw\n"),
            ] {
                assert_eq!(
                    summary(invalid.as_bytes(), HEADER.as_bytes()),
                    Err(UNAVAILABLE)
                );
            }
        }

        #[test]
        fn malformed_swap_or_partial_input_never_means_zero() {
            for invalid in [
                String::new(),
                HEADER.trim_end().to_owned(),
                format!("{HEADER}{HEADER}"),
                HEADER.replace("Used", "Free"),
                format!("{HEADER}secret file 1 0 -2\n"),
                format!("{HEADER}/hidden file 1 2 -2\n"),
                format!("{HEADER}/a partition 0 0 -1\n"),
                format!("{HEADER}/a block 10 0 -1\n"),
                format!("{HEADER}/a file 10 0 +2\n"),
                format!("{HEADER}/a file 10 0 -1 extra\n"),
                format!("{HEADER}/a file 10 0 -1\n/a file 10 0 -2\n"),
            ] {
                assert_eq!(
                    summary(STATE.as_bytes(), invalid.as_bytes()),
                    Err(UNAVAILABLE)
                );
            }
        }

        #[test]
        fn bounded_reads_and_errors() {
            struct Failure;
            impl Read for Failure {
                fn read(&mut self, _: &mut [u8]) -> std::io::Result<usize> {
                    Err(std::io::Error::other("untrusted diagnostic"))
                }
            }
            assert_eq!(
                summary(STATE.as_bytes().chain(Failure), HEADER.as_bytes()),
                Err(UNAVAILABLE)
            );
            assert_eq!(
                summary(STATE.as_bytes(), HEADER.as_bytes().chain(Failure)),
                Err(UNAVAILABLE)
            );
            let mut large = std::io::repeat(b'x');
            assert!(table(&mut large).is_none());
            assert!(table(format!("{}\n", "x".repeat(MAX_LINE + 1)).as_bytes()).is_none());
            assert!(table("x\n".repeat(MAX_ROWS + 1).as_bytes()).is_none());
            assert!(table(&b"bad\0line\n"[..]).is_none());
            assert!(table(&b"\xff\n"[..]).is_none());
            assert!(table(STATE.trim_end().as_bytes()).is_none());
        }

        #[cfg(not(target_os = "linux"))]
        #[test]
        fn other_targets_cannot_fabricate_guest_state() {
            assert_eq!(super::super::observe(), Err(UNAVAILABLE));
        }
    }
}
