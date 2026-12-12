# WP-012 storage reserve proposal | 本地存储预留提案

**Status: proposed design for maintainer review; no implementation or canonical CTS status change.** This proposal addresses REQ-045 and partial evidence for CTS-049 within the local SQLite pilot. It is not a production storage guarantee.

## Current evidence and gap

`crates/paos-core/src/capacity_tests.rs` sets SQLite's connection-local `max_page_count` to force `SQLITE_FULL`. The failed invocation rolls back, its run remains queued, its idempotency key stays unbound, and prior receipts and audit rows remain intact. A separate child-process test interrupts an uncommitted WAL write. These tests do not fill the host filesystem or demonstrate recovery from near-full storage. The pilot currently has no reserved recovery capacity or durable degraded-storage mode.

REQ-045 requires critical control state to survive storage pressure. Section 25.3 says to reserve journal capacity, preserve D0 state, and pause new transactions when storage is full. CTS-049 requires full-storage and power-loss cases before and after commit. The 89 canonical CTS remain `not_run`.

## Recommended first implementation

Use an explicitly provisioned reserve file beside the pilot database, on the same local filesystem. Its size and physical-allocation method must be measured against the bounded worst-case SQLite/WAL writes before they are fixed. Do not assume that a sparse file, removable drive, network mount or arbitrary filesystem provides reserve capacity.

When a write fails with `SQLITE_FULL` or `ENOSPC`:

1. Roll back the current SQLite operation. Do not return a receipt, bind its idempotency key, charge quota, or advance the run to success. Preserve previously committed D0 state.
2. Release the reserve and durably record a small degraded marker. If interruption occurs between those steps, a missing or invalid reserve must also make startup enter degraded mode.
3. Return `RESOURCE_EXHAUSTED`. While degraded, allow read/export operations and reject ordinary writes before they begin.
4. Resume writes only after an explicit local-operator recovery operation has recreated and synced the reserve, committed an idempotent recovery audit record, and removed the degraded marker in a crash-safe order.

All writer processes must serialize reserve release and recovery with normal write transactions. The implementation must not assume SQLite still holds its writer lock after `SQLITE_FULL`; SQLite can roll back a transaction on some error paths. The exact cross-process lock and marker protocol therefore needs review before code is written. Any pilot schema change also needs a versioned migration.

## Required evidence before calling this slice complete

- Verify the reserve really occupies recoverable blocks on each claimed filesystem; `set_len` alone is insufficient evidence.
- Exercise actual `ENOSPC` on a disposable, size-limited Linux filesystem, then verify prior receipts, quota, audit prefix and queued invocation state.
- Interrupt the process after reserve release, marker creation, reserve recreation, recovery audit commit and marker removal. Restart must either remain degraded or recover exactly once; it must never silently resume writes with missing reserve.
- Race a second writer with the failing transaction and with recovery; verify it cannot pass the degraded check.
- Keep physical-device power-loss, removable/network storage, encrypted production stores and all canonical CTS separate and `not_run` until independently executed and reviewed.

## Maintainer decisions requested

1. Approve the same-filesystem reserve-file approach for the first local pilot, with measured capacity rather than a guessed fixed size.
2. Confirm whether first behavioral evidence may target the Linux local daemon on a disposable ext4 filesystem while cross-platform Core tests exercise injected failures.
3. Review the reserve/degraded marker protocol, recovery audit ordering and inter-process serialization before implementation.

Until these choices are reviewed, the current `SQLITE_FULL` rollback test remains failure-path evidence only. It does not satisfy the REQ-045 recovery reserve or CTS-049.

---

# WP-012 本地存储预留提案

**状态：待维护者评审的设计提案；尚无代码实现，也不改变规范 CTS 状态。** 本提案针对 REQ-045，并为本地 SQLite 原型的 CTS-049 提供部分证据，不构成生产存储保障。

## 现有证据与缺口

`crates/paos-core/src/capacity_tests.rs` 通过 SQLite 连接级 `max_page_count` 注入 `SQLITE_FULL`。调用事务回滚，运行仍处于排队状态，幂等键没有绑定，先前回执和审计行保持完整。另一个子进程测试会在 WAL 写入未提交时中断进程。这些测试没有填满宿主文件系统，也未证明接近满盘时如何恢复。当前原型没有恢复预留空间或持久化的存储降级状态。

REQ-045 要求存储受压时保留关键控制状态。第 25.3 节要求预留 journal 容量、保全 D0 状态，并在存储满时暂停新事务。CTS-049 要求覆盖提交前后的满盘和断电场景。89 项规范 CTS 仍全部为 `not_run`。

## 推荐的首个实现

在 pilot 数据库旁、同一块本地文件系统上显式配置一个预留文件。其大小和实际分配方式须根据 SQLite/WAL 有界最坏写入量实测后再定，不先猜固定值。不得假定稀疏文件、可移动磁盘、网络挂载或任意文件系统一定能提供预留空间。

写入遇到 `SQLITE_FULL` 或 `ENOSPC` 时：

1. 回滚当前 SQLite 操作。不返回回执、不绑定幂等键、不扣配额，也不把运行推进为成功。保留此前已提交的 D0 状态。
2. 释放预留文件并持久写入一个小型降级标记。如果这两个步骤之间进程中断，启动时发现预留缺失或无效也必须进入降级状态。
3. 返回 `RESOURCE_EXHAUSTED`。降级期间允许只读/导出，普通写入必须在开始前被拒绝。
4. 仅当本机操作者执行显式恢复、重新创建并同步预留空间、提交幂等的恢复审计记录，并以可抗崩溃的顺序移除降级标记后，才恢复写入。

所有写入进程都必须将预留释放/恢复与普通写事务串行化。实现不能假定 SQLite 遇到 `SQLITE_FULL` 后仍持有写锁；部分错误路径可能自动回滚事务。因此，跨进程锁与标记协议需先评审再编码。pilot schema 若有变更，还须加入版本化迁移。

## 声称此切片完成前所需证据

- 核实各声明支持的文件系统上，预留文件确实占用了可回收的数据块；仅 `set_len` 不足以证明这一点。
- 在一次性、容量受限的 Linux 文件系统中实际触发 `ENOSPC`，再核对先前回执、配额、审计前缀及排队中的调用状态。
- 在预留释放、标记创建、预留恢复、恢复审计提交、标记删除之后分别中断进程并重启。系统必须保持降级或恰好恢复一次；预留缺失时绝不能悄然恢复写入。
- 让第二个写进程与失败事务及恢复操作竞争，确认它无法绕过降级检查。
- 实体设备断电、可移动/网络存储、生产加密存储及全部规范 CTS 仍需独立执行和评审；未完成前继续标记 `not_run`。

## 请求维护者确认

1. 是否批准首版本地 pilot 使用同文件系统的预留文件，并以实测容量定值？
2. 是否同意首轮行为证据针对 Linux 本地后台和一次性 ext4 文件系统，同时由跨平台 Core 测试注入故障？
3. 请先评审预留/降级标记协议、恢复审计顺序和进程间串行化方案，再实现代码。

以上选择获评审前，现有 `SQLITE_FULL` 回滚用例仍只证明一条失败路径，不满足 REQ-045 的恢复预留或 CTS-049。
