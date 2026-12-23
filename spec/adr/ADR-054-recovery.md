# ADR-054 · Recover one committed generation / 恢复同一提交代次

[Plan / 计划](../../management/PLAN-221-240.md) · [Previous decision / 前序决策](ADR-053-core-apps.md) · [Lab / 台架](../../distribution/unified/RECOVERY-240.md) · [Evidence / 实测](../../PROGRESS.md)

## Decision / 决策

Batches 201–220 ran a reviewed memory declaration through a temporary registry and a private Core session. The task name `app.1` belonged to that invocation. Recreating the registry on boot could neither establish the earlier task outcome nor show whether permission had been consumed. Batches 221–240 keep that execution path and add a separate recovery experiment for offline Full. A single checkpoint binds all five categories below. Updating independent files would risk combining a revoked task with an older permission after interruption.

第 201–220 批通过临时注册表和私有 Core 会话运行已审核的内存声明。任务名 `app.1` 仅在该次调用内有效。重启后重建注册表无法确认上次结果或权限是否已消耗。第 221–240 批保留原执行路径，在离线 Full 上增加独立恢复实验。以下五类状态绑定在同一份检查点中。若分文件更新，中断后可能将已撤销任务与旧权限拼在一起。

| State / 状态 | Invariant / 约束 |
|---|---|
| Identity / 身份 | One synthetic 64-digit lowercase hexadecimal identity per initialized disk. Preserve across transitions. It does not authenticate a user. / 每块初始化盘产生一个 64 位小写十六进制合成标识，跨代保留，不认证用户身份。 |
| Application / 应用 | Keep the exact ASCII manifest and its SHA-256. The guest independently checks the fixed meter declaration and approved pin. / 保留 ASCII 清单原文及 SHA-256。来宾另行核对固定的内存声明与获批摘要。 |
| Permission / 权限 | Only a pending task has `allowed=true`. This bit records state. A trusted operator selects the operation. / 仅待执行时为真。该位记录状态，操作由可信操作者选择。 |
| Task and result / 任务与结果 | Only completion carries an integer in MiB below 10¹⁰. Available memory may be zero. Total memory must be positive. / 仅已完成状态携带小于 10¹⁰ 的整数 MiB 结果。可用内存允许为零，总内存须为正。 |
| Files / 文件 | At most eight synthetic documents using the existing filename and text limits. The fixture changes demo from before to after on revocation. / 最多八份合成文档，沿用文件名及正文限制。撤权时样例 demo 从 before 改为 after。 |

The [codec](../../distribution/unified/checkpoint.py) requires canonical ASCII JSON within 4,096 bytes, with sorted keys, compact separators and one trailing LF. The [transaction](../../distribution/unified/transaction.py) checks the generation against the journal. Reject the entire checkpoint on any discrepancy. Read-only recovery never dispatches, repairs or renews a grant.

[编解码器](../../distribution/unified/checkpoint.py)要求规范 ASCII JSON，最多 4,096 字节，键排序、紧凑分隔，末尾一个 LF。[事务层](../../distribution/unified/transaction.py)核对检查点与日志代次。任一项不符即拒绝整份检查点。只读恢复不派发、不修复、不续权。

## Commit and interruption / 提交与中断

The trusted host dedicates a separate 1 MiB synthetic disk to each scenario and excludes concurrent access for the entire operation. The [guest](../../distribution/unified/recovery_guest.py) checks the QEMU role, single designated virtual device, serial, permissions, size and header. It opens the device exclusively as UID 1101. The [journal](../../distribution/unified/journal.py) also locks each operation and checks the expected generation. These checks depend on the trusted host controlling the disk and image. Never supply a physical or personal volume.

可信宿主为每个场景分配一块独立的 1 MiB 合成盘，全程独占。[来宾](../../distribution/unified/recovery_guest.py)核对 QEMU 环境、角色、唯一指定虚拟设备、序列号、权限、尺寸和卷头，以 UID 1101 独占打开。[日志](../../distribution/unified/journal.py)另对单次操作加锁并核对预期代次。前提是可信宿主控制磁盘和镜像。禁止传入实机盘或个人卷。

| Generation / 代次 | Transition and recovery / 转换及恢复 |
|---|---|
| 0 | Committed blank disk. Only explicit initialization can create generation 1. / 已提交的空盘，只有显式初始化可创建第 1 代。 |
| 1 · pending | Choose revocation or execution once. / 撤权与执行二选一。 |
| 2 · cancelled | Publish withdrawal, cancellation and replacement files together. Stop. / 撤权、取消任务与文件替换一同发布，到此停止。 |
| 2 · uncertain | Consume permission and verify the committed intent before calling Core. A lost receipt leaves execution unresolved. Stop and reconcile without replay. / 在调用 Core 前消耗权限并复读已提交意图。回执丢失则执行结果未决，停止并核对，禁止重放。 |
| 3 · done | Require the matching app, view, task and result plus unchanged intent. Reopen the recorded result without resampling. / 核对应用、视图、任务、结果及意图未变。重开仅取已存结果，不重新采样。 |

Alternate slots by generation. Clear the target marker, write the padded payload, publish its marker, then advance the high-water record. Each write includes sync and readback. At `prepared` the cleared marker leaves the previous generation current. At `committed` the new generation is current. If the high-water record trails by one, both adjacent slots must validate. Reject torn nonzero markers, inconsistent generations and invalid committed payloads. On failure preserve the disk and reopen for inspection before drawing conclusions. The journal and Core do not share a transaction.

按代次交替选槽。清除目标标记，写入填充后的数据，发布提交标记，再更新最高代次记录。每次写入均同步并回读。在 `prepared` 中断时标记已清零，上一代仍有效。在 `committed` 中断时新代已生效。最高代次记录落后一代时，两个相邻槽必须都通过校验。拒绝非零撕裂标记、代次矛盾或已提交数据损坏。失败时保留原盘，重开核查后再判断结果。日志与 Core 不共享事务。

## Upgrade, rollback and evidence / 升级、回退与证据

Preserve the stopped original, approved pins and last observed generation separately. Test a new reader on a private copy before any format change. A future incompatible format needs a distinct header and a reviewed migration. Never initialize over unknown media or convert an F8 disk in place. To revert the runtime, use its matching image and a fresh isolated fixture. Keep prior media read-only for diagnosis. No automatic transfer of grants or replay of a pending operation is allowed.

分开留存停机原盘、获批摘要及最后观测代次。变更格式前先用私有副本验证新读取器。未来不兼容格式须使用独立卷头并审核迁移方案。禁止覆盖初始化未知介质或原地转换 F8 盘。回退运行时须选用配套镜像和全新隔离样本，旧盘仅供只读诊断。禁止自动继承授权或重放待执行操作。

Replaying an older whole disk can restore its matching high-water record and a previously consumed permission. Local checksums cannot detect that rollback. A trusted external freshness record would be needed before relying on replay resistance. Keep fault injection, real Core tests and the eight planned virtual boots separate. This covers neither distributed exactly-once effects, whole-system or F8 recovery, nor physical power loss.

整盘回放旧副本可同时恢复当时的最高代次记录和已消耗的权限。本地校验和无法识别这种回退。若要依赖防回放能力，还须可信的外部新鲜度记录。故障注入、真实 Core 测试和计划中的八次虚拟启动分别记录。本实验未覆盖分布式恰好一次执行、整机或 F8 恢复、实机断电。

Partial links to the [acceptance cases](../tests/acceptance.json) cover corrupt or unresolved checkpoints (REQ-019, CTS-019) and interruption around storage commit (REQ-045, CTS-049). External effect reconciliation and storage exhaustion with reclamation remain open. Both formal cases remain `not_run`.

与[验收用例](../tests/acceptance.json)部分关联的是损坏或未决检查点（REQ-019、CTS-019）及存储提交前后中断（REQ-045、CTS-049）。外部效果对账、存储耗尽与回收仍待验证。两项正式用例均保持 `not_run`。
