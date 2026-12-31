//! PAOS Full preview. Only the operator-approved snapshot is sent to the guest module.
//! PAOS Full 预览。应用只接收操作员授权的快照。
use std::cell::Cell;

#[derive(Debug, PartialEq)]
pub struct File {
    pub name: String,
    pub text: String,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Resources {
    pub cpu: u64,
    /// Available memory (MiB). / 可用内存 (MiB)。
    pub mem: u64,
    /// Available storage (MiB). / 可用存储 (MiB)。
    pub disk: u64,
}

#[derive(Debug, PartialEq)]
pub struct Input {
    pub files: Vec<File>,
    pub resources: Option<Resources>,
    /// Last committed report or an empty string. / 上次提交的报告或空字符串。
    pub prior: String,
}

fn decode(hex: &str) -> Option<String> {
    fn digit(n: u8) -> Option<u8> {
        match n {
            b'0'..=b'9' => Some(n - b'0'),
            b'a'..=b'f' => Some(n - b'a' + 10),
            _ => None,
        }
    }
    let mut pairs = hex.as_bytes().chunks_exact(2);
    if !pairs.remainder().is_empty() {
        return None;
    }
    let bytes: Option<Vec<u8>> = pairs
        .by_ref()
        .map(|p| Some(16 * digit(p[0])? + digit(p[1])?))
        .collect();
    String::from_utf8(bytes?).ok()
}

fn parse(raw: &[u8]) -> Option<Input> {
    let mut rows = std::str::from_utf8(raw)
        .ok()?
        .strip_suffix('\n')?
        .split('\n');
    let prior = decode(rows.next_back()?.strip_prefix("prior\t")?)?;
    let mut files = Vec::new();
    let resources = if let Some(count) = rows.clone().next().and_then(|s| s.strip_prefix("cpu\t")) {
        rows.next()?;
        let snapshot = Resources {
            cpu: count.parse().ok()?,
            mem: rows.next()?.strip_prefix("mem\t")?.parse().ok()?,
            disk: rows.next()?.strip_prefix("disk\t")?.parse().ok()?,
        };
        if rows.next().is_some() {
            return None;
        }
        Some(snapshot)
    } else {
        for row in rows {
            let (name, text) = row.strip_prefix("file\t")?.split_once('\t')?;
            files.push(File {
                name: decode(name)?,
                text: decode(text)?,
            });
        }
        None
    };
    Some(Input {
        files,
        resources,
        prior,
    })
}

// Keep both buffers owned by the module; no dereference of a caller-supplied
// pointer. / 模块持有缓冲区，不解引用调用者传入的任意指针。
thread_local! {
    static INPUT: Cell<Vec<u8>> = const { Cell::new(Vec::new()) };
    static OUTPUT: Cell<String> = const { Cell::new(String::new()) };
}

#[doc(hidden)]
pub fn allocate(len: u32) -> u32 {
    assert!(len <= 2 * 1024 * 1024);
    let buffer = vec![0; len as usize];
    let addr = buffer.as_ptr() as u32;
    INPUT.set(buffer);
    addr
}

#[doc(hidden)]
pub fn dispatch(ptr: u32, len: u32, app: fn(&Input) -> String) -> u64 {
    let raw = INPUT.take();
    assert_eq!((ptr, len), (raw.as_ptr() as u32, raw.len() as u32));
    let input = parse(&raw).expect("invalid PAOS input");
    drop(raw);
    let report = app(&input);
    assert!(report.len() <= 256 * 1024);
    let result = ((report.as_ptr() as u64) << 32) | report.len() as u64;
    OUTPUT.set(report);
    result
}

#[macro_export]
macro_rules! export {
    ($handler:path) => {
        #[unsafe(no_mangle)]
        pub extern "C" fn alloc(len: u32) -> u32 {
            $crate::allocate(len)
        }
        #[unsafe(no_mangle)]
        pub extern "C" fn run(ptr: u32, len: u32) -> u64 {
            $crate::dispatch(ptr, len, $handler)
        }
    };
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn utf8_roundtrip() {
        let data = parse(b"file\t61\te4b8ad0a09\nfile\t62\t\nprior\t310a\n").unwrap();
        assert_eq!(data.files[0].text, "中\n\t");
        assert_eq!(data.files[1].text, "");
        assert_eq!(data.prior, "1\n");
        assert_eq!(data.resources, None);
    }

    #[test]
    fn resource_snapshot() {
        let data = parse(b"cpu\t2\nmem\t10\ndisk\t123\nprior\t\n").unwrap();
        assert!(data.files.is_empty());
        assert_eq!(
            data.resources,
            Some(Resources {
                cpu: 2,
                mem: 10,
                disk: 123
            })
        );
    }

    #[test]
    fn reject_malformed_or_mixed_inputs() {
        for raw in [
            "prior\tff\n",
            "file\t61\t0\nprior\t\n",
            "prior\t",
            "prior\t\nprior\t\n",
            "cpu\t2\nmem\t10\ndisk\t123\nfile\t61\t62\nprior\t\n",
        ] {
            assert!(parse(raw.as_bytes()).is_none());
        }
    }
}
