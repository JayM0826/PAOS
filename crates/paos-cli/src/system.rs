//! Bounded local control pipe. The account owning both ends is trusted.
//! 有界本地控制管道，信任持有两端的同一操作系统账户。
use paos_core::system::{Error, System, MAX_REQUEST};
use serde_json::json;
use std::io::{self, BufRead, Read, Write};
use std::path::Path;
use std::process::ExitCode;

fn serve(args: &[String], mut input: impl BufRead, mut out: impl Write) -> Result<(), Error> {
    let [mode, path, owner] = args else {
        return Err(Error::Invalid);
    };
    let path = Path::new(path);
    let mut core = match mode.as_str() {
        "system-upgrade" => System::upgrade_bound(path, owner)?,
        "system-init" => System::create_bound(path, owner)?,
        "system-open" => System::open_bound(path, false, owner)?,
        "system-read" => System::open_bound(path, true, owner)?,
        _ => return Err(Error::Invalid),
    };
    let mut line = String::new();
    loop {
        line.clear();
        let n = input
            .by_ref()
            .take(MAX_REQUEST as u64 + 2)
            .read_line(&mut line)
            .map_err(|_| Error::Invalid)?;
        if n == 0 {
            return Ok(());
        }
        if n > MAX_REQUEST + 1 || line.pop() != Some('\n') {
            return Err(Error::Invalid);
        }
        let response = match core.execute_json(&line) {
            Ok(value) => json!({"ok":value}),
            Err(e) => json!({"error":e.code()}),
        };
        writeln!(out, "{response}")
            .and_then(|_| out.flush())
            .map_err(|_| Error::Invalid)?;
    }
}

pub(super) fn run(args: &[String]) -> ExitCode {
    match serve(args, io::stdin().lock(), io::stdout().lock()) {
        Ok(()) => ExitCode::SUCCESS,
        Err(err) => {
            let _ = writeln!(io::stderr().lock(), "{}", json!({"error":err.code()}));
            ExitCode::FAILURE
        }
    }
}
