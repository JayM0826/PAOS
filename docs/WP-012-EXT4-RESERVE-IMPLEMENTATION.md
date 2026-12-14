# WP-012: Linux ext4 reserve implementation candidate

## English

This is the first opt-in storage-reserve slice for the local PAOS pilot. It builds on the design reviewed in [PR #83](https://github.com/JayM0826/PAOS/pull/83) and the physical `SQLITE_FULL` baseline in [PR #118](https://github.com/JayM0826/PAOS/pull/118). It covers one Linux local database on a private ext4 directory. It does not complete CTS-049 or the PAOS storage architecture.

### Enable the profile

The database parent must be owned by the service account with mode `0700`; the initialized database must be a regular file with one hard link. Set `SQLITE_TMPDIR` in the shell or service manager **before starting every PAOS process that opens this database**. It must name that same private directory. The database directory and SQLite temporary directory must both be ext4 on the same device.

Before `storage-init`, stop every process that can write this database and keep it offline through initialization. This pilot's sidecar lock cannot fence a still-running `pilot-1` writer that predates the reserve profile. If initialization stops before the profile transaction commits—including after the reserve file and its directory entry are synced but before the `initializing` marker is written—sidecar files may exist while no protected profile does, so `storage-status` returns `UNAVAILABLE`. This is expected and does not mean initialization completed. Keep all writers stopped and retry `storage-init` with the same explicit reserve size; a valid reserve from the interrupted attempt is reused, while a different requested size conflicts. If initialization stops after the profile transaction commits, the database starts degraded/read-only; use `storage-recover` with a new stable recovery ID and the intended reserve size instead of retrying `storage-init`. The profile transaction now commits the protected SQLite application ID together with the profile metadata. After `storage-recover`, restart any daemon that was opened while the database was degraded; that instance intentionally stays read-only.

```sh
export SQLITE_TMPDIR=/var/lib/paos
paos /var/lib/paos/pilot.db init
paos /var/lib/paos/pilot.db storage-init 65536
paos /var/lib/paos/pilot.db storage-status
```

There is no automatic reserve-size default. `65536` bytes is the current minimum candidate and must remain qualified by the disposable ext4 test; operators may select a larger explicit value. The recovery path also requires at least 1 MiB of free ext4 space after re-creating the reserve. The Linux CI fixture reports the observed allocation and recovery-write headroom.

`storage-init` creates a preallocated same-directory reserve, a stable sidecar lock, and a profile marker. It changes the database format from `pilot-1` to `pilot-2`; older PAOS writers reject that format rather than bypassing the new storage admission path. The reserve profile is opt-in. Databases that have not enabled it keep the existing pilot behavior.

The follow-on local lifecycle-journal slice is stacked on this implementation and advances `pilot-2` to `pilot-3`. It preserves the ext4 profile, seeds existing runs with empty `history_complete=false` streams, and rejects older writers at the new version. It does not change the ext4 reserve behavior described here.

### Full-disk and recovery behavior

Every Core mutation checks the profile while holding the stable sidecar `flock`. The lock file is service-owned, mode `0600`, and is never removed or replaced. For the protected database, SQLite temporary storage is set to file mode and must use the validated `SQLITE_TMPDIR` path.

When a protected SQLite write returns `SQLITE_FULL`, the failed transaction unwinds first. The admission guard releases and syncs the reserve, writes a durable degraded marker, then attempts to record the degraded state and audit event. The missing/invalid reserve and marker both fail closed. Even an unsafe degraded-marker sidecar is treated as a read-only degraded latch so status remains diagnosable; recovery refuses to replace it, and an operator must inspect and remove the unexpected sidecar before retrying recovery. Reads, status inspection, and snapshot/export remain available; new Core writes return `RESOURCE_EXHAUSTED` until recovery.

After freeing disk space, the operator supplies a stable, globally unique recovery ID and an explicit reserve size:

```sh
paos /var/lib/paos/pilot.db storage-recover recovery:incident-001 65536
```

Recovery performs its pre-reserve phase using filesystem operations only. It preallocates and syncs the reserve, verifies at least 1 MiB of free ext4 space, then starts bounded SQLite writes to store the receipt, clear the database degraded flag, and append the recovery audit event. It clears the sidecar marker last. A retry with the same ID and reserve size returns the stored receipt; reusing that ID with a different size or generation conflicts. Recreating a missing reserve during a retry also requires the 1 MiB headroom. If space is still insufficient, the database remains closed to writes.

Startup repair of a recovery whose SQLite receipt already committed is best-effort. If the receipt is absent/invalid, marker metadata is unsafe, or writing/removing/syncing a marker fails, Core does not infer write readiness from the database receipt alone: it preserves the unhealthy result and opens a read-only Core for diagnosis. Startup repair may rewrite malformed marker contents only when `.paos-storage` itself is a service-owned, single-link regular file with mode `0600` on the database device; an unsafe storage-marker object remains read-only for diagnosis and requires operator inspection/removal before explicit recovery. Persisting the SQLite degraded latch is attempted but is not required for this already-read-only process to deny writes. For a valid committed receipt with incomplete sidecar cleanup, retry `storage-recover` with the same recovery ID and reserve size. An absent/invalid receipt remains read-only until operator diagnosis. A non-`ENOENT` error while looking up sidecar metadata aborts the protected health check before it can produce a read-only Core or status JSON; it still admits no writer. Direct read-only CLI paths do not run recovery repair, though `storage-status` still performs that health check. A focused Linux unit regression proves that only `ENOENT` is treated as absence: querying a child of a regular file yields `ENOTDIR` and propagates as `UNSUPPORTED`. Code/test head `2bd2099` passed [PR Rust/spec/pilot CI #872](https://github.com/JayM0826/PAOS/actions/runs/49309473514), [dual-architecture QEMU #405](https://github.com/JayM0826/PAOS/actions/runs/49309473581), [push CI #871](https://github.com/JayM0826/PAOS/actions/runs/49309458115), and [push QEMU #404](https://github.com/JayM0826/PAOS/actions/runs/49309457527). All canonical CTS remain `not_run`; CTS-049 is incomplete.

Every `path_exists` sidecar check treats only `ENOENT` as absence. Permission or I/O errors from `lstat` propagate from protected-store/health checks and stop write admission; depending on where they occur, status output may also fail rather than report `degraded`. An unreadable degraded latch is never treated as a missing latch.

### Review boundary

The latest PR #124 self-review found two additional gaps. Reading the SQLite application ID could block forever when the database path named a FIFO; opening with `O_NONBLOCK` and checking the opened descriptor now rejects non-regular paths, with a five-second-bounded ext4 regression. Initialization and recovery now include crash cuts before and after the profile commit and after the ready marker; the protected application ID is committed with profile metadata and restored during receipt-based recovery, so an interrupted enable cannot later be mistaken for an unprotected legacy database. Runtime commit `c07f147` passed [Rust/spec/pilot CI #783](https://github.com/JayM0826/PAOS/actions/runs/49212720774) and [QEMU #354](https://github.com/JayM0826/PAOS/actions/runs/49212720762) on x86_64 and ARM64; the physical ext4 fixture passed on x86_64. The following documentation-only commit records that evidence. These results cover the new regressions in disposable CI environments, not sudden physical power loss or complete CTS-049 qualification.

The physical ext4 loop-device fixture passed in [Linux CI run #572](https://github.com/JayM0826/PAOS/actions/runs/49122152470). It covers reserve release after a real `SQLITE_FULL`, unchanged invocation/quota state, degraded read-only behavior, recovery with a stable ID, duplicate recovery, competing writers, low-headroom refusal on both new recovery and receipt replay, a live Core across a changed reserve size, marker repair after a changed-size recovery commit, and process-abort cuts through final marker removal. The run began with 4 MiB free for a 32 MiB audit write; its recovery probe reported a 128 KiB reserve, zero measured free-space delta for the bounded recovery commit after reserve preallocation, and the required 1 MiB headroom. Follow-up self-review added malformed-marker and unsafe-reserve regressions: status remains readable as degraded, writers stay blocked, normal recovery repairs the malformed marker, and recovery refuses to replace an unsafe reserve until an operator removes it. A further availability review found that opening a FIFO marker could block before file-type validation. Marker reads now use `O_NONBLOCK`, and a time-bounded child regression verifies degraded status without hanging. Independent review also found malformed recovery payloads could be replayed as success; strict deserialization now validates every binding and rejects unknown or duplicate fields, with ext4 regressions for these cases. The current head passed [Rust/spec/pilot CI #679](https://github.com/JayM0826/PAOS/actions/runs/49170075627) and [QEMU #286](https://github.com/JayM0826/PAOS/actions/runs/49170075624) on x86_64 and ARM64; the physical ext4 fixture reran on x86_64 and reported 4 MiB before the 32 MiB failed write, a 128 KiB reserve, zero measured free-space delta for the bounded recovery commit, and 1 MiB minimum recovery headroom. These measurements apply to this disposable CI fixture; they do not qualify every ext4 mount option, storage device, or sudden physical power loss. The database-owning service account and root remain trusted, and this local pilot reserve is not a backup or tamper-proof boundary.

#### Post-approval self-review, 2026-12-14

Review of the latest ext4 implementation fixed three issues: protected history/audit reads now use the validated canonical database path; a stale Core no longer recreates the degraded marker after recovery because admission rechecks state under the sidecar lock; and initialization changes database permissions only after locking and revalidating the file. Independent review found no other lock-free production sidecar or database state changes. PR #124 head `4d7c4db` passed [Rust/spec/pilot CI #773](https://github.com/JayM0826/PAOS/actions/runs/49203515494) and [QEMU #347](https://github.com/JayM0826/PAOS/actions/runs/49203515495) on x86_64 and ARM64. Follow-up regressions now distinguish two SQLite outcomes: a page-capped write returns `SQLITE_FULL` while an explicit transaction remains active, and real ext4 ENOSPC triggers SQLite's automatic whole-transaction rollback, observed before the rusqlite transaction object is dropped. These cover the exercised page-limit and completion-audit failure paths, not every journal mode or disk-full point. CTS-049 remains incomplete; this Windows host has no Rust toolchain, so Rust evidence comes from CI.

All canonical system CTS remain tracked separately. CTS-049 is not complete because the remaining crash, recovery, and system-level acceptance cases have not been run.

## 中文

这是 PAOS 本地原型的首个可选存储预留切片，建立在 [PR #83](https://github.com/JayM0826/PAOS/pull/83) 的设计评审和 [PR #118](https://github.com/JayM0826/PAOS/pull/118) 的真实 `SQLITE_FULL` 基线之上。范围是一份位于私有 ext4 目录中的 Linux 本地数据库；它不代表 CTS-049 或 PAOS 存储架构已经完成。

### 启用配置

数据库父目录必须由后台账户持有，权限为 `0700`；已初始化数据库必须是只有一个硬链接的普通文件。每个会打开此数据库的 PAOS 进程启动前，都要在 shell 或服务管理器中设置 `SQLITE_TMPDIR`，并指向同一个私有目录。数据库目录和 SQLite 临时目录必须位于同一设备上的 ext4。

执行 `storage-init` 前，必须停止所有可能写入此数据库的进程，并在初始化完成前保持离线。当前原型的旁路锁无法约束尚未升级、仍在运行的 `pilot-1` 写入进程。如果配置事务提交前中断（包括预留文件和目录项已同步、但尚未写入 `initializing` 标记的切点），旁路文件可能已存在，而受保护配置尚未提交，因此 `storage-status` 会返回 `UNAVAILABLE`。这是预期行为，不代表初始化已完成。保持所有写入者停止，并使用相同的明确预留容量重试 `storage-init`；若中断时留下的预留文件属性和容量有效，重试会复用它；指定不同容量则冲突。如果在配置事务提交后中断，数据库会以降级只读状态启动；此时应使用新的稳定恢复 ID 和目标预留容量执行 `storage-recover`，不要重试 `storage-init`。现在受保护 SQLite application ID 会与配置元数据在同一事务提交。`storage-recover` 完成后，如果后台进程是在数据库降级期间启动的，必须重启该进程；它会继续保持只读。

```sh
export SQLITE_TMPDIR=/var/lib/paos
paos /var/lib/paos/pilot.db init
paos /var/lib/paos/pilot.db storage-init 65536
paos /var/lib/paos/pilot.db storage-status
```

系统不会自动猜测预留容量。`65536` 字节是当前候选下限，必须由一次性 ext4 测试持续验证；操作者也可明确指定更大容量。恢复时，重新建立预留文件后还必须留有至少 1 MiB ext4 可用空间。Linux CI 夹具会报告实际分配和恢复写入所需余量。

`storage-init` 会创建同目录预留文件、稳定的旁路锁及配置标记，并将数据库格式从 `pilot-1` 升至 `pilot-2`。旧版 PAOS 写入程序会拒绝该格式，避免绕过新的存储准入流程。预留配置默认关闭；未启用的数据库保持原有原型行为。

后续的本地生命周期日志切片以此实现为基础，将格式从 `pilot-2` 升至 `pilot-3`。它保留 ext4 配置，为已有运行建立 `history_complete=false` 的空日志流，并拒绝旧版写入程序。该切片不改变本文所述 ext4 预留行为。

### 磁盘写满与恢复

Core 的每项写入都在持有同一个稳定旁路 `flock` 时核验配置。锁文件由后台账户持有，权限为 `0600`，不会删除或替换。受保护数据库将 SQLite 临时存储设为文件模式，并要求使用已核验的 `SQLITE_TMPDIR` 路径。

受保护 SQLite 写入返回 `SQLITE_FULL` 时，失败事务先退出。准入锁随后释放并同步预留空间，写入持久降级标记，再尝试记录数据库降级状态与审计事件。预留文件缺失或不合规都会关闭写入。即使降级标记 sidecar 本身不安全，系统仍将其视为只读降级锁存，使状态查询可用；恢复流程不会替换它，操作者须先检查并移除异常 sidecar，再重试恢复。只读查询、状态检查和快照/导出仍可使用；恢复前，新的 Core 写入返回 `RESOURCE_EXHAUSTED`。

操作者清出磁盘空间后，提供稳定且全局唯一的恢复 ID 和明确容量：

```sh
paos /var/lib/paos/pilot.db storage-recover recovery:incident-001 65536
```

恢复流程在预留恢复前只执行文件系统操作。它先预分配并同步预留文件，核验 ext4 至少还剩 1 MiB 空间，然后才开始有界 SQLite 写入，保存回执、清除数据库降级标记并追加恢复审计事件，最后清除旁路标记。使用相同 ID 和容量重试会返回已存回执；同一 ID 对应不同容量或代次时会冲突。重试时如果需要重建缺失的预留文件，也必须先满足 1 MiB 空间要求。磁盘空间仍不足时，数据库继续禁止写入。

若 SQLite 恢复回执已提交，启动时的旁路标记修复属于尽力而为。如果回执缺失/无效、标记属性不安全，或写入/删除/同步标记失败，Core 不会仅凭数据库回执认定可写：它保留未确认健康状态，并以只读 Core 提供诊断。启动修复只有在 `.paos-storage` 本身是后台账户持有、单硬链接、权限 `0600` 且与数据库同设备的普通文件时，才可改写其中格式错误的内容；若标记文件对象属性不安全，则继续只读供诊断，须由操作者检查/移除后再显式恢复。持久化 SQLite 降级锁存会尽力尝试，但当前只读进程拒绝写入并不依赖该步骤。若已有有效提交回执但旁路清理未完成，可使用同一恢复 ID 和预留容量重试 `storage-recover`；若回执缺失或无效，则保持只读并交由操作者诊断。sidecar 元数据查询遇到非 `ENOENT` 错误时，受保护健康检查会在返回只读 Core 或状态 JSON 前报错，但仍不会准入写入者。直接只读 CLI 路径不执行恢复修复；不过 `storage-status` 仍会做该健康检查。现有专门 Linux 单元回归验证只有 `ENOENT` 才表示缺失：对普通文件的子路径查询产生 `ENOTDIR`，并作为 `UNSUPPORTED` 传播。代码/测试头部 `2bd2099` 已通过 [PR Rust/规范/原型 CI #872](https://github.com/JayM0826/PAOS/actions/runs/49309473514)、[双架构 QEMU #405](https://github.com/JayM0826/PAOS/actions/runs/49309473581)、[推送 CI #871](https://github.com/JayM0826/PAOS/actions/runs/49309458115) 和[推送 QEMU #404](https://github.com/JayM0826/PAOS/actions/runs/49309457527)。89 项规范 CTS 仍为 `not_run`；CTS-049 尚未完成。

所有 `path_exists` sidecar 检查只有在收到 `ENOENT` 时才视为缺失。权限或 I/O 类 `lstat` 错误会从受保护存储/健康检查向上传播并关闭写入准入；具体错误发生位置不同，状态输出也可能报错，而不是返回 `degraded`。无法读取的降级锁存绝不会被当成不存在。

### 评审边界

PR #124 的最新自审又发现两处缺口。读取 SQLite application ID 时，如果数据库路径指向 FIFO，可能永久阻塞；现改用 `O_NONBLOCK` 并核验已打开的文件描述符，拒绝非普通文件，同时加入五秒限时 ext4 回归。初始化与恢复新增了配置事务前后、ready 标记之后的崩溃切点；受保护 application ID 与配置元数据同事务提交，并在基于回执的恢复中补齐，因此初始化中断后不会再把受保护数据库误判成未保护的旧数据库。运行时代码提交 `c07f147` 已在 x86_64 与 ARM64 通过 [Rust/规范/原型 CI #783](https://github.com/JayM0826/PAOS/actions/runs/49212720774) 和 [QEMU #354](https://github.com/JayM0826/PAOS/actions/runs/49212720762)，真实 ext4 夹具也在 x86_64 通过；随后仅文档更新的提交记录了这些结果。这些结果覆盖一次性 CI 环境中的新增回归，不代表实物断电或 CTS-049 全面验收。

真实 ext4 loop 设备夹具已在 [Linux CI run #572](https://github.com/JayM0826/PAOS/actions/runs/49122152470) 通过。它覆盖实际 `SQLITE_FULL` 后释放预留、调用与配额保持不变、降级只读、稳定 ID 恢复、重复恢复、竞争写入、新恢复与回执重放的低余量拒绝、变更预留容量时仍运行的 Core、提交后按回执修复标记，以及直到最终标记删除的进程强制中止切点。该次写入 32 MiB 审计数据前有 4 MiB 可用空间；恢复探针报告预留 128 KiB、预分配后的有界恢复提交没有观测到额外可用空间变化，并满足至少 1 MiB 恢复余量。后续自审又加入损坏标记与不安全预留文件回归：状态仍可读为降级、写入被阻止、常规恢复可修复损坏标记；预留属性不安全时恢复拒绝覆盖，须由操作者移除后再恢复。进一步的可用性审查发现，FIFO 标记会在文件类型核验前阻塞打开。现改为用 `O_NONBLOCK` 读取标记，并增加有时限的子进程回归，验证状态查询不会挂起。独立审查还发现损坏恢复回执可能被错误重放；现以严格反序列化验证全部绑定，并拒绝未知字段和重复键，ext4 夹具覆盖这些回归。当前头部已在 x86_64 和 ARM64 通过 [Rust/规范/原型 CI #679](https://github.com/JayM0826/PAOS/actions/runs/49170075627) 与 [QEMU #286](https://github.com/JayM0826/PAOS/actions/runs/49170075624)；真实 ext4 夹具在 x86_64 重跑，测得写入前 4 MiB、32 MiB 审计失败写入、128 KiB 预留、恢复事务额外可用空间变化为 0、至少 1 MiB 恢复余量。这些测量仅适用于一次性 CI 夹具，不代表覆盖所有 ext4 挂载配置、存储设备或真实物理断电。数据库所属后台账户和 root 仍在信任边界内；本地预留机制不是备份，也不能防篡改。

#### 获批后的自审，2026-12-14

对最新 ext4 实现的复审修复了三处问题：受保护历史/审计读取现在使用已验证的规范化数据库路径；准入流程在旁路锁内重核状态，避免旧 Core 在恢复后重新创建降级标记；初始化只在取得锁并重核文件后修改数据库权限。独立复审没有发现其他生产环境中锁外的 sidecar 或数据库状态变更。PR #124 头部 `4d7c4db` 已通过 x86_64 与 ARM64 的 Rust/规范/原型 CI [#773](https://github.com/JayM0826/PAOS/actions/runs/49203515494) 和 QEMU [#347](https://github.com/JayM0826/PAOS/actions/runs/49203515495)。后续回归现分别覆盖两种 SQLite 结果：页数上限写入返回 `SQLITE_FULL` 时外层显式事务仍活动；真实 ext4 ENOSPC 则触发 SQLite 自动回滚整笔事务，并在 rusqlite 事务对象释放前观察状态。这些证据覆盖本次页数上限和完成审计失败路径，不代表覆盖所有日志模式或所有磁盘写满时点。CTS-049 仍未完成；当前 Windows 主机没有 Rust 工具链，因此 Rust 证据来自 CI。

89 项规范系统 CTS 仍单独追踪。由于崩溃、恢复和系统级验收尚未全部运行，CTS-049 仍未完成。

### 2026-12-14 follow-up review / 后续复审

An independent review found that the active-transaction state had only been observed in a standalone in-memory test; the protected Core ext4 case covered SQLite's automatic full-transaction rollback path. A regression now runs in the same disposable ext4 fixture: it applies a SQLite page ceiling to a protected write, triggers `SQLITE_FULL` while the transaction remains active, and checks that rollback precedes reserve release/degraded-state persistence, with invocation and quota unchanged and later writes denied. This case injects the page-limit error and does not claim physical ENOSPC; the real ext4 exhaustion path remains separately covered. Head `214f600` passed PR Rust/spec/pilot CI [#843](https://github.com/JayM0826/PAOS/actions/runs/49278034863), push CI [#842](https://github.com/JayM0826/PAOS/actions/runs/49278027205), and dual-architecture QEMU [#384](https://github.com/JayM0826/PAOS/actions/runs/49278034990); the physical ext4 fixture passed on x86_64, and QEMU passed on x86_64 and ARM64.

独立复核发现，活动事务状态此前只在独立内存测试中观察，受保护 Core 的 ext4 场景覆盖的是 SQLite 自动回滚整笔事务的路径。现为同一一次性 ext4 夹具补充回归：对受保护写入设置 SQLite 页数上限，在事务仍活动时触发 `SQLITE_FULL`，并核对事务回滚后才释放预留、持久化降级状态，同时调用与配额保持不变，后续写入被拒绝。该用例通过页数上限注入错误，不冒充真实 ENOSPC；真实 ext4 磁盘耗尽路径仍单独覆盖。当前头部 `214f600` 已通过 PR Rust/规范/原型 CI [#843](https://github.com/JayM0826/PAOS/actions/runs/49278034863)、推送 CI [#842](https://github.com/JayM0826/PAOS/actions/runs/49278027205) 和双架构 QEMU [#384](https://github.com/JayM0826/PAOS/actions/runs/49278034990)；真实 ext4 夹具在 x86_64 通过，QEMU 在 x86_64 和 ARM64 均通过。

### Latest committed-recovery marker metadata regression / 最新已提交恢复的标记属性回归

Review found that a valid recovery receipt and reserve could cause startup repair to replace an unsafe `.paos-storage` filesystem object. Automatic repair now requires safe marker metadata; explicit `storage-recover` also refuses to replace the object until an operator inspects and removes it. The Linux ext4 fixture verifies that the unsafe marker remains unchanged and all writes stay blocked through both paths, then verifies successful explicit recovery after operator removal. Code/test head `e8594b1` passed [Rust/spec/pilot CI #898](https://github.com/JayM0826/PAOS/actions/runs/49331480362) with the physical ext4 fixture, and dual-architecture QEMU [#425](https://github.com/JayM0826/PAOS/actions/runs/49331480303). Push validations also passed: [Rust/spec/pilot #897](https://github.com/JayM0826/PAOS/actions/runs/49331465497) and [QEMU #424](https://github.com/JayM0826/PAOS/actions/runs/49331465491). This remains disposable-CI evidence; it does not qualify physical power loss or complete CTS-049.

复审发现，有效恢复回执和预留文件可能促使启动修复替换属性不安全的 `.paos-storage` 文件对象。现要求自动修复前标记元数据安全；显式 `storage-recover` 也会拒绝替换该对象，直到操作者检查并移除异常文件。Linux ext4 夹具验证两条路径都会保持异常标记不变并阻止写入，且操作者移除后显式恢复成功。代码/测试头部 `e8594b1` 已通过含真实 ext4 夹具的 [Rust/规范/原型 CI #898](https://github.com/JayM0826/PAOS/actions/runs/49331480362) 和双架构 QEMU [#425](https://github.com/JayM0826/PAOS/actions/runs/49331480303)。推送验证也已通过：[Rust/规范/原型 #897](https://github.com/JayM0826/PAOS/actions/runs/49331465497) 与 [QEMU #424](https://github.com/JayM0826/PAOS/actions/runs/49331465491)。这仍是一次性 CI 证据，不构成实物断电验证或 CTS-049 完成证明。
### Latest SQLITE_FULL reserve-release failure review / 最新 SQLITE_FULL 预留释放失败自审

Self-review found that reserve removal or directory-sync failure caused the `SQLITE_FULL` handler to skip both degraded-state latches. The admission guard now attempts the degraded sidecar and SQLite degraded state independently even when reserve release fails. A disposable ext4 regression injects a reserve-removal failure, confirms the reserve remains while both latches persist, verifies later writes are denied, and successfully recovers. The injected unlink failure is not a physical disk/device fault. Code/test head `c03e4a3` passed PR Rust/spec/pilot CI [#49394974629](https://github.com/JayM0826/PAOS/actions/runs/49394974629), including x86_64/ARM64 Rust checks and the physical ext4 fixture, and dual-architecture QEMU [#49394974614](https://github.com/JayM0826/PAOS/actions/runs/49394974614). CTS-049 remains incomplete; these CI results are not physical power-loss qualification.

自审发现：删除预留文件或同步目录失败时，原 `SQLITE_FULL` 处理会跳过降级 sidecar 和 SQLite 降级状态。准入锁现在无论预留释放是否成功，都会分别尝试持久化这两种降级锁存。一次性 ext4 回归通过注入预留删除失败，确认预留文件仍在而两个锁存均已持久化、后续写入被拒绝，随后可以成功恢复。注入的 unlink 失败不代表真实磁盘/设备故障。代码/测试头部 `c03e4a3` 已通过 PR Rust/规范/原型 CI [#49394974629](https://github.com/JayM0826/PAOS/actions/runs/49394974629)，其中 x86_64/ARM64 Rust 检查及真实 ext4 夹具通过；双架构 QEMU [#49394974614](https://github.com/JayM0826/PAOS/actions/runs/49394974614) 也通过。CTS-049 仍未完成；这些 CI 结果不构成实物断电资格验证。

The stacked PR #125 head `b0343cb`, which includes this fix, also passed PR Rust/spec/pilot CI [#49395014634](https://github.com/JayM0826/PAOS/actions/runs/49395014634) and dual-architecture QEMU [#49395014452](https://github.com/JayM0826/PAOS/actions/runs/49395014452), plus the corresponding push checks [#49394997057](https://github.com/JayM0826/PAOS/actions/runs/49394997057) and [#49394997702](https://github.com/JayM0826/PAOS/actions/runs/49394997702).

堆叠 PR #125 头部 `b0343cb` 也包含此修复，并通过 PR Rust/规范/原型 CI [#49395014634](https://github.com/JayM0826/PAOS/actions/runs/49395014634) 和双架构 QEMU [#49395014452](https://github.com/JayM0826/PAOS/actions/runs/49395014452)，以及对应的推送检查 [#49394997057](https://github.com/JayM0826/PAOS/actions/runs/49394997057) 和 [#49394997702](https://github.com/JayM0826/PAOS/actions/runs/49394997702)。

### Near-full commit with lost-reply cut / 近满盘提交后回执丢失切点

A disposable QEMU case submits a real invocation with 1–8 MiB initially free. Alongside the pressure file it creates a separate service-owned `0600` sentinel. After SQLite durably commits and before `invoke_local` can return its receipt, the test-only hook writes the fixture-owned pressure file until ext4 returns actual `ENOSPC`, syncs the file and directory, confirms at most 3 KiB remains, and lets the host cut QEMU. After ext4 journal replay, reboot may reclaim a small amount of metadata space (bounded at 256 KiB); the fixture verifies the sentinel's exact content and mode, removes only its own pressure file, refills to 1–8 MiB free, then reads the committed run and replays the same receipt twice while near full. It checks the sentinel again, and verifies quota and completion counters remain at two. The host verifier requires the sentinel-preservation marker on both architectures. This guards fixture cleanup only; it is not production user-asset reclamation. This is partial CTS-049 evidence for the post-commit/ENOSPC/lost-reply boundary. Code/test head `c633583` passed push Rust/spec/pilot CI [#49382123550](https://github.com/JayM0826/PAOS/actions/runs/49382123550), PR Rust/spec/pilot CI [#49382134101](https://github.com/JayM0826/PAOS/actions/runs/49382134101), push dual-architecture QEMU [#49382123557](https://github.com/JayM0826/PAOS/actions/runs/49382123557), and PR QEMU [#49382134154](https://github.com/JayM0826/PAOS/actions/runs/49382134154). Both QEMU architectures observed 1 KiB available after commit and emitted `PAOS_PROTECTED_FIXTURE_FILE_PRESERVED` before passing the selective-reclaim/refill/replay assertions. QEMU SIGKILL is not physical power loss, and CTS-049 remains `not_run`.

一次性 QEMU 场景会在最初仅剩 1–8 MiB 时提交真实调用，并在压力文件旁创建后台账户持有的 `0600` 哨兵文件。SQLite 持久提交后、`invoke_local` 返回回执前，仅测试构建启用的钩子会持续写入夹具专用压力文件，直到 ext4 返回真实 `ENOSPC`；随后同步文件和目录，确认剩余不超过 3 KiB，再由宿主机强停 QEMU。ext4 重放日志后可能释放少量元数据空间（上限 256 KiB）；夹具先核对哨兵的精确内容和权限，只删除自己的压力文件，再重新填充至仅剩 1–8 MiB，然后在近满盘状态读取已提交运行记录并重放同一回执两次；最后再次核对哨兵，并确认配额与完成计数仍为两次。宿主验证器要求两种架构都输出哨兵保留标记。这只保护测试夹具的选择性清理，不代表生产环境的用户资产回收。该场景为 CTS-049 的提交后/ENOSPC/回执丢失边界提供局部证据。代码/测试头部 `c633583` 已通过推送 Rust/规范/原型 CI [#49382123550](https://github.com/JayM0826/PAOS/actions/runs/49382123550)、PR Rust/规范/原型 CI [#49382134101](https://github.com/JayM0826/PAOS/actions/runs/49382134101)、推送双架构 QEMU [#49382123557](https://github.com/JayM0826/PAOS/actions/runs/49382123557) 和 PR QEMU [#49382134154](https://github.com/JayM0826/PAOS/actions/runs/49382134154)。两种 QEMU 架构均观察到提交后仅剩 1 KiB，并发出 `PAOS_PROTECTED_FIXTURE_FILE_PRESERVED`，随后通过选择性清理/重填/回执重放断言。QEMU 强停不等于真实物理断电，CTS-049 仍为 `not_run`。

### Near-full ext4 pre-commit cut / 近满 ext4 提交前中断

A second disposable QEMU case reaches the SQLite commit hook with 1–8 MiB initially free. While the invocation transaction is pending and before SQLite can append its WAL commit record, the test-only hook writes only the fixture-owned pressure file until ext4 returns actual `ENOSPC`, syncs the file and directory, then lets the host kill QEMU. On the next boot the fixture reclaims only that pressure file, refills the filesystem to 1–8 MiB free, and checks that the interrupted run is still queued, no idempotency binding or quota charge survived, and the prior audit is unchanged. It also replays the earlier committed receipt after reboot, then retries the interrupted request; the retry creates a first receipt and a second replay leaves the quota charged once. A separate service-owned `0600` sentinel survives both boots. Strengthened code/test head `75ca2c2` passed PR Rust/spec/pilot CI [#49406760679](https://github.com/JayM0826/PAOS/actions/runs/49406760679), including the physical ext4 fixture, and PR dual-architecture QEMU [#49406760696](https://github.com/JayM0826/PAOS/actions/runs/49406760696). Push Rust/spec/pilot CI [#49406749473](https://github.com/JayM0826/PAOS/actions/runs/49406749473) and dual-architecture QEMU [#49406749486](https://github.com/JayM0826/PAOS/actions/runs/49406749486) also passed. This is a virtual power cut, not physical power-loss qualification. CTS-049 remains `not_run`.

第二个一次性 QEMU 场景在最初仅剩 1–8 MiB 时进入 SQLite 提交钩子。调用事务尚未提交、SQLite 尚未写入 WAL 提交记录时，仅测试钩子会写入夹具专用压力文件，直至 ext4 返回真实 `ENOSPC`，同步文件和目录后由宿主强停 QEMU。下一次启动只回收该压力文件，再填充至剩余 1–8 MiB；随后核对中断的任务仍在队列中、没有幂等绑定或配额扣减、原审计状态未变。还会在重启后重放此前已提交的回执，再重试中断请求；重试生成首次回执，再重放一次仍只扣额一次。独立后台账户持有的 `0600` 哨兵跨两次启动保留。加强后的代码/测试头部 `75ca2c2` 已通过 PR Rust/规范/原型 CI [#49406760679](https://github.com/JayM0826/PAOS/actions/runs/49406760679)，包含真实 ext4 夹具；PR 双架构 QEMU [#49406760696](https://github.com/JayM0826/PAOS/actions/runs/49406760696) 也通过。推送 Rust/规范/原型 CI [#49406749473](https://github.com/JayM0826/PAOS/actions/runs/49406749473) 和双架构 QEMU [#49406749486](https://github.com/JayM0826/PAOS/actions/runs/49406749486) 同样通过。这是虚拟断电，不构成实物断电资格验证。CTS-049 仍为 `not_run`。
