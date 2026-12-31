# PAOS Full • Wasm process / 独立 Wasm 进程

Linux x86-64 developer preview. One invocation, one instance. PAOS Core remains outside the interpreter. This nested Cargo workspace has its own dependency lock. Run these commands from this directory with the project's Rust toolchain. / Linux x86-64 开发者预览。每次调用新建一个实例，解释器与 Core 分离。本目录为单独锁定依赖的 Cargo 工作区，使用项目的 Rust 工具链执行以下命令。

```sh
cargo fmt --all --check
cargo test --release --locked
cargo clippy --locked --all-targets -- -D warnings
cargo build --release --locked
runner="${CARGO_TARGET_DIR:-target}/release/paos-runner"
"$runner" --check app.wasm
"$runner" app.wasm <input.txt >result.txt
```

- The operator supplies a pinned regular binary module from a trusted immutable store. No imports, WASI, start functions, model access or system calls are exposed to the guest. The check validates, instantiates and checks export types without invoking guest functions. / 操作方从可信不可修改的存储中提供经摘要核对的二进制普通文件。禁止导入、WASI、启动函数、模型访问和系统调用。检查会验证并实例化模块，核对导出类型，不调用应用函数。
- Export wasm32 `memory`, `alloc(i32 length) -> i32 pointer`, and `run(i32 pointer, i32 length) -> i64`. The worker writes stdin to the allocation and reads the returned high 32 bits as an offset and low 32 bits as the length. Output must be in bounds and valid UTF-8. Zero-length output is legal. A caller must discard all results on failure, signal or timeout. Valid output is still untrusted. / 导出上述内存及函数。工作进程将标准输入写入分配区，再按返回值高 32 位偏移和低 32 位长度读取结果。输出可为空，必须不越界且为有效 UTF-8。失败、信号或超时均丢弃结果。成功输出仍不可信。
- Limits per invocation are 8 MiB module, 2 MiB input, 256 KiB output, 32 MiB linear memory, one table of at most 65,536 elements, recursion depth 512 and 100 million fuel units. Linux limits apply before opening the module, with 256 MiB address space, 10 CPU seconds and zero core-file size, retaining stricter inherited limits. / 单次调用上限为模块 8 MiB、输入 2 MiB、输出 256 KiB、线性内存 32 MiB、一张不超过 65,536 项的表、递归深度 512 及一亿燃料单位。打开模块前设定 Linux 进程地址空间 256 MiB、CPU 10 秒、核心转储文件大小为零，保留继承的更严格限制。
- The supervisor must also enforce a wall timeout, run unprivileged, hide credentials, close unrelated descriptors and authorize inputs. Resource limits and interpretation alone do not isolate the native worker from the OS. / 监管方还须限制实际用时、降权、隔离密钥、关闭无关描述符并授权输入。资源限制及解释执行本身不足以将原生工作进程与操作系统隔离。

## Linked Rust dependencies / 链接的 Rust 依赖

`cargo tree --locked -e normal` for this Linux build. Registry versions and checksums, including inactive dependencies, are in Cargo.lock. The source repository's [Apache 2.0 terms](../../LICENSE) apply to PAOS. Retain the [upstream notices](THIRD-PARTY.txt) with distributions and review the toolchain and OS components separately. / 下表为 Linux 实际依赖树。锁文件含所有解析项版本与摘要。PAOS 遵循仓库许可；分发时随附上游声明，工具链和系统组件另行审核。

| Dependency / 依赖 | Version / 版本 | Upstream terms / 上游许可 |
| --- | --- | --- |
| wasmi, wasmi_core, wasmi_collections, wasmi_ir | 2.0.6 | MIT OR Apache-2.0 |
| wasmparser | 0.228.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| bitflags | 2.13.3 | MIT OR Apache-2.0 |
| rlimit | 0.12.0 | MIT |
| libc | 0.2.192 | MIT OR Apache-2.0 |
| spin | 0.9.9 | MIT |
| libm | 0.2.16 | MIT with bundled notices / 含附带声明 |

Upstream Wasmi and wasmparser permit Apache 2.0. The following MIT notices are copied from the exact locked sources. / Wasmi 与 wasmparser 可按 Apache 2.0 分发。附带 MIT 声明取自锁定版本的源码包。
