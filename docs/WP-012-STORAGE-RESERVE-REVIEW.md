# WP-012 storage reserve proposal | 本地存储预留提案

**Status: proposed design for maintainer review; no implementation or canonical CTS status change.** This proposal addresses REQ-045 and partial evidence for CTS-049 within the local SQLite pilot. It is not a production storage guarantee.

## Current evidence and gap

The connection-local `max_page_count` test in `crates/paos-core/src/capacity_tests.rs` injects `SQLITE_FULL` and verifies rollback; a separate child-process test interrupts an uncommitted WAL write. Those two tests do not fill a filesystem. Separately, test-only [PR #118](https://github.com/JayM0826/PAOS/pull/118) adds a physical ext4 baseline: [Ubuntu CI run 49096615129](https://github.com/JayM0826/PAOS/actions/runs/49096615129) filled a disposable 128 MiB ext4 loop image to 4 MiB free, attempted a 32 MiB audit-trigger write during invocation, and observed `SQLITE_FULL` mapped to `RESOURCE_EXHAUSTED` with 0 bytes available. After the filler was removed, the test verified unchanged status/audit, a queued and unbound run, replay of the prior receipt, and one successful retry. This is partial evidence for one database-path failure only. It does not exercise the SQLite temporary-file path, distinguish a still-active transaction from automatic full-transaction rollback, or implement a reserve, degraded mode, recovery headroom or crash-safe storage transition. The pilot still has no reserved recovery capacity or durable degraded-storage mode.

REQ-045 requires critical control state to survive storage pressure. Section 25.3 says to reserve journal capacity, preserve D0 state, and pause new transactions when storage is full. CTS-049 requires full-storage and power-loss cases before and after commit. The 89 canonical CTS remain `not_run`.

## Recommended first implementation

Use an explicitly provisioned reserve file beside the pilot database, on the same local filesystem. Its size and physical-allocation method must be measured against the bounded worst-case SQLite/WAL writes before they are fixed. Do not assume that a sparse file, removable drive, network mount or arbitrary filesystem provides reserve capacity.

**Proposed path contract for review.** The reserve covers the pilot database and its same-directory WAL, shared-memory, rollback, and super-journal files. Audit and recovery records stay in that database; separate audit/outbox files are outside this slice. SQLite can also place statement journals, transient indexes, and other temporary files in its selected temporary directory. The Linux pilot must set `SQLITE_TMPDIR` to the database's private parent before opening the first SQLite connection and verify that it resolves to the same filesystem device. The implementation must not set the higher-precedence `temp_store_directory` pragma or `sqlite3_temp_directory` global. If the setting cannot be applied before SQLite opens, or the directory is not on the protected local filesystem, startup fails closed. Do not rely on `temp_store=MEMORY` as the guarantee: SQLite documents that statement journals remain disk-backed and other temporary structures can spill to disk. No removable or network-backed path is supported. See [SQLite's `SQLITE_FULL` notes](https://www.sqlite.org/rescode.html#full) and [temporary-file documentation](https://www.sqlite.org/tempfiles.html).

When a write fails with `SQLITE_FULL` or `ENOSPC`:

1. Inspect SQLite's transaction state and roll back only if a transaction remains active. `SQLITE_FULL` can undo the failing statement or the entire transaction, depending on the failure point. Do not return a receipt, bind its idempotency key, charge quota, or advance the run to success. Preserve previously committed D0 state. See [SQLite's transaction error handling](https://www.sqlite.org/lang_transaction.html#response_to_errors_within_a_transaction).
2. Release the reserve and durably record a small degraded marker. If interruption occurs between those steps, a missing or invalid reserve must also make startup enter degraded mode.
3. Return `RESOURCE_EXHAUSTED`. While degraded, allow read/export operations and reject ordinary writes before they begin.
4. Resume writes only after an explicit local-operator recovery operation has recreated and synced the reserve, committed an idempotent recovery audit record, and removed the degraded marker in a crash-safe order. Before recovery, the operator must free or add enough capacity that recreating the reserve still leaves measured headroom for the final bounded SQLite/WAL recovery transaction and filesystem metadata. If reserve allocation or the final commit fails, remain degraded and reject writes; retry only after capacity is restored.

**Proposed failure and concurrency contract for review.** After `SQLITE_FULL`, capture the SQLite result and available OS error immediately, before any later SQLite call can replace diagnostic context. Inspect transaction state through `sqlite3_get_autocommit()` (exposed by rusqlite as `Connection::is_autocommit()`). Roll back only if the transaction remains active, then verify that no transaction remains before touching the reserve. A rollback failure or ambiguous state keeps the process fail-closed. A configured `max_page_count` ceiling is a logical SQLite limit, not proof of physical ENOSPC; that injected test remains rollback-only. The separate physical baseline in PR #118 demonstrates one database-path failure and rollback, not reserve release/recovery behavior or both SQLite transaction failure states. Any unclassified `SQLITE_FULL` still fails closed and cannot be retried as an ordinary write. Hold one private sidecar `flock(LOCK_EX)` admission lock before every PAOS write transaction, not only during recovery; after acquiring it, each writer checks both the database's durable storage state and the reserve. This serializes the daemon, operator CLI, scheduler and recovery across processes even if SQLite released its writer lock after an error. It coordinates only cooperating PAOS processes and does not claim protection from another process running as the same trusted UID. Any pilot schema change needs a versioned migration. See [SQLite's low-level system error API](https://www.sqlite.org/c3ref/system_errno.html).

The crash-safe ordering is: on storage failure, roll back/confirm transaction state, unlink the reserve and sync its parent directory, then commit one degraded-state marker and audit event. If that commit fails or the process stops between unlink and commit, the missing reserve itself keeps startup and every writer in degraded mode. During recovery, allocate a new temporary reserve file, sync it, atomically rename it into place and sync the directory before a transaction clears degraded state and records the idempotent recovery operation/audit receipt. A crash before that final database commit remains degraded; a crash after it leaves both a valid reserve and a committed recovery receipt. The same sidecar lock covers the entire sequence.

**Self-review finding — recovery needs post-reserve headroom.** The proposal allocates a replacement reserve before committing the final recovery state. Because [`fallocate()`](https://man7.org/linux/man-pages/man2/fallocate.2.html) allocates blocks to that reserve file, the subsequent SQLite/WAL transaction needs additional free capacity; a still-full filesystem cannot be presumed recoverable. Make this a precondition and verify failed recovery stays degraded.

**Independent self-review — freeze blockers before runtime implementation.** The failure ordering is coherent only if the implementation can enforce these additional invariants:

- The phrase “idempotent recovery receipt” needs an operation identity. Require an operator-supplied stable `recovery_id`; store it with the recovery receipt in the same transaction that clears degraded state. A retry with the same ID and binding returns the stored receipt; reuse with a different binding conflicts. The caller must reuse the ID after an unknown result. Test both a lost reply after commit and a retry after a crash before commit.
- The reserve and lock are security-sensitive pathnames. Keep their parent directory service-owned and mode `0700`; create reserve temporaries exclusively without following symlinks; validate the final reserve as a regular, singly linked file owned by the service with mode `0600`, expected size, and the database filesystem device. Create the lock file once with the same ownership/mode checks and never unlink or replace it, so concurrent processes cannot lock different inodes at the same pathname.
- “Every PAOS writer” must include startup/schema migration, WAL mode changes, operator CLI, daemon, scheduler, snapshot-import and recovery paths. No connection-opening path may perform a write before it has acquired the admission lock and checked storage state; a code audit must show every mutation passes through this gate.
- The first supported filesystem is ext4, so verify its filesystem type as well as matching `st_dev` for the database parent, temp directory, reserve and lock. Set and validate the temp directory in every process before any SQLite connection opens; keep it private and ensure the SQLite build/application does not override it through a higher-precedence setting.

Until these four points are reflected in the accepted contract and have executable evidence, the design is not ready for runtime code. The existing CI run cannot establish these invariants.

## Required evidence before calling this slice complete

- Use the Linux `fallocate(fd, 0, 0, bytes)` operation directly; do not fall back to `set_len` or a libc emulation. Fail startup if allocation is unsupported or fails. The first qualification target is a disposable ext4 filesystem. XFS, Btrfs, overlay, network and removable filesystems remain unsupported claims until their actual allocation and ENOSPC behavior is separately recorded. A successful `fallocate()` documents that later writes in its allocated range will not fail for lack of disk space; `posix_fallocate()` emulation has concurrency caveats. See [`fallocate(2)`](https://man7.org/linux/man-pages/man2/fallocate.2.html) and [`posix_fallocate(3)`](https://man7.org/linux/man-pages/man3/posix_fallocate.3.html).
- Do not choose a numeric reserve size by guess. Derive the minimum from the largest bounded pilot write transaction, its measured SQLite page/WAL growth, the degraded marker/audit write, and filesystem allocation and metadata margin. Measure that bound with actual ENOSPC on the qualified ext4 image and record the selected size and trace. If any write payload or transaction remains unbounded, bound it before claiming the reserve size is sufficient.
- Exercise actual `ENOSPC` on a disposable, size-limited Linux filesystem for the database path and, if distinct, the SQLite temporary-file path. [PR #118](https://github.com/JayM0826/PAOS/pull/118) partially covers the database path and verifies the prior receipt, quota/status, audit prefix and queued/unbound invocation. Exercise the temporary-file path separately when it is not colocated, then cover the reserve/degraded transition before considering this item complete.
- Exercise `SQLITE_FULL` at failure points that leave the transaction active and that cause automatic full-transaction rollback; verify recovery inspects the actual state before continuing.
- Interrupt the process after reserve release, marker creation, reserve recreation, recovery audit commit and marker removal. Restart must either remain degraded or recover exactly once; it must never silently resume writes with missing reserve.
- Attempt recovery with enough space to recreate the reserve but not enough for the final state/audit transaction. Verify writes remain denied and recovery succeeds exactly once only after the operator frees additional capacity.
- Race a second writer with the failing transaction and with recovery; verify it cannot pass the degraded check.
- Replay a recovery request after a lost reply with the same `recovery_id`; require one stored receipt, and reject a changed binding. Verify secure reserve/lock creation and startup rejection for symlinks, hard links, wrong owner/mode/size, filesystem mismatch, or an altered lock inode. Audit every database-open and mutation path, including migrations, and test that none bypasses the admission gate.
- Keep physical-device power-loss, removable/network storage, encrypted production stores and all canonical CTS separate and `not_run` until independently executed and reviewed.

## Proposed decisions for maintainer review

1. Approve a same-local-filesystem reserve beside the pilot database. Audit/recovery state remains in SQLite; separate audit/outbox stores are excluded.
2. Require SQLite temporary files to resolve to a private database parent on the same ext4 filesystem. Every process sets and validates `SQLITE_TMPDIR` before its first SQLite connection; reject startup if the filesystem or placement cannot be established, or if another SQLite setting overrides it.
3. Use direct Linux `fallocate(fd, 0, 0, bytes)` with no fallback. Fail closed when unsupported. Qualify ext4 first; do not claim support for another filesystem until its allocation and ENOSPC paths are recorded.
4. Use one stable, private sidecar lock file with `flock(LOCK_EX)` for every PAOS mutation, including startup and schema migration. Create it securely once and never unlink or replace it. Acquire it before any SQLite write or open path that may mutate state, then hold it through storage checks and commit/rollback. This is cooperative process serialization within the existing trusted-UID pilot boundary.
5. Use reserve absence as an additional fail-closed signal. Persist the degraded marker and audit after freeing the reserve; before recovery, require operator-provided headroom beyond the recreated reserve for the final bounded database/WAL and metadata writes. Restore and sync the validated reserve before clearing the marker and committing a receipt keyed by an operator-supplied stable `recovery_id`. Same-ID retries replay the receipt; changed bindings conflict. Inspect `Connection::is_autocommit()` after SQLite errors, roll back only when still active, and refuse writes if the state remains ambiguous.
6. Freeze the reserve size only after a disposable ext4 ENOSPC exercise measures the largest bounded database/WAL write, marker/audit write and filesystem margin. No numeric default is supported by current evidence.

Cross-platform Core tests may inject SQLite failures, but the storage-reserve claim belongs to the Linux local daemon and its qualified filesystem. The proposal remains design-only until the maintainer approves these choices; CTS-049 stays `not_run`.

Until these choices are reviewed and implemented, the `max_page_count` rollback test and physical ext4 baseline in [PR #118](https://github.com/JayM0826/PAOS/pull/118) remain failure-path evidence only. They do not establish a recovery reserve, degraded-state transition or full CTS-049.

---

# WP-012 本地存储预留提案

**状态：待维护者评审的设计提案；尚无代码实现，也不改变规范 CTS 状态。** 本提案针对 REQ-045，并为本地 SQLite 原型的 CTS-049 提供部分证据，不构成生产存储保障。

## 现有证据与缺口

`crates/paos-core/src/capacity_tests.rs` 中的连接级 `max_page_count` 用例注入 `SQLITE_FULL` 并验证回滚；另一个子进程用例会在 WAL 写入未提交时中断进程。这两个用例本身不会填满文件系统。另有测试型 [PR #118](https://github.com/JayM0826/PAOS/pull/118) 增加了真实 ext4 基线：[Ubuntu CI run 49096615129](https://github.com/JayM0826/PAOS/actions/runs/49096615129) 将一次性 128 MiB ext4 loop 镜像填充到剩余 4 MiB，在调用事务中尝试写入 32 MiB 审计触发数据，并观察到 `SQLITE_FULL` 映射为 `RESOURCE_EXHAUSTED`，当时可用空间为 0。删除填充文件后，测试确认状态/审计不变、任务仍排队且未绑定、旧回执可重放、重试只成功一次。这只覆盖数据库路径上的一种失败与回滚；没有覆盖 SQLite 临时文件路径，不能区分事务仍活动与 SQLite 自动撤销整笔事务的状态，也没有实现预留、降级模式、恢复余量或崩溃安全的存储转换。当前原型仍没有恢复预留空间或持久化的存储降级状态。

REQ-045 要求存储受压时保留关键控制状态。第 25.3 节要求预留 journal 容量、保全 D0 状态，并在存储满时暂停新事务。CTS-049 要求覆盖提交前后的满盘和断电场景。89 项规范 CTS 仍全部为 `not_run`。

## 推荐的首个实现

在 pilot 数据库旁、同一块本地文件系统上显式配置一个预留文件。其大小和实际分配方式须根据 SQLite/WAL 有界最坏写入量实测后再定，不先猜固定值。不得假定稀疏文件、可移动磁盘、网络挂载或任意文件系统一定能提供预留空间。

**待评审的路径约定。** 预留保护 pilot 数据库及其同目录 WAL、共享内存、回滚和 super-journal 文件。审计和恢复记录保存在该数据库；独立审计/outbox 文件不属于此切片。SQLite 也可能在所选临时目录放置语句日志、临时索引及其他临时文件。Linux pilot 必须在首次打开 SQLite 连接前将 `SQLITE_TMPDIR` 设为数据库私有父目录，并核验它与数据库位于同一文件系统。实现不得设置优先级更高的 `temp_store_directory` pragma 或 `sqlite3_temp_directory` 全局变量。若无法在 SQLite 打开前设置，或该目录不在受保护的本地文件系统上，后台应拒绝启动。不能把 `temp_store=MEMORY` 当作保障：SQLite 说明语句日志仍写磁盘，其他临时结构也可能溢出到磁盘。不支持可移动或网络路径。参见 [SQLite 的 `SQLITE_FULL` 说明](https://www.sqlite.org/rescode.html#full) 和[临时文件文档](https://www.sqlite.org/tempfiles.html)。

写入遇到 `SQLITE_FULL` 或 `ENOSPC` 时：

1. 检查 SQLite 当前事务状态，仅在事务仍活动时执行回滚。根据失败位置，`SQLITE_FULL` 可能只撤销失败语句，也可能自动撤销整笔事务。不返回回执、不绑定幂等键、不扣配额，也不把运行推进为成功。保留此前已提交的 D0 状态。参见 [SQLite 事务错误处理说明](https://www.sqlite.org/lang_transaction.html#response_to_errors_within_a_transaction)。
2. 释放预留文件并持久写入一个小型降级标记。如果这两个步骤之间进程中断，启动时发现预留缺失或无效也必须进入降级状态。
3. 返回 `RESOURCE_EXHAUSTED`。降级期间允许只读/导出，普通写入必须在开始前被拒绝。
4. 仅当本机操作者执行显式恢复、重新创建并同步预留空间、提交幂等的恢复审计记录，并以可抗崩溃的顺序移除降级标记后，才恢复写入。恢复前，操作者必须先释放或增加容量，确保重新分配预留后，仍为最终有界 SQLite/WAL 恢复事务及文件系统元数据留出经测量的空间。若预留分配或最终提交失败，继续保持降级并拒绝写入；容量恢复后再重试。

**待评审的失败与并发约定。** 遇到 `SQLITE_FULL` 后，立即保存 SQLite 结果码及可取得的操作系统错误，再通过 `sqlite3_get_autocommit()`（rusqlite 的 `Connection::is_autocommit()`）检查实际事务状态。仅在事务仍活动时回滚；随后确认事务已结束，再操作预留文件。回滚失败或状态不确定时，进程保持拒绝写入。配置的 `max_page_count` 是 SQLite 逻辑上限，不能证明物理 ENOSPC；该注入用例仍只验证回滚。[PR #118](https://github.com/JayM0826/PAOS/pull/118) 的独立 ext4 基线覆盖了数据库路径的一种失败与回滚，但不证明预留释放/恢复，也未区分 SQLite 两种事务失败状态。任何来源不明的 `SQLITE_FULL` 都按失败关闭处理，不能当普通写入重试。每个 PAOS 写事务开始前，都须先取得一个私有 sidecar `flock(LOCK_EX)` admission 锁；取得后检查数据库中的持久化存储状态和预留文件。这样，即使 SQLite 报错后释放写锁，也能串行化后台、操作者 CLI、调度器和恢复进程。该锁仅协调遵守规则的 PAOS 进程，不声称能防止当前可信 UID 下的其他进程直接写库。pilot schema 若有变更，还须加入版本化迁移。参见 [SQLite 底层系统错误接口](https://www.sqlite.org/c3ref/system_errno.html)。

崩溃安全顺序建议为：存储故障后回滚并确认事务状态，删除预留并同步父目录，再提交一条降级标记及审计事件。若该提交失败，或进程恰在删除预留后退出，预留缺失本身会让启动及每个写进程保持降级。恢复时先创建新的临时预留文件、同步文件、原子重命名到位并同步目录；随后才在数据库事务中清除降级状态并记录幂等恢复操作/审计回执。最终事务提交前崩溃仍处于降级；提交后崩溃时，预留和恢复回执都已持久化。整个顺序都持有同一 admission 锁。

**自评审发现——恢复时必须为预留文件之外的最终提交留出空间。** 当前顺序先重新分配预留，再提交恢复状态。Linux [`fallocate()`](https://man7.org/linux/man-pages/man2/fallocate.2.html) 会把磁盘块分配给预留文件，因此后续 SQLite/WAL 事务还需要额外可用空间；不能假定仍然满盘时可以完成恢复。应把剩余容量写成前置条件，并验证恢复失败后仍保持降级。

**独立自评审发现——进入运行时代码前还须冻结以下不变量。** 只有实现能保证下列条件，当前失败处理顺序才成立：

- “幂等恢复回执”必须有操作身份。要求操作者提供稳定的 `recovery_id`，并在清除降级状态的同一事务中与恢复回执一起保存。相同 ID、相同绑定的重试返回原回执；同一 ID 改绑则冲突。结果未知时调用方必须复用原 ID。测试需覆盖提交后丢失应答，以及提交前崩溃后的重试。
- 预留与锁是敏感路径。其父目录须由后台账户拥有且权限为 `0700`；创建预留临时文件时必须排斥已存在路径且不跟随符号链接；最终预留必须核验为后台属主、权限 `0600`、预期大小、同一文件系统上的普通单链接文件。锁文件应安全创建一次并核验属主/权限，之后不得删除或替换，以免并发进程在相同路径上锁住不同 inode。
- “每个 PAOS 写入者”必须包括启动/Schema 迁移、WAL 模式调整、操作者 CLI、后台、调度器、快照导入和恢复路径。任何打开数据库的路径都不得在取得 admission 锁并检查存储状态前写库；代码审查须确认每个变更入口都经过该门禁。
- 首版只支持 ext4，因此除数据库父目录、临时目录、预留和锁的 `st_dev` 一致外，还须核验文件系统类型。每个进程都必须在打开任何 SQLite 连接前设置并验证私有临时目录；SQLite 构建或应用不得以优先级更高的设置覆盖该目录。

在上述四项写入获接受的契约并有可执行证据前，方案尚不适合进入运行时代码。现有 CI 不能证明这些不变量。

## 声称此切片完成前所需证据

- 直接使用 Linux `fallocate(fd, 0, 0, bytes)`；不得回退到 `set_len` 或 libc 模拟实现。分配不受支持或失败时拒绝启动。首个资格验证目标为一次性 ext4 文件系统；XFS、Btrfs、overlay、网络及可移动文件系统，在实际分配与 ENOSPC 行为有记录前均不宣称支持。成功的 `fallocate()` 明确保证后续对已分配范围的写入不会因空间不足失败；`posix_fallocate()` 的模拟实现存在并发限制。参见 [`fallocate(2)`](https://man7.org/linux/man-pages/man2/fallocate.2.html) 和 [`posix_fallocate(3)`](https://man7.org/linux/man-pages/man3/posix_fallocate.3.html)。
- 不凭猜测设定预留字节数。根据 pilot 最大有界写事务、实测 SQLite 页/WAL 增长、降级标记/审计写入以及文件系统分配和元数据余量推导最小值。在合格 ext4 镜像上通过真实 ENOSPC 记录该上限及所选值。若任一写入载荷或事务仍无界，在限定它之前不得声称预留容量足够。
- 在一次性、容量受限的 Linux 文件系统上，分别对数据库路径以及（若不同）SQLite 临时文件路径触发真实 `ENOSPC`，再核对先前回执、配额、审计前缀及排队中的调用状态。[PR #118](https://github.com/JayM0826/PAOS/pull/118) 已部分覆盖数据库路径和对应状态核对；SQLite 临时文件路径及预留/降级转换仍需单独验证。
- 在 `SQLITE_FULL` 后事务仍活动和 SQLite 自动撤销整笔事务的失败点分别测试；恢复前须检查实际事务状态。
- 在预留释放、标记创建、预留恢复、恢复审计提交、标记删除之后分别中断进程并重启。系统必须保持降级或恰好恢复一次；预留缺失时绝不能悄然恢复写入。
- 测试操作者释放的空间刚够重建预留、却不够写入最终状态/审计事务的情况。确认写入仍被拒绝，只有操作者进一步释放容量后恢复才恰好成功一次。
- 让第二个写进程与失败事务及恢复操作竞争，确认它无法绕过降级检查。
- 使用相同 `recovery_id` 重放丢失应答的恢复请求，确认只存在一份回执，并拒绝改绑。验证预留/锁的安全创建；遇到符号链接、硬链接、属主/权限/大小错误、文件系统不匹配或锁 inode 被替换时，启动必须拒绝。审查包括迁移在内的所有数据库打开/变更路径，并测试它们不能绕过 admission 门禁。
- 实体设备断电、可移动/网络存储、生产加密存储及全部规范 CTS 仍需独立执行和评审；未完成前继续标记 `not_run`。

## 请求维护者评审的具体决定

1. 批准 pilot 数据库旁、同一本地文件系统上的预留文件；审计与恢复状态继续保存在 SQLite，排除独立审计/outbox 存储。
2. 要求 SQLite 临时文件落在私有数据库父目录和同一块 ext4 文件系统上。每个进程须在首次连接 SQLite 前设置并验证 `SQLITE_TMPDIR`；无法核验文件系统/路径或被其他 SQLite 设置覆盖时拒绝启动。
3. 使用 Linux 直接 `fallocate(fd, 0, 0, bytes)`，不采用回退。文件系统不支持时拒绝运行。先验证 ext4；其他文件系统须等分配和 ENOSPC 证据完成后再声明支持。
4. 所有 PAOS 变更（包括启动和 Schema 迁移）在任何可能改变数据库的连接操作前取得同一个稳定私有 sidecar 锁文件的 `flock(LOCK_EX)`，并持有到存储检查及提交/回滚结束。锁文件安全创建后不得删除或替换。这是在现有可信 UID 原型范围内的合作式进程串行化。
5. 将预留缺失作为额外的拒绝写入信号。释放并同步预留后写入降级标记及审计；恢复前要求操作者先额外腾出空间，以容纳重建预留后的最终数据库/WAL 和元数据写入。恢复预留并同步后，再清除标记并提交带稳定 `recovery_id` 的回执；相同 ID 重试返回原回执，改绑冲突。预留、锁文件须核验属主、权限、类型、链接数、大小及文件系统；SQLite 错误后检查 `Connection::is_autocommit()`，仅在事务仍活动时回滚；状态不确定时拒绝写入。
6. 仅在一次性 ext4 ENOSPC 试验测出最大有界数据库/WAL 写入、标记/审计写入和文件系统余量后，冻结预留容量。现有证据不支持任何数值默认值。

跨平台 Core 可注入 SQLite 错误，但预留空间的保证只针对 Linux 本地后台和经验证的文件系统。维护者批准前，本提案仍只有设计，CTS-049 继续为 `not_run`。

以上具体方案待维护者评审。`max_page_count` 回滚用例和 [PR #118](https://github.com/JayM0826/PAOS/pull/118) 的 ext4 基线都只证明失败路径，不满足 REQ-045 的恢复预留、降级转换或完整 CTS-049。
