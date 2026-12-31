//! Byte fixtures exercise the shipped process and wire ABI without a WAT dependency.
//! 使用字节样本验证真实进程及 ABI，无需额外的 WAT 工具。
use std::{
    fs,
    io::Write,
    path::PathBuf,
    process::{Command, Output, Stdio},
    sync::atomic::{AtomicUsize, Ordering},
};

fn section(module: &mut Vec<u8>, tag: u8, content: &[u8]) {
    assert!(content.len() < 128);
    module.extend([tag, content.len() as u8]);
    module.extend(content);
}

// alloc returns offset 8. Default run packs the received offset and length.
// alloc 返回偏移 8；默认 run 打包传入的指针和长度。
const ECHO: &[u8] = &[0x20, 0, 0xad, 0x42, 32, 0x86, 0x20, 1, 0xad, 0x84];

fn module(body: &[u8], import: bool, start: bool) -> Vec<u8> {
    let mut wasm = b"\0asm\x01\0\0\0".to_vec();
    section(
        &mut wasm,
        1,
        &[
            3, 0x60, 1, 127, 1, 127, 0x60, 2, 127, 127, 1, 126, 0x60, 0, 0,
        ],
    );
    if import {
        // A host global never becomes available to the module.
        section(&mut wasm, 2, &[1, 1, b'h', 1, b'g', 3, 127, 0]);
    }
    section(&mut wasm, 3, &[3, 0, 1, 2]);
    section(&mut wasm, 5, &[1, 0, 1]);
    section(
        &mut wasm,
        7,
        b"\x03\x06memory\x02\0\x05alloc\0\0\x03run\0\x01",
    );
    if start {
        section(&mut wasm, 8, &[2]);
    }
    let mut code = vec![3, 4, 0, 0x41, 8, 0x0b, (body.len() + 2) as u8, 0];
    code.extend(body);
    code.extend([0x0b, 2, 0, 0x0b]);
    section(&mut wasm, 10, &code);
    wasm
}

struct Fixture(PathBuf);

impl Fixture {
    fn new(wasm: &[u8]) -> Self {
        static SEQ: AtomicUsize = AtomicUsize::new(0);
        let path = std::env::temp_dir().join(format!(
            "runner-{}-{}.wasm",
            std::process::id(),
            SEQ.fetch_add(1, Ordering::Relaxed)
        ));
        fs::File::create_new(&path)
            .unwrap()
            .write_all(wasm)
            .unwrap();
        Self(path)
    }

    fn launch(&self, check: bool, input: &[u8]) -> Output {
        let mut command = Command::new(env!("CARGO_BIN_EXE_paos-runner"));
        if check {
            command.arg("--check");
        }
        let mut child = command
            .arg(&self.0)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()
            .unwrap();
        let mut stdin = child.stdin.take().unwrap();
        stdin.write_all(input).unwrap();
        drop(stdin);
        child.wait_with_output().unwrap()
    }

    fn reject(&self, check: bool, input: &[u8]) {
        let out = self.launch(check, input);
        assert_eq!(out.status.code(), Some(1));
        assert!(out.stdout.is_empty());
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        fs::remove_file(&self.0).unwrap();
    }
}

#[test]
fn utf8_and_empty_round_trip() {
    let app = Fixture::new(&module(ECHO, false, false));
    assert!(app.launch(true, b"").status.success());
    for input in ["文档 ✅\n", ""] {
        let out = app.launch(false, input.as_bytes());
        assert!(out.status.success(), "{:?}", out.stderr);
        assert_eq!(out.stdout, input.as_bytes());
    }
    app.reject(false, &[255]); // UTF-8 outputs only.
}

#[test]
fn denies_invalid_modules_and_ambient_access() {
    Fixture::new(b"not wasm").reject(true, b"");
    Fixture::new(&module(ECHO, true, false)).reject(true, b"");
    Fixture::new(&module(ECHO, false, true)).reject(true, b"");
    let mut wrong_abi = module(ECHO, false, false);
    let name = wrong_abi.windows(3).position(|x| x == b"run").unwrap();
    wrong_abi[name] = b'R';
    Fixture::new(&wrong_abi).reject(true, b"");
}

#[test]
fn check_never_invokes_run_and_execution_is_metered() {
    // loop { br 0 }; unreachable
    let looping = Fixture::new(&module(&[3, 0x40, 0x0c, 0, 0x0b, 0], false, false));
    assert!(looping.launch(true, b"").status.success());
    looping.reject(false, b"");
}

#[test]
fn rejects_out_of_bounds_and_oversize() {
    let echo = Fixture::new(&module(ECHO, false, false));
    echo.reject(false, &vec![0; 65536]); // input crosses the page by 8 bytes
    echo.reject(false, &vec![0; 2 * 1024 * 1024 + 1]);
    // i64.const 262145
    Fixture::new(&module(&[0x42, 0x81, 0x80, 0x10], false, false)).reject(false, b"");
    // Offset 65536 with length one (outside the only memory page)
    Fixture::new(&module(
        &[0x42, 0x81, 0x80, 0x80, 0x80, 0x80, 0x80, 0xc0, 0],
        false,
        false,
    ))
    .reject(false, b"");
    Fixture::new(&vec![0; 8 * 1024 * 1024 + 1]).reject(true, b"");
}

#[test]
fn cannot_grow_above_memory_budget() {
    // memory.grow 512 pages from an initial page; drop; i64.const 0
    let app = Fixture::new(&module(
        &[0x41, 0x80, 4, 0x40, 0, 0x1a, 0x42, 0],
        false,
        false,
    ));
    assert!(app.launch(true, b"").status.success());
    app.reject(false, b"");
}
#[cfg(target_os = "linux")]
#[test]
fn process_limits_apply_before_stdin() {
    use std::time::{Duration, Instant};
    let app = Fixture::new(&module(ECHO, false, false));
    let mut child = Command::new(env!("CARGO_BIN_EXE_paos-runner"))
        .arg(&app.0)
        .stdin(Stdio::piped())
        .spawn()
        .unwrap();
    let proc = format!("/proc/{}/limits", child.id());
    let until = Instant::now() + Duration::from_secs(3);
    let limited = loop {
        let ranges = fs::read_to_string(&proc).unwrap();
        let bound = |name: &str, cap: u64| {
            let Some(line) = ranges.lines().find_map(|l| l.strip_prefix(name)) else {
                return false;
            };
            let mut fields = line.split_whitespace();
            (0..2).all(|_| {
                fields
                    .next()
                    .and_then(|s| s.parse::<u64>().ok())
                    .is_some_and(|n| n <= cap)
            })
        };
        if bound("Max address space", 268435456)
            && bound("Max cpu time", 10)
            && bound("Max core file size", 0)
        {
            break true;
        }
        if Instant::now() >= until {
            break false;
        }
        std::thread::sleep(Duration::from_millis(5));
    };
    drop(child.stdin.take());
    assert!(child.wait().unwrap().success());
    assert!(limited);
}
