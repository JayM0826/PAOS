# ADR-063 · Local application packages and the SDK / 本地应用包与 SDK

[Architecture §1](../en/PAOS-Architecture-v0.5-en.md#ai-principals) · [架构第 1 章](../zh/PAOS-Architecture-v0.5-zh.md#ai-principals) · [ADR-062](ADR-062-local-domain.md) · [Plan / 计划](../../management/PLAN-321-380.md)

**Scope / 范围** · Linux Full preview, batches 341–350. This decision explores REQ-048 through REQ-051 and REQ-071. The canonical contracts and the status of all formal tests, including CTS-052 through CTS-055 and CTS-080, remain unchanged.

第 341–350 批 Linux Full 预览，探索 REQ-048 至 REQ-051 及 REQ-071。规范契约及包括 CTS-052 至 CTS-055、CTS-080 在内的所有正式测试状态保持不变。

## Decision / 架构决策

A developer can package a local reading or an integer expression without rebuilding Full. A trusted operator chooses the exact package and resource for each run. The system supplies one measured integer. This keeps file contents, system handles and the authority to request more data outside the program.

开发者可独立打包本地读数或整数表达式，无需重新构建 Full。每次运行由可信操作员选定确切的包和资源。系统仅提供一个实测整数，程序接触不到文件正文、系统句柄或请求更多数据的权限。

### Package and trust / 包格式与信任

The [offline SDK](../../sdk/apps/paos_app.py) builds and inspects canonical ASCII JSON up to 1,280 bytes. API 1 accepts exactly `api`, `id`, `version`, `cap` and `wasm`. An ID has three dot-separated groups of 1–12 lowercase ASCII letters. Versions are integers 1–999. Choose one capability, either `memory.read` or `file.inspect`. An empty `wasm` returns the reading unchanged. Otherwise it contains a lowercase hexadecimal module.

[离线 SDK](../../sdk/apps/paos_app.py)构建并检查最多 1,280 字节的规范 ASCII JSON。API 1 仅接受 `api`、`id`、`version`、`cap` 和 `wasm` 五个字段。标识由三组小写 ASCII 字母组成，每组 1 至 12 个字母，以点分隔。版本为 1 至 999 的整数。仅可选择 `memory.read` 或 `file.inspect` 其中一项。`wasm` 为空字符串时原样返回读数，否则保存小写十六进制模块。

Obtain the approved SHA-256 digest through a separate trusted review. A digest confirms byte equality only. Neither the app ID nor a digest bundled with the package authenticates its publisher. The [registry](../../distribution/unified/package_store.py) checks the exact bytes, schema and module again. Stage one upload in memory in chunks of up to 48 bytes. Abort or restart discards an unfinished upload. Publish only a complete, validated package. Installation conveys no authority.

通过独立可信审核获取获批的 SHA-256 摘要。摘要仅用于确认字节一致，应用标识和随包提供的摘要均无法认证发布者。[注册表](../../distribution/unified/package_store.py)重新核验原始字节、结构及模块。一次只在内存暂存一个上传，每块最多 48 字节。中止或重启会丢弃未完成的上传。仅发布完整且校验通过的包。安装不产生授权。

### Core and consent / Core 与同意

The [domain service](../../distribution/unified/domain_service.py) serializes owner commands under the domain lock. Neither `alpha` nor `beta` can invoke package management, execution or history. A trusted `pkg run` command authorizes one read for the active ID and digest. The [package service](../../distribution/unified/package_service.py) fixes the selected file name and revision and rechecks that revision when reading its ASCII byte count. A memory request accepts no name and returns available MiB. There is no permission to write, lock, unlock or send data to a model.

[域服务](../../distribution/unified/domain_service.py)在域锁内串行处理所有者指令。`alpha` 和 `beta` 均无权管理包、运行包或查询包历史。可信 `pkg run` 指令仅批准当前标识与摘要对应的一次读取。[包服务](../../distribution/unified/package_service.py)固定所选文件的名称和版本，读取 ASCII 字节数时复核版本。内存请求不接受文件名，返回可用内存的 MiB 数。应用无权写入、设置或解除写保护，也无权向模型外发数据。

The [Core adapter](../../distribution/unified/agent_core.py) binds the digest to a local session device `app.<pin>`. The operator is the requester. For run number `n`, authorize `app.task.<n>` with `app.permit.<n>` for that device's capability. Never substitute a generic agent. Rust Core checks the read and its receipt. The trusted host enforces the selected file revision and computes the optional program result separately. The Core receipt covers the reading only. Per-entry SHA-256 checksums detect mismatched stored outputs or retired digests without replay. They cannot authenticate a replaced volume. Use `pkg history N` to inspect an earlier record.

[Core 适配器](../../distribution/unified/agent_core.py)将摘要绑定至本地会话设备 `app.<pin>`。请求主体为操作员。对运行编号 `n`，通过 `app.permit.<n>` 为 `app.task.<n>` 授予目标设备能力的单次许可，禁止回退至通用智能体。Rust Core 核验读取与回执。可信宿主约束所选文件版本，另行计算可选程序的输出。Core 回执仅覆盖原始读数。逐条 SHA-256 校验可在不重放时检测已存结果或已卸载包摘要不一致，不能认证被替换的整卷。用 `pkg history N` 查看旧记录。

### Execution boundary / 执行边界

The [interpreter](../../distribution/unified/wasm_app.py) validates a strict WebAssembly MVP subset in the service process. A module of up to 512 bytes exports only `run(i32) -> i32`. Allow at most 32 straight-line instructions plus the final `end`, stack depth at most 32 and exactly one result. Accept `local.get 0`, `i32.const` from 0 to 63, and i32 add, subtract, multiply, AND, OR, XOR and logical right shift. Use the low five bits for the shift count. Input is 0 through 2³¹−1. Each operation wraps to 32 bits and the output is unsigned. Reject imports, memory, extra locals, branches, loops, calls, noncanonical encodings and extra sections. The package receives no callback or native code entry point.

[解释器](../../distribution/unified/wasm_app.py)在服务进程内验证严格的 WebAssembly MVP 子集。模块最多 512 字节，仅导出 `run(i32) -> i32`。最多 32 条直线指令加末尾 `end`，栈深最多 32，最终只允许一个结果。接受 `local.get 0`、0 至 63 的 `i32.const`，以及 i32 加、减、乘、按位与、或、异或和逻辑右移。移位量取低五位。输入为 0 至 2³¹−1，每步保留低 32 位，输出为无符号整数。拒绝导入、内存、额外局部变量、分支、循环、调用、非规范编码及多余节。包无法取得宿主回调或原生代码入口。

### Compatibility, removal and recovery / 兼容、移除与恢复

- Existing `domain.1` volumes without `packages` open with an empty registry and history. A package commit stores these together under `packages`. Older readers may reject the extended snapshot. Keep a separate trusted backup. Never reformat an incompatible volume or restore old authority. Home and Agent imports retain the separate rules in ADR-062.

  缺少 `packages` 的既有 `domain.1` 卷按空注册表和空历史打开。包变更提交后，两者共同保存在 `packages` 下。旧版读取器可能拒绝扩展后的快照，须单独保留可信备份。禁止自动格式化不兼容卷或恢复旧权限。Home 和 Agent 导入仍遵循 ADR-062。

- Keep up to eight distinct app IDs over the life of the registry. Removal requires the active digest and blocks future starts. Retain the ID, capability, version floor and history. An upgrade or reinstall must increase the version and keep the capability unchanged. Old pins cannot authorize new runs. Removal cannot interrupt an operation already holding the domain lock or undo a past read.

  注册表在整个生命周期内最多容纳八个不同应用标识。移除须匹配当前摘要，移除后拒绝新启动，保留标识、能力、版本下限和历史。升级或重装必须提高版本且保持能力不变。旧摘要不能批准新运行。移除无法中断已持有域锁的操作，也无法撤销已完成的读取。

- Append `uncertain` before calling Core. Commit `done` with both `reading` and `result` only after successful verification and evaluation. Never retry automatically. Keep at most 128 records across all packages, including uncertain runs. Refuse further runs at capacity. `pkg history` returns only the most recent 16. Protect this volume because history includes file names, revisions, readings and outputs even after removal.

  调用 Core 前追加 `uncertain`。仅当核验与计算成功后，才将 `done`、`reading` 和 `result` 一并提交。禁止自动重试。所有包共享最多 128 条记录，含未决运行，满额时拒绝新运行。`pkg history` 只返回最近 16 条。移除后历史仍含文件名、版本、读数及输出，须保护整个卷。

## Evidence still required / 待验证事项

Verify two independently built applications on the same image. Test mismatched digests, privilege changes, removal, failure before publication and loss of acknowledgement. Compare generated expressions with an independent engine. These checks alone cannot establish publisher authentication, general Wasm compatibility, process isolation, rollback resistance, third-party ecosystem readiness or portability to Edge and Micro.

须在同一镜像验证两个独立构建的应用，覆盖摘要错配、权限变化、移除、发布前故障及确认丢失，并用独立引擎核对生成的表达式。仅凭这些检查无法证明发布者认证、通用 Wasm 兼容性、进程隔离、抗回滚、第三方生态成熟度或 Edge、Micro 可移植性。
