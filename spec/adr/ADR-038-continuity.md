# ADR-038 · Recover history without reviving grants / 恢复历史，防止旧授权复活

[§22.2](../en/PAOS-Architecture-v0.5-en.md#s22-continuity) · [第 22.2 节](../zh/PAOS-Architecture-v0.5-zh.md#s22-continuity) · [66–70](../../management/INTEGRATION-66-70.md) · [Traceability / 验收映射](../../docs/TRACEABILITY.md)

## Scope / 范围

[ADR-037](ADR-037-general-core.md) lets a trusted local operator reopen a domain, inspect receipts and manage services by name. Names can survive replacement of a credential or a process. A saved database can also predate a revocation. Retain one Rust Core authority and add explicit transitions for these changes. This decision covers its private Linux reference path. It changes no public method, wire format or formal gate.

[ADR-037](ADR-037-general-core.md)允许受信本地操作者重开域、检查回执并按名称管理服务。凭据或进程更换后，名称可能不变。保存的数据库也可能早于某次撤权。沿用唯一的 Rust Core 授权裁决方，以显式操作处理这些变化。本决策限于私有 Linux 参考路径，公开方法、线格式和正式门槛均不变。

## Authority / 权限

- **Observe before binding.** In the [Linux lab](../../distribution/continuity/trust.py), a trusted bridge performs separate mutual TLS 1.3 handshakes over private socket pairs for the user and device fixtures. Bind the SHA-256 digest of each verified DER leaf certificate to an enrolled principal. Keep private keys outside Core. A CLI caller can type any digest. Only the bridge can attest to its observation, and the local account remains trusted.
- **Invalidate on change.** [Bindings](../../crates/paos-core/src/system/identity.rs) start at epoch 1. Rotation, suspension and resumption each require the current epoch and advance it. Core invalidates affected grants in the same transaction, including on first binding. Retain used fingerprints across roles and retirement within the store. A binding epoch is local to one principal, distinct from the domain policy epoch and authority term.
- **Check both ends.** Once either end is bound, deny legacy `grant`. For `trusted_grant`, match the active user and the registered service's actual device to their current epochs and fingerprints. Keep task and deployment checks. Preserve the legacy path for two unbound principals under operator control. Neither path supplies a remotely authenticated API.

- **先核验再绑定。** [Linux 实验](../../distribution/continuity/trust.py)中，受信桥接程序分别用用户和设备测试凭据，在私有套接字对上执行 TLS 1.3 双向认证。将各自已验证的 DER 叶证书的 SHA-256 摘要绑定到已登记主体，私钥留在 Core 之外。命令行调用方可以填写任意摘要，观测来源须由桥接程序保障，本地账户仍须可信。
- **变更即撤权。** [绑定](../../crates/paos-core/src/system/identity.rs)从第 1 代开始。轮换、暂停、恢复均须匹配当前代际，成功后递增。Core 在同一事务中撤销相关授权，首次绑定也撤权。库内已用指纹跨角色保留，退役后也不得复用。绑定代际属于单个主体，与域策略代际及权威任期相互独立。
- **核验两端。** 任一端已绑定即拒绝旧式 `grant`。`trusted_grant` 要核对有效用户和实际承载服务的登记设备各自的当前代际与指纹，保留任务与部署检查。仅双方均未绑定时保留操作者控制的旧路径。两条路径均未提供远程认证接口。

## Execution and interruption / 执行与中断

The trusted [supervisor](../../distribution/continuity/supervisor.py) checks the single `stats.median` step, claims it and checks authority before starting the [fixed worker](../../distribution/continuity/worker.c) and again before submitting a result. A fresh Linux x86_64 process uses resource limits, pipes, no new privileges and a seccomp allowlist before handling input. This constrains one reviewed binary. The executable and loader are trusted. Requests cannot select code. On failure, interrupt only the claimed step. A lost acknowledgment requires inspection before any further action.

受信[监管程序](../../distribution/continuity/supervisor.py)核验并领取唯一的 `stats.median` 步骤，在启动[固定工作程序](../../distribution/continuity/worker.c)前和提交结果前各复查一次权限。每次新建 Linux x86_64 进程，在处理输入前设置资源限制、管道、禁止提权和 seccomp 白名单。约束范围仅为一个经审查的程序，仍信任可执行文件与加载器。请求不能选择代码。失败时只中断自己领取的步骤，应答丢失后须先核查状态。

Stop dispatch and all workers before [`recover_interrupted`](../../crates/paos-core/src/system/restart.rs). An ordinary open cannot tell whether another executor is still working. In one transaction revoke **all** active grants, stop running services and move running tasks to `UNKNOWN`. Retain holds, identities, audit history and terminal receipts. A second pass with no intervening work changes nothing. Cancel or replan ready work under fresh authority. Reconcile ambiguous effects before considering a new attempt.

执行 [`recover_interrupted`](../../crates/paos-core/src/system/restart.rs) 前先停止派发和全部工作进程。普通开库无法判定其他执行器是否仍在工作。在一个事务中撤销**全部**有效授权、停止运行中的服务，并将运行中的任务转为 `UNKNOWN`。保留预留额、身份、审计历史和终态回执。期间没有新工作时，重复恢复不再改变状态。待执行任务须取消或重新规划并取得新授权。结果未明时先对账，再判断是否可以重新尝试。

## Store migration and rollback / 存储迁移与回退

| [Private CLI / 私有命令行](../../crates/paos-core/src/system/store.rs) | Accepted store and effect / 接受的存储与效果 |
|---|---|
| `paos system-init PATH OWNER` | New active v2 only. Refuse overwrite. / 仅新建活动 v2 库，禁止覆盖。 |
| `paos system-read PATH OWNER` | Inspect v1, active v2 or archived v2. Query `store_info` for version and archive flag. Only active v2 permits `check` and `verify_identity`. The `identity` query also works on v2 archives. / 只读核查 v1、活动 v2 或归档 v2。用 `store_info` 查询版本和归档标志。仅活动 v2 可执行 `check` 和 `verify_identity`。`identity` 查询也可用于 v2 归档。 |
| `paos system-upgrade PATH OWNER` | Exact v1 only. Run interruption recovery and install v2 metadata and identity tables in one transaction. Validate before commit. / 只接受结构精确匹配的 v1。在同一事务内执行中断恢复、更新 v2 元数据并增加身份表，提交前复验。 |
| `paos system-open PATH OWNER` | Active v2 only. No automatic migration or recovery. / 仅活动 v2，不自动迁移或执行中断恢复。 |

Use absolute paths in a private directory. Stop every old client and preserve a protected offline copy before upgrade. Check the domain, schema and SQLite integrity. After upgrade, inspect receipts and holds before restarting services and issuing new grants. Keep the earlier pilot databases separate. If migration fails, inspect the original with the matching reader. To roll back software, stop dispatch, preserve both histories and isolate the previous build with its own storage. No in-place downgrade or resumption from a stale copy.

使用私有目录中的绝对路径。升级前停止全部旧客户端并单独保护离线副本。检查域、表结构及 SQLite 完整性。升级后先核查回执与预留额，再重启服务并签发新授权。旧试点库单独保留。迁移失败时用匹配版本只读检查原库。软件回退时停止派发，保留两份历史，让旧构建与其独立存储隔离运行。禁止原地降级或从过期副本恢复执行。

[Cold export](../../distribution/continuity/snapshot.py) accepts a quiescent active v2 store. Save and restore both create new archives with `archived=true`. Verify the expected digest from a separate trusted channel. Use `system-read` only. The digest identifies bytes and cannot establish freshness. A local writer could change the file. Encrypted backup, an independent recovery root, current revocation history and fencing a former authority remain open under §14.

[冷导出](../../distribution/continuity/snapshot.py)仅接受停止写入的活动 v2 库。保存与恢复均新建 `archived=true` 的归档。通过独立可信渠道取得预期摘要并核验。只用 `system-read` 检查。摘要只能标识内容，无法证明时效。本地写入者仍可改动文件。第 14 章要求的加密备份、独立恢复根、最新撤权记录及阻止旧权威继续操作仍待实现。

## Boot evidence / 启动证据

The [assistant](../../distribution/assistant/CORE.md) records the lab CA and observed Server and Edge TLS certificates as separate evidence identities. The operator still authorizes unbound service labels. On offline restart require an active v2 store, the retained CA binding, initial active evidence epochs and complete receipts. Reject an archive. Offline inspection neither reauthenticates live peers nor proves the user's identity. Record the host demonstration and QEMU results separately.

[助理](../../distribution/assistant/CORE.md)将实验 CA 和实际观测到的 Server、Edge TLS 证书分别登记为证据身份。仍由操作者为未绑定的服务主体授权。离线重启须核查活动 v2 库、留存的 CA 绑定、各证据身份仍处于初始代且有效，以及回执完整性。拒绝使用归档。离线核查无法重新认证在线对端，也无法证明用户身份。宿主演示和 QEMU 结果分别记录。
