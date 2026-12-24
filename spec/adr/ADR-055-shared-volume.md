# ADR-055 · One journal for F8 and F9 / F8 与 F9 共用日志

[Plan / 计划](../../management/PLAN-246-250.md) · [Journal decision / 日志决策](ADR-054-recovery.md) · [Meter / 内存应用](../../distribution/unified/METER-245.md) · [Results / 实测](../../PROGRESS.md)

## Decision / 决策

For the offline Full QEMU experiment, serialize both desktop views on one dedicated 1 MiB synthetic journal. Separate stores could recover different points in time. One complete snapshot makes the recovery unit explicit. Each change rewrites both bounded folders and the small application record. This trades write volume for a single publication point.

离线 Full QEMU 实验让两个桌面视图串行操作同一块专用 1 MiB 合成日志盘。分开存储可能恢复到不同时间点。每次变更重写两个容量受限的目录和一份小型应用记录，以增加写入量为代价，换取整份快照统一发布与恢复。

The trusted host selects `PAOS-SHARED-250` and supplies the same reviewed available-memory declaration and separately approved digest through `fw_cfg`. Reserve `PAOS-SHARED-250-cut` for fault injection. Require exclusive control of the disk. Reject invalid inputs without resetting the disk. Keep default F8/F9, the standalone Meter journal and earlier recovery experiments separate. No migration or physical disk access is implied.

可信宿主选择 `PAOS-SHARED-250`，通过 `fw_cfg` 提供沿用的已审核可用内存声明及单独核准的摘要。`PAOS-SHARED-250-cut` 仅供故障注入。磁盘须独占。输入无效时拒绝，不重置磁盘。默认 F8/F9、独立 Meter 日志和此前恢复实验保持隔离，无迁移或实机盘访问。

## Snapshot / 快照

The [codec](../../distribution/unified/shared_codec.py) accepts exactly five fields in canonical ASCII JSON with sorted keys, compact separators and one trailing LF. The [journal](../../distribution/unified/journal.py) limits a record to 65,536 bytes. Its blank generation zero has an empty payload. The first change persists the generated identity.

[编解码器](../../distribution/unified/shared_codec.py)仅接受五个字段的规范 ASCII JSON，键排序、紧凑分隔、末尾一个 LF。[日志](../../distribution/unified/journal.py)单条上限为 65,536 字节。初始零代载荷为空，首次变更时持久保存生成的标识。

| Field / 字段 | Invariant / 约束 |
|---|---|
| `generation` | Match the journal generation. Advance once per published change. / 与日志代次一致，每次发布变更递增一次。 |
| `identity` | One 64-digit lowercase hexadecimal continuity identifier. It authenticates no person. / 64 位小写十六进制连续性标识，不认证个人。 |
| `root`, `work` | Two independent filename-to-text maps under the existing document limits. Preserve the other folder and Meter on each save. / 两份独立的文件名到文本映射，沿用文档限制。保存时保留另一目录与 Meter。 |
| `meter` | Local transition count, lifecycle status and result. From installation onward bind the same identity, declaration and pin. File changes leave this count unchanged. / 本地状态转换次数、生命周期状态与结果。安装起绑定同一标识、声明和摘要。文件变更不改变该计数。 |

## Failure and authority / 故障与权限

The [store](../../distribution/unified/shared_store.py) checks the previous bytes and generation, commits the whole candidate and verifies it by reading back. On publication error, reopen both views before further changes. At `prepared`, the alternate slot contains new data without a commit marker. Recovery must still select the previous complete snapshot. After publication, inspect the journal before deciding what happened. Never replay from a stale view.

[存储层](../../distribution/unified/shared_store.py)核对上一版字节及代次，整份提交并回读验证。发布出错时须重开两个视图后再变更。`prepared` 阶段备用槽已有新数据，尚无提交标记，恢复仍须选中上一份完整快照。发布后以重新读取的日志判断结果，禁止从旧视图重放。

F9 installation grants nothing. Explicit permission covers one reading. A run publishes `uncertain` before dispatch, then publishes `done` only after the runner validates the Core receipt and result. These are two changes. The journal keeps the local status and reading. The Core grant, task and full receipt belong to the invocation. An unresolved run cannot be retried automatically. Revocation after completion preserves history. Removal grants no file access and leaves both folders intact.

F9 安装不授权。显式授权限一次读数。运行先发布 `uncertain` 再派发，执行器核验 Core 回执和结果后才发布 `done`，共两次变更。日志保留本地状态与读数，Core 授权、任务及完整回执属于单次调用。未决时禁止自动重试。完成后撤权保留历史，移除不授予文件访问权，两个目录保持原样。

The [four boots](../../distribution/standalone/shared_vm.py) target a specific interrupted save. They leave physical power loss, hostile disk replacement, user authentication, general file permissions, distributed revocation and whole-system recovery open.

[四次启动](../../distribution/standalone/shared_vm.py)针对一次特定保存中断。实机断电、恶意整盘替换、用户认证、通用文件权限、分布式撤权及整机恢复均待另验。
