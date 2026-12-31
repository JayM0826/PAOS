//! Process-local PAOS Wasm worker. No WASI, imports, ambient grants or shared state.
//! PAOS 独立 Wasm 工作进程。无 WASI、导入、隐式授权或跨调用共享状态。
#![forbid(unsafe_code)]

use std::{
    env,
    fs::File,
    io::{self, Read, Write},
    path::Path,
    process::ExitCode,
};
use wasmi::{Config, Engine, Linker, Module, Store, StoreLimitsBuilder};

const MIB: usize = 1024 * 1024;
const MAX_MODULE: usize = 8 * MIB;
const MAX_INPUT: usize = 2 * MIB;
const MAX_OUTPUT: usize = 256 * 1024;
const MAX_MEMORY: usize = 32 * MIB;
const FUEL: u64 = 100_000_000;

type Result<T> = std::result::Result<T, &'static str>;

fn bounded(reader: impl Read, limit: usize) -> Result<Vec<u8>> {
    let mut bytes = Vec::new();
    reader
        .take((limit + 1) as u64)
        .read_to_end(&mut bytes)
        .map_err(|_| "read")?;
    if bytes.len() > limit {
        return Err("size");
    }
    Ok(bytes)
}

fn evaluate(module_bytes: &[u8], input: Option<&[u8]>) -> Result<Vec<u8>> {
    let mut config = Config::default();
    config
        .consume_fuel(true)
        .allow_start_fn(false)
        .ignore_custom_sections(true)
        .wasm_multi_memory(false)
        .set_max_recursion_depth(512);
    let engine = Engine::new(&config);
    let module = Module::new(&engine, module_bytes).map_err(|_| "module")?;
    if module.imports().next().is_some() {
        return Err("imports");
    }
    let limits = StoreLimitsBuilder::new()
        .instances(1)
        .memories(1)
        .memory_size(MAX_MEMORY)
        .tables(1)
        .table_elements(65536)
        .trap_on_grow_failure(true)
        .build();
    let mut store = Store::new(&engine, limits);
    store.limiter(|limits| limits);
    store.set_fuel(FUEL).map_err(|_| "fuel")?;
    // Start sections are rejected by the engine. Installation checks instantiate
    // data segments and verify types without calling guest code.
    // 引擎拒绝启动段。安装检查只初始化数据段并检查类型，不调用应用。
    let instance = Linker::new(&engine)
        .instantiate_and_start(&mut store, &module)
        .map_err(|_| "instantiate")?;
    let memory = instance.get_memory(&store, "memory").ok_or("memory")?;
    let alloc = instance
        .get_typed_func::<i32, i32>(&store, "alloc")
        .map_err(|_| "alloc ABI")?;
    let run = instance
        .get_typed_func::<(i32, i32), i64>(&store, "run")
        .map_err(|_| "run ABI")?;
    let Some(input) = input else {
        return Ok(Vec::new());
    };
    let n = i32::try_from(input.len()).map_err(|_| "input")?;
    let ptr = alloc.call(&mut store, n).map_err(|_| "alloc trap")?;
    let offset = usize::try_from(ptr).map_err(|_| "input range")?;
    memory
        .write(&mut store, offset, input)
        .map_err(|_| "input range")?;
    let packed = run.call(&mut store, (ptr, n)).map_err(|_| "run trap")? as u64;
    let start = (packed >> 32) as usize;
    let len = (packed & 0xffff_ffff) as usize;
    if len > MAX_OUTPUT {
        return Err("output size");
    }
    let end = start.checked_add(len).ok_or("output range")?;
    let bytes = memory.data(&store).get(start..end).ok_or("output range")?;
    std::str::from_utf8(bytes).map_err(|_| "output encoding")?;
    Ok(bytes.to_vec())
}

// Lower both limits before reading untrusted input. Keep stricter parent policy.
// 接收应用数据前收紧软硬限制；保留父进程更严格的限制。
fn limits() -> Result<()> {
    use rlimit::Resource;
    for (resource, max) in [
        (Resource::CORE, 0),
        (Resource::CPU, 10),
        (Resource::AS, 256 * MIB as u64),
    ] {
        let (soft, hard) = resource.get().map_err(|_| "getrlimit")?;
        resource
            .set(soft.min(max), hard.min(max))
            .map_err(|_| "setrlimit")?;
    }
    Ok(())
}

fn worker() -> Result<()> {
    limits()?;
    let args: Vec<_> = env::args_os().skip(1).collect();
    let (check, path) = match args.as_slice() {
        [flag, path] if flag == "--check" => (true, path),
        [path] if path != "--check" => (false, path),
        _ => return Err("usage: paos-runner [--check] MODULE_PATH"),
    };
    let file = File::open(Path::new(path)).map_err(|_| "open")?;
    if !file.metadata().map_err(|_| "metadata")?.is_file() {
        return Err("not a file");
    }
    let module = bounded(file, MAX_MODULE)?;
    let input = if check {
        None
    } else {
        Some(bounded(io::stdin().lock(), MAX_INPUT)?)
    };
    let output = evaluate(&module, input.as_deref())?;
    let mut stdout = io::stdout().lock();
    stdout
        .write_all(&output)
        .and_then(|()| stdout.flush())
        .map_err(|_| "write")
}

fn main() -> ExitCode {
    match worker() {
        Ok(()) => ExitCode::SUCCESS,
        Err(reason) => {
            eprintln!("paos-runner: {reason}");
            ExitCode::FAILURE
        }
    }
}
