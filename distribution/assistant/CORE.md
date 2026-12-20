# One guest task through Rust Core / 通过 Rust Core 执行一次来宾任务

[Boot experiment / 启动实验](README.md) · [Guest / 来宾](guest.py) · [Adapter / 适配器](core.py) · [Peer admission / 对端准入](peer_core.py) · [Rust runtime / Rust 运行时](../../crates/paos-core/src/system/mod.rs)

## Scope / 适用范围

The optional assistant image uses `/bin/paos` through private pipes. The desktop starts a fresh Rust Core database after a separate confirmation on its virtual keyboard. Each guest trusts the packaged programs and its local OS account. The enrollment CA digest binds this exercise to one lab group. It cannot prove the operator’s personal identity. Device names are local service labels. Fabric checks the actual peer certificates on every connection.

选配助理镜像通过私有管道调用 `/bin/paos`。桌面在仿真键盘单独确认后才新建 Rust Core 数据库。各来宾信任镜像内的程序和本地系统账户。登记 CA 摘要只绑定本次实验组，无法证明操作者的个人身份。设备名称只作为本地服务标签，Fabric 在每次连接时核验对端证书。

The desktop holds one `core.db` in its existing private state directory. The [earlier Python store](STATE.md) remains a separate regression fixture and is excluded from the boot image. No previous state disk is upgraded or imported. The lab still starts with an empty temporary disk and loses it when the runner exits. Retain the earlier source and disk format together for historical replay.

桌面在原私有状态目录中保存一份 `core.db`。[旧 Python 存储](STATE.md)单独用于回归，不进入启动镜像。没有自动迁移或导入旧状态盘的路径。实验仍从空白临时盘开始，驱动退出即释放。历史回放应配套保留当时的源码和状态格式。

## Commit boundary / 提交边界

The writable Core uses SQLite rollback journals in DELETE mode. It sets and verifies `synchronous=EXTRA` so the journal unlink also gets a directory sync. The guest closes the control pipe and verifies the client exit before announcing COMMIT. The lab may then kill Desktop without a clean shutdown. The recovery boot performs filesystem recovery before remounting read-only. The Core reader cannot repair an unresolved SQLite transaction. Fail closed if the committed receipt cannot be read. The test covers the emulated storage stack only.

可写 Core 使用 SQLite 的 DELETE 回滚日志模式，设置并核对 `synchronous=EXTRA`，使日志删除后也同步所在目录。来宾关闭控制管道并核对客户端退出状态后才报告 COMMIT。实验可在此时强停桌面。恢复启动先处理文件系统日志，再切换到只读挂载。Core 只读端不能修复未决 SQLite 事务，无法读取已提交回执时停止。仅验证仿真存储链路。

## One comparison / 一次比较

After confirmation the adapter registers the operator and three service hosts, starts six services, issues distinct task-bound grants and submits a single ordered task. The admitted classifier supplies only a label. Rust checks the active grant and step at dispatch and settlement. The caller refreshes discovery before each peer claim within the existing session deadline and rechecks authority after the TLS handshake. Edge and Server also consult separate local Core instances before handling authenticated requests.

操作者确认后，适配器登记操作者与三台服务主机，启动六项服务，分别授予本任务的单次权限，然后提交一项有序任务。获准的分类器仅提供意图标签。Rust 在步骤派发和结束时核验当前授权与步骤。调用方在既有会话期限内逐次刷新发现记录，再领取对应的远程步骤，TLS 握手后复核授权。Edge 和 Server 也先经各自的本地 Core 审批，再处理通过身份核验的请求。

| Step / 步骤 | Accepted evidence / 受理依据 |
|---|---|
| `infer` | Six evaluations and one approved query. The guest uses a loopback HTTPS fixture. Each Core reservation holds 320 and settles 50 simulated micro-USD. / 六次评测和一个获批问题，来宾通过回环 HTTPS 固定应答验证。每笔 Core 预留 320、结算 50 模拟微美元。 |
| `local`, `server`, `edge` | The corresponding raw total and available KiB readings stay in the enrolled lab. / 总量与可用量读数以 KiB 记录，保留在本实验组内。 |
| `classify` | Server checks Edge memory pressure. Only the expected threshold result proceeds. / Server 判断 Edge 内存压力，分级须符合阈值。 |
| `display` | Edge obtains the correct Micro acknowledgment. The final Core transaction records the recommendation and revokes task grants. / Edge 取得正确的 Micro 回执，Core 在最终事务中保存推荐并撤销任务授权。 |

The previous inference harness remains available for standalone tests. This boot always supplies the Core ledger. No live model, real payment, local inference fallback or transfer of memory samples to a model is involved. Under the product policy online inference normally requires prior approval of a destination and budget. Local inference requires opt-in and measured hardware capacity.

原推理工具仍可独立回归，当前启动路径强制传入 Core 账本。实验未连真实模型、未真实扣费、未启用本地推理回退，也未将内存样本发给模型。按产品策略，线上智能是常规路径，需先核准目的地与预算。本机推理须主动选用且硬件实测达标。

## Certificate evidence / 证书证据

Desktop requires a version 2 store with `archived=false`. It keeps three additional device records solely for evidence. The domain still uses SHA-256 of the original `ca.crt` bytes. The `anchor` binding uses SHA-256 of the single CA certificate in DER form. After [Fabric](../fabric/TRUST.md) authenticates each TLS 1.3 connection, Desktop reads the peer leaf from that channel before sending an application request. It binds the first Server and Edge leaf digests to `seen.server` and `seen.edge`. Each of the four calls must verify the corresponding binding at epoch 1. A mismatch stops dispatch.

桌面要求状态库为第 2 版且 `archived=false`。另设三条设备记录，仅作证据。实验域继续使用 `ca.crt` 原始文件的 SHA-256，`anchor` 绑定单张 CA 证书 DER 编码的 SHA-256。每次 [Fabric](../fabric/TRUST.md) 完成 TLS 1.3 双向认证后，桌面在发送业务请求前从该连接读取对端叶证书。首次分别将 Server 和 Edge 的证书摘要绑定到 `seen.server` 与 `seen.edge`。四次调用均须核对相应绑定及第 1 代版本，若不符则停止派发。

These evidence records host no services. The trusted local operator issues ordinary `grant` permissions for unbound execution labels. The guest has no user certificate and does not issue `trusted_grant`. Recording a channel observation and finishing a step are separate transactions. Only a completed task can yield a recovery receipt.

这三条证据记录不承载服务。受信本地操作者对未绑定证书的执行标签使用普通 `grant` 授权。来宾没有用户证书，不签发 `trusted_grant`。记录连接观测与完成任务步骤分属不同事务，只有完成任务才能恢复回执。

## Recovery and failures / 恢复与故障

The offline reader rejects archives, even when their receipts remain readable. It verifies the supplied CA against `anchor` and requires all three records to be active at epoch 1. Rotation, suspension or a later reactivation blocks display. Recovery receives no leaf pins or private keys. It checks the recorded lifecycle of each peer without independently reauthenticating it. The lab trusts the original disk and operator. A substituted or rolled-back disk with consistent records is outside this check.

离线恢复拒绝归档库，即使其中的回执仍可读取。恢复程序用外部提供的 CA 核对 `anchor`，并要求三条记录均处于第 1 代有效状态。轮换、暂停或其后重新启用均会阻止展示。恢复时不提供叶证书指纹或私钥，只核对已记录的设备身份状态与代次，无法独立重新认证对端。实验信任原盘及操作者，无法识别保持记录一致的换盘或回滚。

Recovery uses `system-read` on the read-only volume. The adapter compares the completed task to all six receipts, the readings, the classification, the Micro acknowledgment, the seven reservation bindings and their settlements. It also requires an explicit denial of the completed step. A failed connection cannot stand in for that denial. A lost peer response can leave an interrupted task. A lost Core connection can leave an in-flight step. Neither is replayed by this guest. A lost reservation response leaves the outcome uncertain even before a send. Unresolved holds require reconciliation. This is a trusted local consistency check without cross-device atomic commit or protection against a privileged database replacement.

恢复时用 `system-read` 访问只读状态卷。适配器以六条步骤回执、读数、分级、Micro 应答、七笔预算绑定及结算记录复核已完成任务，并且要求 Core 明确拒绝已完成步骤。连接失败不能证明拒绝。对端丢失应答可能造成任务中断，Core 连接丢失可能留下运行中的步骤。来宾均不会重发。即便尚未发送请求，预留操作丢失应答也须按未决处理，保留额度等待对账。这项本地一致性检查依赖受信环境，无法保证跨设备原子提交，也无法防范高权限替换整个数据库。

## Verify / 复核

Use an ordinary Linux account in an isolated environment with loopback available. From the source root set `PAOS_CORE_CLI` to the absolute path of the reviewed Rust executable. The variable applies to tests only. Run [both independent boots](RUN.md) separately.

在允许本机回环的隔离 Linux 环境中，使用普通账户从源码根目录执行。将 `PAOS_CORE_CLI` 设为已审核 Rust 可执行文件的绝对路径。变量仅用于测试。[两种启动场景](RUN.md)单独验收。

```sh
export PAOS_CORE_CLI=/inputs/paos
python3 -B -W error -m unittest distribution.assistant.test_core distribution.assistant.test_guest distribution.assistant.test_peer_core
```
