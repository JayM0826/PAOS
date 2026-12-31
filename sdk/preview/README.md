# PAOS Full developer SDK · Full 开发者工具包

Use a private developer preview bundle on an ordinary account. This SDK works from a directory outside PAOS. In a checkout the toolkit lives under `sdk/preview/`. In the extracted bundle it lives under `sdk/`. The commands below start at the bundle root. Use Python 3.11+ and put `rustc` with its `wasm32-unknown-unknown` standard library on PATH for building. A bundled application needs no compiler. For the console provide `qemu-system-x86_64` with TCG on PATH. The Full guest needs 1.5 GiB RAM and two virtual CPUs.

使用普通账户和私有开发者预览包，可在仓库外独立开发。仓库中的工具目录是 `sdk/preview/`，解包后是 `sdk/`，下文从解压目录启动。需要 Python 3.11+。构建需准备 `rustc` 和 `wasm32-unknown-unknown` 标准库。运行预构建应用时无需编译器。控制台需在 PATH 上找到支持 TCG 的 `qemu-system-x86_64`。Full 来宾使用 1.5 GiB 内存和两个虚拟 CPU。

## Build a snapshot tool · 构建资源快照工具

Use trusted source only. Rust compilation can read local files. Set up the compiler separately, then disconnect if desired. These commands create a project and a new package. Change the output path for each build. If you have a separate target sysroot and linker, append `--sysroot PATH --linker PATH` to `build`.

仅编译已审核的源码，Rust 编译期间可以读取本机文件。先单独准备工具链，之后可以离线操作。以下命令新建项目与包，每次构建需换用新输出路径。使用独立的目标标准库及链接器时，可在 `build` 后加 `--sysroot PATH --linker PATH`。

```sh
python -I -B sdk/paos.py new snapshot
python -I -B sdk/paos.py build snapshot snapshot.paos
python -I -B sdk/paos.py inspect snapshot.paos
```

Edit `snapshot/main.rs` to change what the application reports. The generated handler has this form.

编辑 `snapshot/main.rs` 更改输出。生成的处理函数形式如下。

```rust
fn app(input: &paos::Input) -> String {
    let r = input.resources.expect("resources.read");
    format!("{} CPUs, {} MiB free memory, {} MiB free disk", r.cpu, r.mem, r.disk)
}

paos::export!(app);
```

Keep the package's reviewed SHA-256 in a trusted location. `inspect` checks framing, lengths and the module header and prints a digest. It does not execute code, verify publisher identity or prove that the module runs. Verify the bundle's provenance and contents independently before running its Python code. The console checks the four boot inputs against the adjacent `SHA256SUMS` as an additional corruption check.

将审核后的 SHA-256 存放在可信位置。`inspect` 仅核对包结构、长度、模块头并打印摘要，不执行代码，不能认证发布者或证明模块可运行。运行 Python 工具前请独立核验预览包来源与内容。控制台还会对照同目录 `SHA256SUMS` 检查四个启动文件是否损坏。

## Start and grant access · 启动与授权

Use a new session path under a private, trusted parent directory. On Windows restrict access to the current account. On POSIX a pre-created session must be owned by the current user with mode 0700. Keep the bundle, session and local inputs stable while in use. No physical media, personal documents, network adapter or model key is needed.

在可信私有目录中选择新会话路径。Windows 请限制为当前账户访问。POSIX 上已创建的会话目录须为当前用户所有且权限为 0700。操作期间避免其他进程修改预览包、会话及输入。不需要实机介质、个人文档、网卡或模型密钥。

```sh
python -I -B sdk/paos.py console . session
```

Wait for `READY`. Type these commands one per line, replacing `PIN` with the independently checked 64 lowercase hex digits. Quote paths containing spaces. Commands return JSON. Check both `ok` and the returned task status.

等待 `READY` 后逐行输入以下命令，使用单独核验过的 64 位小写十六进制摘要替换 `PIN`。含空格的路径请使用引号。检查返回 JSON 的 `ok` 和任务状态。

```text
install snapshot.paos PIN
list
grant org.example.snapshot owner - 300
run org.example.snapshot
history org.example.snapshot
revoke org.example.snapshot owner
quit
```

Restart with the same command and session. Check `list` and `history org.example.snapshot`. Reports persist separately from session grants. After revocation a new run requires a new grant. A lost reply, timeout or crash may leave the outcome uncertain. Reopen the original volume and reconcile before taking further action. Never blindly repeat an operation. Keep `state.img` and `boot-*/` logs private. Back up a stopped session before upgrading.

用同一命令及会话路径重启。查看 `list` 和 `history org.example.snapshot`。报告持久保存，授权仅在会话内有效。撤权后再次运行需重新授权。丢失回复、超时或崩溃时可能无法确认结果，先重开原卷核对，禁止盲目重试。请私密保存 `state.img` 和 `boot-*/` 日志。升级前备份已停止的会话。

## Document workflow · 文档流程

Prepare a small synthetic UTF-8 text file named `note.txt` with a few repeated lines and a TODO. Inspect `examples/inspector.paos` first. Use its own approved digest in place of `PIN`. The owner may separately allow the `ai` actor to invoke the same tool on the same scope. This local request does not contact a model provider.

先创建合成 UTF-8 文档 `note.txt`，写入重复行和 TODO。检查 `examples/inspector.paos` 并用该包获批的摘要替换 `PIN`。所有者可在相同范围内单独允许 `ai` 主体调用同一工具。此本地请求不连接模型服务。

```text
install examples/inspector.paos PIN
put inbox note.txt note.txt
grant org.example.inspector owner inbox 300
run org.example.inspector
grant org.example.inspector ai inbox 120
invoke document.inspect
revoke org.example.inspector ai
watch org.example.inspector
put inbox second.txt note.txt
tasks
unwatch org.example.inspector
history org.example.inspector
quit
```

| Command / 命令 | Behavior / 行为 |
|---|---|
| `install FILE PIN`, `update FILE PIN` | Stream a reviewed package to the guest. Finish active tasks first. / 把审核过的包流式传给来宾。先完成活动任务。 |
| `rollback ID`, `uninstall ID` | Restore an available previous version or remove the application. Check grants again. / 恢复可用的旧版本或卸载应用，重新核对授权。 |
| `put SCOPE NAME FILE` | Copy a local UTF-8 file into a guest collection. Use a short ASCII scope. / 把本地 UTF-8 文件复制到来宾集合。范围名用简短 ASCII 字符串。 |
| `grant ID owner\|ai SCOPE TTL`, `revoke ID owner\|ai` | TTL in seconds (1–86400). Use `-` for resources. / 期限单位为秒，范围 1–86400。系统资源范围使用 `-`。 |
| `run ID`, `start ID`, `tasks`, `task N`, `cancel N` | Run synchronously or start, query and cancel session tasks. / 同步运行，或启动、查询和取消会话内任务。 |
| `watch ID`, `unwatch ID` | Subscribe to document updates through `put` after owner approval. / 获所有者授权后订阅经 `put` 写入的文档事件。 |
| `list`, `tools`, `call TOOL` (`invoke TOOL`) | Discover tools, then request an independently authorized local AI call. / 发现工具，再请求单独授权的本地 AI 调用。 |
| `history ID`, `logs ID`, `forget ID` | Review reports or logically remove current package history. Revocation alone retains reports. / 查看或逻辑删除当前包的历史报告，仅撤销权限仍保留报告。 |
| `quit` | Shut down and wait for QEMU to exit. / 关机并等待 QEMU 退出。 |

For scripted use, pass commands on stdin. JSON replies go to stdout and `READY` goes to stderr. On a denied request piped input stops. For expected denials use `with live.Console(bundle, session) as vm:` and check `vm.call("run", app_id)` from Python with `live.py` on the import path. Call from one owner thread only.

脚本可通过标准输入传入命令。JSON 回复写入标准输出，`READY` 写入标准错误。管道输入遇拒绝立即停止。如需验证预期拒绝，可将 `live.py` 所在目录加入 Python 导入路径，用 `with live.Console(bundle, session) as vm:` 检查 `vm.call("run", app_id)` 的结果。仅支持单一操作者线程。

## Choose a narrower snapshot · 缩小读取范围

Each manifest requests one capability. The five additional read capabilities below use the same Rust ABI as documents. Each successful capture supplies exactly one `Input.files` entry and leaves `Input.resources` empty. Names are logical labels inside the guest. Modules receive no path, socket, process handle or device handle.

每份清单声明一项能力。下面五项新增读取能力沿用文档的 Rust 接口。采集成功时 `Input.files` 只有一项，`Input.resources` 为空。名称只代表来宾内的逻辑条目。模块不会获得路径、套接字、进程或设备句柄。

| Manifest `cap` / 清单能力 | Grant scope / 授权范围 | Entry and contents / 条目及内容 |
|---|---|---|
| `files.read` | `work/note.txt` | `note.txt` from the `work` collection, UTF-8 only. Use one existing name from `put`. / 仅获取 `work` 集合中经 `put` 写入的一份 UTF-8 文件。 |
| `process.read` | `-` | `process.json` · `processes` counts visible processes. / 可见进程数。 |
| `network.read` | `-` | `network.json` · `interfaces` and `non_loopback` count interfaces. Neither proves connectivity. / 接口总数与非回环接口数，不能据此判断联网状态。 |
| `devices.read` | `-` | `devices.json` · `block_devices` counts block devices including virtual devices, excluding partitions. / 块设备数，含虚拟设备，不含分区。 |
| `events.read` | `-` | `events.txt` · up to 32 recent `put` changes in this session, one line per change. / 当前会话最多 32 条近期 `put` 变更，每行一条。 |

For example, before building a fresh snapshot project, change `cap` to `files.read` in `manifest.json` and replace the generated handler with the function below, keeping `paos::export!(app);`. After installation use `put work note.txt note.txt` with a synthetic file, then `grant ID owner work/note.txt 300` and `run ID`. Substitute the installed ID. Granting a whole collection requires a different capability, `documents.read`.

例如，在构建新项目之前将 `manifest.json` 中的 `cap` 改成 `files.read`，用下方函数替换生成的处理函数，保留 `paos::export!(app);`。安装后用 `put work note.txt note.txt` 导入合成样本，再执行 `grant ID owner work/note.txt 300` 和 `run ID`。请换成实际应用标识。读取整个集合需另用 `documents.read`。

```rust
fn app(input: &paos::Input) -> String {
    let [file] = input.files.as_slice() else { return "missing file".into() };
    format!("bytes={}", file.text.len())
}
```

## Preview contract · 预览契约

- `manifest.json` contains exactly `id`, `version`, `cap`, `tool`. IDs have three dot-separated segments, tool names two. Each segment uses 1–24 lowercase ASCII letters. Use a positive integer version below 2⁶³. Increment it for updates. / 清单恰含上述四项。标识分三段，工具名分两段，用点分隔，每段 1–24 个小写英文字母。版本为小于 2⁶³ 的正整数，更新时递增。
- `resources.read` supplies `Input.resources` with CPU count, available memory and disk MiB. `documents.read` supplies `Input.files` with UTF-8 `name` and `text`, at most 128 files and 512 KiB of text in total. `Input.prior` contains the previous report for this package, actor and scope, or an empty string. / 资源读取提供 CPU 数量、可用内存和磁盘 MiB 数。文档读取提供 UTF-8 文件名与正文，最多 128 份，总正文不超过 512 KiB。`Input.prior` 为同一包、主体及范围的上次报告或空字符串。
- The module has no imports. The interpreter supplies an input snapshot and accepts one UTF-8 report up to 256 KiB without NUL. A report may contain confidential data. Never copy private input into reports unless the owner explicitly needs it. / 模块不导入系统函数。解释器传入输入快照，接收不含 NUL 的 UTF-8 报告，最多 256 KiB。报告可能含敏感信息，除非所有者明确需要，避免将私有输入写进报告。
- A package comprises `PAOS2` and LF, a compact JSON header and LF, Wasm bytes and optional `asset.bin` bytes. The attachment is included in storage and digest checks. This ABI does not pass it to the handler. The default SDK package budget and default guest store quota are each 64 MiB, with a separate 8 MiB module limit. The store must fit other versions and apps too. Raising `build --quota` does not change the guest's policy. / 包由标识行、紧凑 JSON 头行、Wasm 字节及可选附件组成。附件计入存储和摘要校验，当前接口不向处理函数传递附件。SDK 默认包预算和来宾默认总配额均为 64 MiB，模块另限 8 MiB，存储还需容纳其他版本及应用。修改构建预算不会更改来宾策略。

Run `python -I -B sdk/test_preview_sdk.py` for offline host checks. This verifies the toolkit without booting QEMU. / 可在开发机执行该命令验证工具自身，不启动 QEMU。
