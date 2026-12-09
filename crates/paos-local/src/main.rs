#![forbid(unsafe_code)]

#[cfg(target_os = "linux")]
mod linux;
#[cfg(any(target_os = "linux", test))]
mod protocol;

use std::io::{self, Write};
use std::process::ExitCode;

fn main() -> ExitCode {
    #[cfg(target_os = "linux")]
    {
        match linux::run() {
            Ok(code) => code,
            Err(error) => {
                let _ = writeln!(io::stderr().lock(), "{error}");
                ExitCode::FAILURE
            }
        }
    }
    #[cfg(not(target_os = "linux"))]
    {
        let _ = writeln!(io::stderr().lock(), "paos-locald requires Linux.");
        ExitCode::FAILURE
    }
}
