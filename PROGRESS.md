# PAOS development evidence and remaining work

## WP-012 pre-marker initialization crash recovery review, 2026-12-14

Self-review found an untested interruption point in `storage-init`: the reserve file and its directory entry could already be synced while the `initializing` marker and protected database profile were still absent. Added a deterministic crash cut at that boundary to the disposable ext4 fixture. The regression confirms that the database remains unavailable for writes, a different reserve size conflicts, and retrying with the original explicit size reuses the valid reserve and reaches `ready`. The bilingual operator note now covers this state. Code/test head `e2d6e2e` passed push Rust/spec/pilot CI [#915](https://github.com/JayM0826/PAOS/actions/runs/49350079034), PR CI [#916](https://github.com/JayM0826/PAOS/actions/runs/49350088261), push QEMU [#437](https://github.com/JayM0826/PAOS/actions/runs/49350079100), and PR QEMU [#438](https://github.com/JayM0826/PAOS/actions/runs/49350088491); both QEMU architectures passed and the physical ext4 fixture passed in each Rust run. Local spec, pilot-oracle, layout, bilingual and diff checks passed; this Windows host has no Cargo toolchain. This is disposable CI evidence, not physical power-loss qualification or CTS-049 completion. All 89 canonical system CTS remain `not_run`.

## WP-012 初始化标记前中断恢复自审，2026-12-14

自审发现 `storage-init` 有一个未覆盖的中断切点：预留文件及其目录项已同步，但 `initializing` 标记和受保护数据库配置尚不存在。现为一次性 ext4 夹具增加确定性崩溃点。回归确认数据库仍拒绝写入、不同预留容量发生冲突，使用原先明确容量重试可复用有效预留并进入 `ready`。双语运维说明已补充此状态。代码/测试头部 `e2d6e2e` 已通过推送 Rust/规范/原型 CI [#915](https://github.com/JayM0826/PAOS/actions/runs/49350079034)、PR CI [#916](https://github.com/JayM0826/PAOS/actions/runs/49350088261)、推送 QEMU [#437](https://github.com/JayM0826/PAOS/actions/runs/49350079100) 和 PR QEMU [#438](https://github.com/JayM0826/PAOS/actions/runs/49350088491)；两种 QEMU 架构均通过，两个 Rust 任务中的真实 ext4 夹具也均通过。本地规范、pilot oracle、布局、双语和 diff 检查通过；此 Windows 主机没有 Cargo 工具链。这是一次性 CI 证据，不等于实物断电资格验证或 CTS-049 完成；89 项规范系统 CTS 仍全部为 `not_run`。


## WP-042 snapshot publication durability review, 2026-12-14

Self-review found that snapshot data was synced before publication, but the destination directory entry was not. After the no-clobber hard link, Unix builds now sync the destination directory before reporting success. If that sync fails, the command returns an error and the operator guide warns that the published file may already exist. The first CI attempt caught a moved-`PathBuf` compile error; commit `f2208ae` fixed it by borrowing the path. Code/test head `f2208ae` passed push Rust/spec/pilot CI [#907](https://github.com/JayM0826/PAOS/actions/runs/49342867284), PR CI [#908](https://github.com/JayM0826/PAOS/actions/runs/49342884471), push QEMU [#432](https://github.com/JayM0826/PAOS/actions/runs/49342867257), and PR QEMU [#433](https://github.com/JayM0826/PAOS/actions/runs/49342884236); x86_64 and ARM64 QEMU boot/persistent-state checks passed. The physical ext4 fixture passed in both Rust runs. Follow-up bilingual documentation head `7a42e0a` passed push Rust/spec/pilot CI [#911](https://github.com/JayM0826/PAOS/actions/runs/49345048476), PR CI [#912](https://github.com/JayM0826/PAOS/actions/runs/49345064528), and dual-architecture PR QEMU [#435](https://github.com/JayM0826/PAOS/actions/runs/49345064376). Local spec, pilot-oracle, layout, bilingual-structure and diff checks passed; this Windows host has no Cargo toolchain. Directory sync is a Unix implementation detail; non-Unix builds make no equivalent durability claim. This remains local snapshot export, not full backup/restore or CTS-049 evidence. All 89 canonical system CTS remain `not_run`; PR #125 remains open, unmerged, mergeable and stacked on #124.

## WP-042 快照发布耐久性自审，2026-12-14

自审发现快照数据已在发布前刷盘，但目标目录项没有同步。现于不覆盖目标的硬链接发布后，在 Unix 上同步目标目录，再报告成功。若目录同步失败，命令返回错误；双语运维说明提醒操作者已发布的文件可能存在。首轮 CI 抓到 `PathBuf` 已移动导致的编译错误；提交 `f2208ae` 改为借用路径修正。代码/测试头部 `f2208ae` 已通过推送 Rust/规范/原型 CI [#907](https://github.com/JayM0826/PAOS/actions/runs/49342867284)、PR CI [#908](https://github.com/JayM0826/PAOS/actions/runs/49342884471)、推送 QEMU [#432](https://github.com/JayM0826/PAOS/actions/runs/49342867257) 和 PR QEMU [#433](https://github.com/JayM0826/PAOS/actions/runs/49342884236)；x86_64 与 ARM64 的启动/持久化检查通过。两次 Rust CI 中真实 ext4 夹具也通过。后续双语文档头部 `7a42e0a` 已通过推送 Rust/规范/原型 CI [#911](https://github.com/JayM0826/PAOS/actions/runs/49345048476)、PR CI [#912](https://github.com/JayM0826/PAOS/actions/runs/49345064528) 和双架构 PR QEMU [#435](https://github.com/JayM0826/PAOS/actions/runs/49345064376)。本地规范、pilot oracle、布局、双语结构和 diff 检查通过；此 Windows 主机没有 Cargo 工具链。目录同步仅由 Unix 实现；非 Unix 平台不宣称具有等效的耐久性保证。本工作仍只是本地快照导出，不等于完整备份/恢复或 CTS-049 证据。89 项规范系统 CTS 仍全部为 `not_run`；PR #125 仍开放、未合并、可合并并堆叠在 #124 上。

## WP-012 lifecycle branch sync after unsafe-marker review, 2026-12-14

Merge commit `bdfc45f` brings the latest approved ext4 branch head `3290ad9` into lifecycle PR #125. The only conflict was the progress record; resolution preserves the WP-042 snapshot review and the ext4 unsafe-marker recovery review. Runtime changes merged cleanly. Synchronized head push Rust/spec/pilot CI [#901](https://github.com/JayM0826/PAOS/actions/runs/49335701700) and PR CI [#902](https://github.com/JayM0826/PAOS/actions/runs/49335723636) passed on x86_64 and ARM64 with the physical ext4 fixture; push QEMU [#427](https://github.com/JayM0826/PAOS/actions/runs/49335701052) and PR QEMU [#428](https://github.com/JayM0826/PAOS/actions/runs/49335724289) passed on both architectures. PR #125 remains open, unmerged, mergeable and stacked on #124. CTS-049, REQ-045 and physical power-loss qualification remain incomplete.

## WP-012 不安全标记复审后的生命周期分支同步，2026-12-14

合并提交 `bdfc45f` 将获批 ext4 分支最新头部 `3290ad9` 纳入生命周期 PR #125。唯一冲突位于进度记录；解决时保留了 WP-042 快照自审和 ext4 异常标记恢复自审，运行时代码无冲突并自动合并。同步后的头部已在 x86_64、ARM64 通过推送 Rust/规范/原型 CI [#901](https://github.com/JayM0826/PAOS/actions/runs/49335701700) 和 PR CI [#902](https://github.com/JayM0826/PAOS/actions/runs/49335723636)，包括真实 ext4 夹具；推送 QEMU [#427](https://github.com/JayM0826/PAOS/actions/runs/49335701052) 与 PR QEMU [#428](https://github.com/JayM0826/PAOS/actions/runs/49335724289) 也已在两种架构通过。PR #125 仍开放、未合并、当前可合并并堆叠在 #124 上。CTS-049、REQ-045 和实物断电资格验证仍未完成。

## WP-042 snapshot format/source consistency self-review, 2026-12-14

The snapshot reader previously accepted a pilot-3 database relabeled as `pilot-snapshot-1`, which bypasses format-2's required lifecycle-journal validation. Snapshot inspection now checks that format 2 is paired with source `pilot-3`, and that format 1 is not paired with `pilot-3`. The prior format-1 compatibility path without source-version metadata remains supported. Tests cover both the rejected downgrade and accepted legacy snapshot. Code/test head `5f54494` passed Rust/spec/pilot CI on x86_64 and ARM64, including `cargo fmt`, workspace tests, build, Clippy, migration/rollback checks, package validation and the physical ext4 ENOSPC fixture ([push #889](https://github.com/JayM0826/PAOS/actions/runs/49325748002), [PR #890](https://github.com/JayM0826/PAOS/actions/runs/49325761737)); both new snapshot regressions passed on both architectures. PR QEMU [#418](https://github.com/JayM0826/PAOS/actions/runs/49325761973) and push QEMU [#417](https://github.com/JayM0826/PAOS/actions/runs/49325748013) passed boot and persistent-state checks on x86_64 and ARM64. This Windows host has no Cargo toolchain. The consistency check is not a cryptographic integrity proof; CTS-049 remains incomplete.

## WP-042 快照格式/源版本一致性自审，2026-12-14

此前快照读取会接受把 pilot-3 数据库改标为 `pilot-snapshot-1` 的情况，从而绕过格式 2 必须核验生命周期日志的检查。现要求格式 2 对应源库 `pilot-3`，格式 1 不得对应 `pilot-3`；没有源版本元数据的旧格式 1 兼容路径仍保留。回归用例覆盖拒绝降级标签和接受旧快照。代码/测试头部 `5f54494` 已在 x86_64 与 ARM64 通过 Rust/规范/原型 CI，包括 `cargo fmt`、工作区测试、构建、Clippy、迁移/回滚检查、Linux 安装包验证和真实 ext4 ENOSPC 夹具（[推送 #889](https://github.com/JayM0826/PAOS/actions/runs/49325748002)、[PR #890](https://github.com/JayM0826/PAOS/actions/runs/49325761737)）；新增的两个快照回归在两种架构均通过。PR QEMU [#418](https://github.com/JayM0826/PAOS/actions/runs/49325761973) 和推送 QEMU [#417](https://github.com/JayM0826/PAOS/actions/runs/49325748013) 均已在 x86_64 和 ARM64 通过启动与持久化核验。本 Windows 主机没有 Cargo 工具链。该一致性检查不构成密码学完整性证明；CTS-049 仍未完成。

## WP-042 deterministic snapshot/migration interleaving regression, 2026-12-14

Self-review closed the known regression gap in the snapshot migration fix. A new Core test opens a pilot-2 database for export, commits the pilot-2 to pilot-3 migration at a deterministic pre-`VACUUM INTO` boundary, then checks the actual exported copy is labeled `pilot-snapshot-2` / `pilot-3` and contains the lifecycle journal. The format-label finalizer is shared with the production export path. This Windows host has no Cargo toolchain, so no local Rust test result is claimed. Head `723a8b5` passed Rust/spec/pilot CI on x86_64 and ARM64 ([push #883](https://github.com/JayM0826/PAOS/actions/runs/49319064546), [PR #884](https://github.com/JayM0826/PAOS/actions/runs/49319079936)); the targeted regression passed, and the physical ext4 fixture passed. Dual-architecture QEMU also passed ([push #412](https://github.com/JayM0826/PAOS/actions/runs/49319064897), [PR #413](https://github.com/JayM0826/PAOS/actions/runs/49319079961)). The regression is not system CTS evidence, and CTS-049 remains incomplete.

## WP-042 快照/迁移确定性交错回归，2026-12-14

自审补上了快照迁移修复此前缺少的回归覆盖。新增 Core 测试先打开 pilot-2 数据库准备导出，再在确定的 `VACUUM INTO` 前切点提交 pilot-2 到 pilot-3 迁移，最后检查真实导出副本标记为 `pilot-snapshot-2` / `pilot-3`，且包含生命周期日志。生产导出也使用同一份格式标记逻辑。本 Windows 主机没有 Cargo 工具链，因此不声称本地 Rust 测试通过。头部 `723a8b5` 已在 x86_64 与 ARM64 通过 Rust/规范/原型 CI（[推送 #883](https://github.com/JayM0826/PAOS/actions/runs/49319064546)、[PR #884](https://github.com/JayM0826/PAOS/actions/runs/49319079936)）；目标回归用例和真实 ext4 夹具均通过。双架构 QEMU 也已通过（[推送 #412](https://github.com/JayM0826/PAOS/actions/runs/49319064897)、[PR #413](https://github.com/JayM0826/PAOS/actions/runs/49319079961)）。该回归不等于系统 CTS 证据；CTS-049 仍未完成。

## WP-012 fail-closed regression and lifecycle stack sync, 2026-12-14

The open lifecycle-journal PR #125 now includes the latest approved ext4 review and its deterministic Linux regression through merge commit `69ee1cb`. The regression confirms that `path_exists` returns false only for ENOENT and propagates ENOTDIR from a sidecar lookup beneath a regular file. The code/test head `2bd2099` passed PR Rust/spec/pilot CI [#872](https://github.com/JayM0826/PAOS/actions/runs/49309473514), dual-architecture QEMU [#405](https://github.com/JayM0826/PAOS/actions/runs/49309473581), push CI [#871](https://github.com/JayM0826/PAOS/actions/runs/49309458115), and push QEMU [#404](https://github.com/JayM0826/PAOS/actions/runs/49309457527). Synchronized PR #125 head `69ee1cb` passed PR Rust/spec/pilot CI [#876](https://github.com/JayM0826/PAOS/actions/runs/49311997471), dual-architecture QEMU [#408](https://github.com/JayM0826/PAOS/actions/runs/49311997268), push CI [#875](https://github.com/JayM0826/PAOS/actions/runs/49311987368), and push QEMU [#407](https://github.com/JayM0826/PAOS/actions/runs/49311987349). Local diff, bilingual and layout checks passed. Both PRs remain open and unmerged. All canonical system CTS remain `not_run`; CTS-049, REQ-045 and physical power-loss qualification are incomplete.

## WP-012 fail-closed 回归与生命周期分支同步，2026-12-14

开放中的生命周期日志 PR #125 现通过合并提交 `69ee1cb` 纳入获批的最新 ext4 复审及确定性 Linux 回归。该回归确认 `path_exists` 只有遇到 ENOENT 才返回 false；对普通文件子路径的 sidecar 查询产生 ENOTDIR 时继续传播错误。代码/测试头部 `2bd2099` 已通过 PR Rust/规范/原型 CI [#872](https://github.com/JayM0826/PAOS/actions/runs/49309473514)、双架构 QEMU [#405](https://github.com/JayM0826/PAOS/actions/runs/49309473581)、推送 CI [#871](https://github.com/JayM0826/PAOS/actions/runs/49309458115) 和推送 QEMU [#404](https://github.com/JayM0826/PAOS/actions/runs/49309457527)。同步后的 PR #125 头部 `69ee1cb` 已通过 PR Rust/规范/原型 CI [#876](https://github.com/JayM0826/PAOS/actions/runs/49311997471)、双架构 QEMU [#408](https://github.com/JayM0826/PAOS/actions/runs/49311997268)、推送 CI [#875](https://github.com/JayM0826/PAOS/actions/runs/49311987368) 和推送 QEMU [#407](https://github.com/JayM0826/PAOS/actions/runs/49311987349)。本地 diff、双语与布局检查通过。两个 PR 仍开放、未合并。规范系统 CTS 仍全部为 `not_run`；CTS-049、REQ-045 和实物断电资格验证仍未完成。

## WP-012 approved ext4 fix and lifecycle stack sync, 2026-12-14

The lifecycle-journal branch now includes the latest approved ext4 code and bilingual implementation note through merge commit `fe080b7`, preserving the WP-042 staged-snapshot format fix. Self-review retains the recovery rule that an unproven sidecar repair remains read-only and the fail-closed rule that only `ENOENT` means a missing marker. PR #125 remains open and stacked on PR #124. Current head passed PR Rust/spec/pilot CI [#868](https://github.com/JayM0826/PAOS/actions/runs/49304052029), PR dual-architecture QEMU [#402](https://github.com/JayM0826/PAOS/actions/runs/49304052150), push CI [#867](https://github.com/JayM0826/PAOS/actions/runs/49304038315) and push QEMU [#401](https://github.com/JayM0826/PAOS/actions/runs/49304038437). Local diff, bilingual and layout checks passed. No focused filesystem-error regression was added; all 89 canonical CTS remain `not_run`, and CTS-049/REQ-045 plus physical power-loss qualification remain incomplete.

## WP-012 获批 ext4 修复及生命周期分支同步，2026-12-14

生命周期日志分支现通过合并提交 `fe080b7` 纳入获批的最新 ext4 代码和双语实现说明，并保留 WP-042 从暂存副本确定快照格式的修复。自审确认：无法证明旁路标记修复成功时继续保持只读；只有 `ENOENT` 才表示标记缺失，其余查询错误均关闭写入准入。PR #125 仍开放并堆叠于 PR #124。当前头部已通过 PR Rust/规范/原型 CI [#868](https://github.com/JayM0826/PAOS/actions/runs/49304052029)、PR 双架构 QEMU [#402](https://github.com/JayM0826/PAOS/actions/runs/49304052150)、推送 CI [#867](https://github.com/JayM0826/PAOS/actions/runs/49304038315) 和推送 QEMU [#401](https://github.com/JayM0826/PAOS/actions/runs/49304038437)。本地 diff、双语及布局检查通过。本次没有增加专门覆盖文件系统错误的回归；89 项规范 CTS 仍为 `not_run`，CTS-049/REQ-045 和实物断电资格验证仍未完成。

## WP-012 committed-recovery marker metadata review, 2026-12-14

Self-review found that startup repair checked the degraded latch but could atomically replace an unsafe `.paos-storage` filesystem object after finding a valid committed recovery receipt and reserve. Startup repair now proceeds only when the storage marker is missing or is a service-owned, single-link regular file with mode `0600` on the database device. Malformed contents with safe metadata can still be repaired from the receipt; unsafe marker metadata remains read-only until operator inspection/removal and explicit recovery. The physical ext4 fixture verifies that startup and explicit recovery leave an unsafe marker untouched and deny writes, then confirms recovery after operator removal. Code/test head `e8594b1` passed Rust/spec/pilot CI on x86_64 and ARM64, including the physical ext4 fixture ([push #897](https://github.com/JayM0826/PAOS/actions/runs/49331465497), [PR #898](https://github.com/JayM0826/PAOS/actions/runs/49331480362)); dual-architecture QEMU passed ([push #424](https://github.com/JayM0826/PAOS/actions/runs/49331465491), [PR #425](https://github.com/JayM0826/PAOS/actions/runs/49331480303)). This Windows host has no Cargo toolchain; local bilingual/layout/spec/pilot checks passed. This is not physical power-loss or CTS-049 qualification.

## WP-012 已提交恢复回执与标记属性自审，2026-12-14

自审发现：启动修复在找到有效恢复回执和预留文件后，只检查了降级锁存，却可能原子替换属性不安全的 `.paos-storage` 文件对象。现仅在存储标记缺失，或它是后台账户持有、单硬链接、权限为 `0600` 且与数据库同设备的普通文件时，才允许启动修复。元数据安全但内容损坏的标记仍可凭回执修复；标记对象属性不安全则保持只读，等待操作者检查/移除并显式恢复。真实 ext4 夹具确认启动修复和显式恢复都不改动异常标记、拒绝写入，并在操作者移除标记后确认恢复成功。代码/测试头部 `e8594b1` 已在 x86_64 和 ARM64 通过 Rust/规范/原型 CI，包含真实 ext4 夹具（[推送 #897](https://github.com/JayM0826/PAOS/actions/runs/49331465497)、[PR #898](https://github.com/JayM0826/PAOS/actions/runs/49331480362)）；双架构 QEMU 也通过（[推送 #424](https://github.com/JayM0826/PAOS/actions/runs/49331465491)、[PR #425](https://github.com/JayM0826/PAOS/actions/runs/49331480303)）。本 Windows 主机没有 Cargo 工具链；本地双语/布局/规范/原型检查通过。这不是实物断电或 CTS-049 资格验证。

## WP-012 committed-recovery cleanup failure review, 2026-12-14

Independent read-only review found that `Core::open_protected` propagated errors from opportunistic sidecar repair after a recovery receipt had committed, instead of returning the documented read-only Core. It also found that opening the optional connection used to persist the database degraded latch could itself prevent that diagnostic path from succeeding. The open path now treats any unproven receipt/marker repair as unhealthy, makes the database latch best-effort, and still opens SQLite read-only so this Core instance denies writes. A second review found that `path_exists` collapsed every `lstat` error into “absent”; all sidecar lookups now distinguish `ENOENT` from other errors, so an uninspectable degraded marker cannot admit a writer. Non-`ENOENT` lookup errors fail the protected health check before read-only Core/status output, but do not admit writes. Direct `storage-status` and read-only CLI methods do not run recovery repair. A dedicated Linux unit regression now checks that a missing path returns false while `ENOTDIR` propagates as `UNSUPPORTED`. Current code/test head `2bd2099` passed Rust/spec/pilot CI [#872](https://github.com/JayM0826/PAOS/actions/runs/49309473514), dual-architecture QEMU [#405](https://github.com/JayM0826/PAOS/actions/runs/49309473581), push CI [#871](https://github.com/JayM0826/PAOS/actions/runs/49309458115), and push QEMU [#404](https://github.com/JayM0826/PAOS/actions/runs/49309457527). Local diff, bilingual and layout checks passed; this Windows host has no Cargo toolchain. CTS-049 remains incomplete.

## WP-012 恢复提交后清理失败自审，2026-12-14

独立只读复审发现，恢复回执提交后，`Core::open_protected` 若在尽力修复旁路标记时遇到错误，会直接返回错误，而不是按设计返回只读 Core；用于尽力持久化数据库降级锁存的可写连接本身也可能阻断诊断路径。现改为：无法证明回执/标记修复完成时维持未确认健康状态；数据库降级锁存尽力写入；仍尝试以只读方式打开 SQLite，使此 Core 实例拒绝写入。第二轮复审发现 `path_exists` 会把全部 `lstat` 错误折叠成“不存在”；现改为区分 `ENOENT` 与其他错误，降级锁存无法检查时关闭写入。非 `ENOENT` 查询错误会使受保护健康检查在返回只读 Core/状态前失败，但不会准入写入者。`storage-status` 和只读 CLI 方法不执行恢复修复。现增加 Linux 单元回归：缺失路径返回 false，而 `ENOTDIR` 错误继续传播为 `UNSUPPORTED`。代码/测试头部 `2bd2099` 已通过 Rust/规范/原型 CI [#872](https://github.com/JayM0826/PAOS/actions/runs/49309473514)、双架构 QEMU [#405](https://github.com/JayM0826/PAOS/actions/runs/49309473581)、推送 CI [#871](https://github.com/JayM0826/PAOS/actions/runs/49309458115) 和推送 QEMU [#404](https://github.com/JayM0826/PAOS/actions/runs/49309457527)。本地 diff、双语和布局检查通过；此 Windows 主机没有 Cargo 工具链。CTS-049 仍未完成。

## WP-012 stacked lifecycle branch synchronization, 2026-12-14

The open lifecycle-journal PR #125 was based on an earlier ext4 implementation revision. Its branch now includes the latest reviewed ext4 head `3e34f61` through synchronization commit `38b0198`, so the PR stack has one coherent parent. Rust/spec/pilot CI [#847](https://github.com/JayM0826/PAOS/actions/runs/49281319791), push CI [#846](https://github.com/JayM0826/PAOS/actions/runs/49281307345), and dual-architecture QEMU [#387](https://github.com/JayM0826/PAOS/actions/runs/49281319781) plus push QEMU [#386](https://github.com/JayM0826/PAOS/actions/runs/49281307331) all passed. The bilingual roadmap now records the current PR heads and evidence instead of stale pre-sync revisions. No lifecycle policy or runtime behavior changed; REQ-045 decisions and CTS-049 remain open.

## WP-012 堆叠生命周期分支同步，2026-12-14

开放中的生命周期日志 PR #125 原先基于较早的 ext4 实现版本。现通过同步提交 `38b0198` 将最新评审中的 ext4 头部 `3e34f61` 纳入，使两项 PR 使用一致的父分支。Rust/规范/原型 CI [#847](https://github.com/JayM0826/PAOS/actions/runs/49281319791)、推送 CI [#846](https://github.com/JayM0826/PAOS/actions/runs/49281307345)、双架构 QEMU [#387](https://github.com/JayM0826/PAOS/actions/runs/49281319781) 与推送 QEMU [#386](https://github.com/JayM0826/PAOS/actions/runs/49281307331) 均已通过。双语路线图已改为记录当前 PR 与验证证据，不再沿用同步前的旧版本。未改变生命周期策略或运行时行为；REQ-045 决策和 CTS-049 仍待完成。

## WP-042 snapshot migration race review, 2026-12-14

Independent review found that snapshot export read the source database version before `VACUUM INTO`. If a pilot-2 to pilot-3 migration committed between those operations, the staged copy could contain pilot-3 data while being labeled as a pilot-snapshot-1 export from pilot-2. The exporter now reads the version from the staged copy and derives both snapshot labels from that same consistent database image. The bilingual snapshot guide records this invariant. Code commit `534d59b` was followed by documentation/roadmap sync `16410da`; this current head passed PR Rust/spec/pilot CI [#856](https://github.com/JayM0826/PAOS/actions/runs/49295083751), dual-architecture QEMU [#391](https://github.com/JayM0826/PAOS/actions/runs/49295083828) and push CI [#855](https://github.com/JayM0826/PAOS/actions/runs/49295074154). Local diff, bilingual and layout checks passed. No dedicated interleaving regression was added for this fix, so the existing CI results do not claim to deterministically reproduce the migration race. All 89 canonical system CTS remain `not_run`; CTS-049 is incomplete.

## WP-042 快照迁移竞态自审，2026-12-14

独立复审发现：快照导出在 `VACUUM INTO` 之前读取源库版本；若 pilot-2 到 pilot-3 的迁移在这两步之间提交，暂存副本可能已包含 pilot-3 数据，却被标成来自 pilot-2 的 pilot-snapshot-1。现改为从暂存副本读取版本，并由同一份一致数据库镜像确定源库和快照格式。双语快照指南已记录该不变量。代码提交 `534d59b` 后又有文档/路线图同步提交 `16410da`；当前头部已通过 PR Rust/规范/原型 CI [#856](https://github.com/JayM0826/PAOS/actions/runs/49295083751)、双架构 QEMU [#391](https://github.com/JayM0826/PAOS/actions/runs/49295083828) 和推送 CI [#855](https://github.com/JayM0826/PAOS/actions/runs/49295074154)。本地 diff、双语和布局检查通过。本次修复没有增加专门控制迁移/快照交错的回归用例，因此现有 CI 通过不代表可确定复现该竞态。89 项规范系统 CTS 仍全部为 `not_run`；CTS-049 尚未完成。
## WP-012 protected active-transaction SQLITE_FULL regression, 2026-12-14

Independent review found that an active `SQLITE_FULL` transaction had only been observed in the standalone in-memory case; the protected ext4 path covered SQLite's automatic full-transaction rollback. The disposable ext4 fixture now opens a second protected pilot, applies a SQLite page ceiling, and forces `SQLITE_FULL` while the invocation transaction is still active. It checks that transaction drop rolls back before the admission guard releases the reserve and persists degraded state, that invocation/quota state remains unchanged, and that later writes are denied. This complements, but does not replace, the separate physical ext4 ENOSPC case. Head `214f600` passed PR Rust/spec/pilot CI [#843](https://github.com/JayM0826/PAOS/actions/runs/49278034863), push CI [#842](https://github.com/JayM0826/PAOS/actions/runs/49278027205) and QEMU [#384](https://github.com/JayM0826/PAOS/actions/runs/49278034990); the physical ext4 fixture ran on x86_64 and QEMU passed on x86_64 and ARM64. CTS-049 remains incomplete.

## WP-012 受保护 Core 活动事务 SQLITE_FULL 回归，2026-12-14

独立复核发现，活动事务中的 `SQLITE_FULL` 此前只在独立内存用例中观察；受保护 ext4 路径覆盖的是 SQLite 自动回滚整笔事务的情况。现为一次性 ext4 夹具增加第二个受保护原型数据库，设置 SQLite 页数上限，并在调用事务仍活动时触发 `SQLITE_FULL`。用例核对事务对象先回滚，随后准入锁才释放预留并持久化降级状态；调用/配额状态不变，后续写入被拒绝。此测试补充而不替代真实 ext4 ENOSPC 用例。当前头部 `214f600` 已通过 PR Rust/规范/原型 CI [#843](https://github.com/JayM0826/PAOS/actions/runs/49278034863)、推送 CI [#842](https://github.com/JayM0826/PAOS/actions/runs/49278027205) 和 QEMU [#384](https://github.com/JayM0826/PAOS/actions/runs/49278034990)；真实 ext4 夹具在 x86_64 运行，QEMU 在 x86_64 与 ARM64 通过。CTS-049 仍未完成。

## WP-012 interrupted-initialization diagnostics / WP-012 中断初始化诊断说明，2026-12-14

Independent review confirmed that an interrupted pre-profile initialization returns `UNAVAILABLE` from `storage-status` because the protected profile transaction has not committed. This is the documented retryable state: stop all legacy writers and rerun `storage-init` with the same explicit reserve size. The bilingual operator notes now state this directly; no runtime behavior changed. The initialization crash fixture already verifies that same-size retry succeeds. CTS-049 remains incomplete.

独立复审确认：配置事务提交前若初始化中断，`storage-status` 会因尚无受保护配置而返回 `UNAVAILABLE`。这是文档规定的可重试状态：停止所有旧写入进程，再用相同的明确预留容量重跑 `storage-init`。双语运维说明现已直述该行为；运行时代码未改变。现有初始化崩溃夹具已验证相同容量重试成功。CTS-049 仍未完成。

## WP-012 ext4 reserve-release power-cut evidence, 2026-12-14

The approved first ext4 slice now has a second QEMU crash case. A test-only SQLite trigger attempts a real 32 MiB write during an invocation after earlier transaction updates, with a 64 MiB ext4 guest disk held near full. The probe cuts the guest after the reserve file has been removed and its parent directory synced, but before the degraded marker or database audit is persisted. On reboot, the recovery probe verifies the queue and prior receipt, checks that the trigger table has no partial row and no idempotency binding exists, records degraded state, restores the reserve with a stable recovery ID, then retries and replays the same invocation once. This tests an abrupt virtual-machine stop at the reserve-release boundary; it is not physical power-loss qualification. Current head `b6a3ed5` passed [PR Rust/spec/pilot CI #806](https://github.com/JayM0826/PAOS/actions/runs/49255439795) and [PR QEMU #371](https://github.com/JayM0826/PAOS/actions/runs/49255439898) on x86_64 and ARM64. Local spec, pilot oracle, layout, bilingual, shell syntax and diff checks also passed. All 89 canonical system CTS remain `not_run`; CTS-049 remains incomplete.

## WP-012 ext4 预留释放断电证据，2026-12-14

已批准的 ext4 首版现新增第二个 QEMU 崩溃场景。仅用于测试的 SQLite 触发器会在调用事务已完成前序更新后，尝试真实写入 32 MiB 数据；64 MiB ext4 虚拟磁盘保持接近写满。探针精确停在预留文件删除且父目录同步之后、降级标记和数据库审计落盘之前。重启后，恢复探针核对队列与先前回执，确认触发器表没有部分数据、幂等绑定不存在，记录降级状态，以稳定恢复 ID 重建预留，再用同一请求重试并重放一次。此处验证的是预留释放边界的虚拟机突然停止，不构成实物断电认证。当前头部 `b6a3ed5` 已在 x86_64 与 ARM64 通过 [PR Rust/规范/原型 CI #806](https://github.com/JayM0826/PAOS/actions/runs/49255439795) 和 [PR QEMU #371](https://github.com/JayM0826/PAOS/actions/runs/49255439898)。本地规范、原型 oracle、布局、双语、shell 语法和 diff 检查也已通过。89 项规范系统 CTS 仍全部为 `not_run`；CTS-049 仍未完成。

## WP-012 ext4 initialization and FIFO self-review, 2026-12-14

Self-review of the approved ext4 pilot found that `Store::open` could hang while reading the SQLite application ID if the database path was replaced by a FIFO. The read now uses `O_NONBLOCK` and verifies the opened descriptor; the physical ext4 fixture has a five-second-bounded child regression. Added crash cuts after syncing the initialization marker, after the profile transaction, and after the recovery ready marker. The protected SQLite application ID now commits with the profile metadata and is restored in receipt-based recovery, preventing an interrupted initialization from being reopened as an unprotected legacy database. The ext4 fixture also retries the pre-transaction initialization cut, recovers the post-transaction cut with a stable ID, checks receipt replay, and repairs a crash after the ready marker. Runtime commit `c07f147` passed [Rust/spec/pilot CI #783](https://github.com/JayM0826/PAOS/actions/runs/49212720774) on x86_64 and ARM64, including the physical ext4 ENOSPC fixture on x86_64; [QEMU #354](https://github.com/JayM0826/PAOS/actions/runs/49212720762) passed on both architectures. The following documentation-only commit records these results. The first CI attempt caught formatting only; those rustfmt changes are in `c07f147`. This remains a first local reserve slice, not complete ext4 qualification or CTS-049. See [PR #124](https://github.com/JayM0826/PAOS/pull/124) and [WP-012 implementation notes](docs/WP-012-EXT4-RESERVE-IMPLEMENTATION.md).

## WP-012 ext4 初始化与 FIFO 自审，2026-12-14

对已批准的 ext4 原型进行自审时发现：如果数据库路径被替换为 FIFO，`Store::open` 读取 SQLite application ID 时可能一直阻塞。现改用 `O_NONBLOCK` 并核验打开后的文件描述符；真实 ext4 夹具新增五秒限时子进程回归。新增初始化标记同步后、配置事务提交后、恢复 ready 标记后的崩溃切点。受保护 SQLite application ID 现与配置元数据同事务提交，并在基于回执的恢复中补齐，避免初始化中断后数据库被重新识别为未保护旧库。ext4 夹具还覆盖事务前初始化重试、事务后使用稳定 ID 恢复、回执重放，以及 ready 标记之后崩溃的修复。运行时代码提交 `c07f147` 已在 x86_64 与 ARM64 通过 [Rust/规范/原型 CI #783](https://github.com/JayM0826/PAOS/actions/runs/49212720774)，包含 x86_64 真实 ext4 ENOSPC 夹具；[QEMU #354](https://github.com/JayM0826/PAOS/actions/runs/49212720762) 也已在两种架构通过；随后仅文档更新的提交记录了这些结果。首轮 CI 只发现格式问题，已在提交 `c07f147` 修正。该工作仍只是本地预留机制的首个切片，不代表 ext4 完整验收或 CTS-049 完成。详见 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 和 [WP-012 实现说明](docs/WP-012-EXT4-RESERVE-IMPLEMENTATION.md)。

## WP-012 malformed ext4 sidecar recovery regression, 2026-12-13

Self-review of [PR #124](https://github.com/JayM0826/PAOS/pull/124) found that malformed or unsafe sidecars must remain diagnosable as degraded read-only storage, while never admitting a writer. The Linux ext4 fixture corrupts the storage marker with invalid UTF-8, verifies read-only status and blocked writes, and exercises stable-ID recovery. It removes the reserve before opening Core so a prior durable recovery receipt cannot hide the degraded-startup path through safe automatic marker repair. A second case makes the reserve mode unsafe, verifies writes remain blocked and recovery refuses to replace it, then removes it as an explicit operator action and recovers. A further review found that opening a FIFO marker could block before file-type validation; marker reads now use `O_NONBLOCK`, and a time-bounded child regression verifies that status returns degraded instead of hanging. Independent code review found malformed recovery receipts could be replayed as success; strict deserialization now checks all bindings and rejects unknown or duplicate fields, with ext4 regressions for each case. Current-head GitHub [CI #679](https://github.com/JayM0826/PAOS/actions/runs/49170075627) passed formatting, workspace tests/build/Clippy, migration and Linux package checks on x86_64 and ARM64, spec/oracle checks, and the physical ext4 fixture on x86_64. That fixture recorded 4 MiB free before the 32 MiB failed audit write, a 128 KiB reserve, zero measured free-space delta for the bounded recovery transaction, and 1 MiB required headroom. Current-head [QEMU #286](https://github.com/JayM0826/PAOS/actions/runs/49170075624) passed on both architectures. This Windows host has no Rust toolchain, so Rust evidence comes from CI. These are regression and pilot results, not complete storage or system qualification; all 89 canonical CTS remain `not_run`, and CTS-049 is incomplete.

The latest self-review closed two more gaps: unsafe degraded-latch metadata now preserves read-only startup, while automatic receipt repair skips unsafe latches and explicit recovery refuses to replace them; protected SQLite opens now use the same canonical path as storage validation/locking, while ordinary in-memory URI paths retain their semantics. The physical ext4 fixture and current Rust/spec/pilot CI [#699](https://github.com/JayM0826/PAOS/actions/runs/49177879870) passed formatting, workspace tests/build/Clippy, migration, x86_64/ARM64 package checks and spec/pilot oracles. Runtime commit `9caf0af` passed QEMU [#302](https://github.com/JayM0826/PAOS/actions/runs/49177879903) on both architectures; documentation-only head CI [#703](https://github.com/JayM0826/PAOS/actions/runs/49178331902) also passed, and QEMU [#305](https://github.com/JayM0826/PAOS/actions/runs/49178331783) later passed on x86_64 and ARM64. All 89 canonical CTS remain `not_run`; CTS-049 remains incomplete.

## WP-012 损坏 ext4 sidecar 恢复回归，2026-12-13

对 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 的自审发现：损坏或不安全的 sidecar 必须能显示为“降级只读”，同时绝不允许写入。Linux ext4 夹具会用无效 UTF-8 破坏存储标记，检查只读状态和写入拒绝，并验证稳定 ID 恢复。测试在打开 Core 前先移除预留文件，避免已有的持久恢复回执触发安全的自动标记修复，从而掩盖降级启动路径。第二个用例把预留文件权限改为不安全状态，验证写入仍被阻止、恢复拒绝覆盖；随后由测试中的操作者显式移除该文件再恢复。进一步自审发现，FIFO 标记会在文件类型核验前阻塞打开；现已用 `O_NONBLOCK` 读取标记，并增加有时限的子进程回归，验证状态查询不会挂起而会返回降级。独立代码审查发现损坏恢复回执可能被错误重放；现在采用严格反序列化核验全部绑定，并拒绝未知字段和重复键，ext4 夹具覆盖相应回归。当前头部 GitHub [CI #679](https://github.com/JayM0826/PAOS/actions/runs/49170075627) 已通过 x86_64 与 ARM64 的格式、工作区测试/构建/Clippy、迁移和 Linux 安装包检查，以及规范/oracle 检查；x86_64 的真实 ext4 夹具也通过。该夹具记录了 32 MiB 审计失败写入前尚余 4 MiB、预留 128 KiB、恢复事务实测额外空间变化为 0、恢复要求余量 1 MiB。当前头部 [QEMU #286](https://github.com/JayM0826/PAOS/actions/runs/49170075624) 已在两个架构通过。当前 Windows 主机没有 Rust 工具链，因此 Rust 结果来自 CI。这些是回归和原型验证，不等于完整存储或系统认证；89 项规范 CTS 仍全部为 `not_run`，CTS-049 尚未完成。

最新自审又关闭了两处缺口：降级锁存权限异常时仍可只读启动；自动回执修复会跳过异常锁存，显式恢复拒绝覆盖它。受保护的 SQLite 数据库现统一使用与存储校验/加锁相同的规范路径，普通内存 URI 保留原语义。真实 ext4 夹具及当前 Rust/规范/原型 CI [#699](https://github.com/JayM0826/PAOS/actions/runs/49177879870) 已通过格式、工作区测试/构建/Clippy、迁移、x86_64/ARM64 安装包和规范/原型 oracle。运行时代码提交 `9caf0af` 的 x86_64 与 ARM64 QEMU [#302](https://github.com/JayM0826/PAOS/actions/runs/49177879903) 已通过；仅文档更新头部 CI [#703](https://github.com/JayM0826/PAOS/actions/runs/49178331902) 也已通过，QEMU [#305](https://github.com/JayM0826/PAOS/actions/runs/49178331783) 后续也在 x86_64 与 ARM64 通过。89 项规范 CTS 仍全部为 `not_run`，CTS-049 尚未完成。

## WP-012 ext4 reserve recovery after QEMU power cut, 2026-12-13

Added a reserve-enabled QEMU case alongside the existing reserve-disabled full-disk path. The guest enables `ext4-reserve-v1`, exhausts its ext4 data disk during a queued invocation, verifies `RESOURCE_EXHAUSTED` without charging quota or changing the queued run, and commits the degraded marker/audit. The host then hard-stops the VM; a second boot reopens the same disk, verifies degraded state and audit continuity, recovers with a stable ID, restores the reserve, replays the prior receipt, and completes/replays the queued call once. Rust/spec/pilot CI [#596](https://github.com/JayM0826/PAOS/actions/runs/49136619386) and QEMU boot/recovery CI [#253](https://github.com/JayM0826/PAOS/actions/runs/49136619408) passed; the new two-boot case ran on x86_64 and ARM64. Local Bash syntax, Python AST syntax and `git diff --check` passed; this Windows host cannot run the Linux QEMU guest. This is virtual power-cut evidence after the degraded marker/audit commit, not a cut inside the failing invocation/degradation sequence or physical power-loss qualification. It adds partial evidence for CTS-049/REQ-045 only; all 89 canonical CTS remain `not_run`, and CTS-049 is incomplete. See [PR #124](https://github.com/JayM0826/PAOS/pull/124) and the [QEMU test description](distribution/README.md).

## WP-012 ext4 预留在 QEMU 断电后的恢复，2026-12-13

在原有未启用预留的满盘 QEMU 用例旁，新增启用预留的场景。虚拟机启用 `ext4-reserve-v1`，在排队调用期间写满 ext4 数据盘，验证返回 `RESOURCE_EXHAUSTED`，且配额未扣减、任务仍排队，然后提交降级标记和审计。宿主强制停止虚拟机；第二次启动复用同一磁盘，核对降级状态和审计连续性，使用稳定恢复 ID 修复并恢复容量预留，重放原回执，再让排队调用只完成/重放一次。Rust/规范/原型 CI [#596](https://github.com/JayM0826/PAOS/actions/runs/49136619386) 与 QEMU 启动/恢复 CI [#253](https://github.com/JayM0826/PAOS/actions/runs/49136619408) 均通过；新增两次启动场景在 x86_64 和 ARM64 运行。当前 Windows 主机通过 Bash 语法、Python AST 语法和 `git diff --check`，无法运行 Linux QEMU 虚拟机。该证据覆盖降级标记/审计提交后的虚拟断电恢复，不代表失败调用/降级写入过程中的断电或实物断电；它只为 CTS-049/REQ-045 补充部分证据。89 项规范 CTS 仍全部为 `not_run`，CTS-049 未完成。详见 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 和 [QEMU 测试说明](distribution/README.md)。

## WP-012 ext4 independent self-review follow-up, 2026-12-13

Independent contract and storage reviews found gaps in database/ext4 device binding, initialization revalidation under the stable lock, recovery writes before reserve restoration, recovery replay headroom, changed-size recovery after a process stop, and stale profile data in a long-lived Core. The implementation now binds the database file to the verified ext4 device; rechecks initialization state after locking; keeps reserve restoration filesystem-only until headroom is verified; closes the replay headroom loophole; repairs a committed recovery from its durable receipt; and reloads the current profile under the write lock. The Linux physical fixture exercises each of these recovery cases, including a process stop after removing the final degraded marker. Pilot-1 migrations now explicitly require all old writers to be stopped; a daemon opened while degraded must restart after CLI recovery.

The ext4 implementation commit passed GitHub Actions formatting, workspace tests, build, Clippy, the physical ext4 fixture on Ubuntu x86_64, static spec/oracle checks, and QEMU startup/recovery on x86_64 and ARM64: [Rust/spec/pilot CI run #572](https://github.com/JayM0826/PAOS/actions/runs/49122152470) · [QEMU run #241](https://github.com/JayM0826/PAOS/actions/runs/49122152485). The fixture began with 4 MiB free before a 32 MiB audit write; its changed-size recovery probe reported a 128 KiB reserve, zero measured free-space delta for the bounded recovery commit after reserve preallocation, and at least 1 MiB headroom. This Windows host has no Cargo/Rust toolchain, so Rust evidence for this revision comes from CI; the local spec/oracle/layout/bilingual scripts and `git diff --check` passed. These results cover a disposable ext4 fixture and bounded process aborts, not sudden physical power loss or every ext4 mount configuration. All 89 canonical CTS remain `not_run`, and CTS-049 is incomplete. See [PR #124, open for review](https://github.com/JayM0826/PAOS/pull/124), [the bilingual implementation note](docs/WP-012-EXT4-RESERVE-IMPLEMENTATION.md), and the approved [WP-012 design](https://github.com/JayM0826/PAOS/pull/83).

## WP-012 Linux ext4 reserve implementation candidate, 2026-12-13

The first opt-in implementation candidate adds an ext4-only reserve profile, stable writer lock, degraded-state marker/audit, explicit recovery IDs, and a physical ext4 test with process-abort cuts around reserve release and recovery commit. It advances the pilot schema to `pilot-2`, so older writers reject the updated database. Windows checks pass: pinned Rust 1.100.1 formatting, all workspace tests (51 passed, 2 ignored), Clippy with warnings denied, plus spec/oracle/layout/bilingual checks. Linux CI run [#566](https://github.com/JayM0826/PAOS/actions/runs/49117918046) passed on x86_64 and ARM64, including the real ext4 loop-device fixture. It observed a 64 KiB reserve, 24 KiB recovery-transaction growth, and at least 1 MiB recovery headroom. QEMU run [#236](https://github.com/JayM0826/PAOS/actions/runs/49117918175) passed on both architectures, including migration interruption/recovery, old-binary rejection, full-disk and invocation cuts; x86_64 also passed boot-slot recovery. These are bounded CI results, not evidence for every ext4 mount configuration or sudden physical power loss. All 89 canonical system CTS remain `not_run`; CTS-049 is not complete. See [PR #124](https://github.com/JayM0826/PAOS/pull/124), [the bilingual implementation note](docs/WP-012-EXT4-RESERVE-IMPLEMENTATION.md), and the approved [WP-012 design](https://github.com/JayM0826/PAOS/pull/83).

## WP-012 Linux ext4 预留实现候选，2026-12-13

首个可选实现候选加入仅限 ext4 的容量预留、稳定写入锁、降级标记与审计、显式恢复 ID，以及覆盖预留释放和恢复提交进程中止切点的真实 ext4 测试。数据库格式同时升级到 `pilot-2`，让旧版写入程序拒绝打开更新后的数据库。Windows 检查已通过：固定版 Rust 1.100.1 格式检查、整个工作区测试（51 项通过、2 项忽略）、禁止警告的 Clippy，以及规范/oracle/布局/双语检查。Linux CI [#566](https://github.com/JayM0826/PAOS/actions/runs/49117918046) 已在 x86_64 和 ARM64 通过，包含真实 ext4 loop 设备夹具；实测预留 64 KiB、恢复事务增长 24 KiB，恢复余量至少 1 MiB。QEMU [#236](https://github.com/JayM0826/PAOS/actions/runs/49117918175) 双架构通过，覆盖迁移中断/恢复、旧版拒绝访问、磁盘写满和调用中断；x86_64 还通过启动槽恢复。上述结论仅适用于已测 CI 场景，不代表覆盖所有 ext4 挂载配置或真实物理断电。89 项规范系统 CTS 仍全部为 `not_run`；CTS-049 尚未完成。详见[PR #124](https://github.com/JayM0826/PAOS/pull/124)、[双语实现说明](docs/WP-012-EXT4-RESERVE-IMPLEMENTATION.md)及已批准的 [WP-012 设计](https://github.com/JayM0826/PAOS/pull/83)。

## WP-012 physical ext4 ENOSPC baseline, 2026-12-13

[PR #118](https://github.com/JayM0826/PAOS/pull/118) adds an opt-in Linux integration probe on a disposable ext4 loop image. In [Linux pilot CI run 49096615129](https://github.com/JayM0826/PAOS/actions/runs/49096615129), the probe started the invocation with 4 MiB available, attempted a 32 MiB transactional audit write, observed `SQLITE_FULL` mapped to `RESOURCE_EXHAUSTED` with zero available bytes, and then verified rollback, unchanged status/audit, queued and unbound work, prior receipt replay, and one successful retry after releasing the filler file. This is evidence for the current SQLite rollback path only: no storage reserve, degraded mode, or power-loss policy was implemented. CTS-049 remains `not_run`.

## WP-002 three-method self-review, 2026-12-13

Self-reviews for capability.invoke, grant.issue, and grant.revoke are recorded in [PR #112](https://github.com/JayM0826/PAOS/pull/112), [PR #113](https://github.com/JayM0826/PAOS/pull/113), and [PR #114](https://github.com/JayM0826/PAOS/pull/114). They compare candidate authority, failure, retry, state, audit, and disclosure behavior with the English architecture. Self-review found that the candidate error tables do not yet define retryable for every condition; this remains a blocker before freezing the shared contract. The proposals and unresolved policy decisions are tracked in [issue #2](https://github.com/JayM0826/PAOS/issues/2). The daemon still permits only the approved mock invocation; grant issuance and revocation remain disabled. No runtime semantics changed. Previous documentation heads passed spec/pilot-oracle and Linux pilot CI on x86_64 and aarch64; see the review PRs for run links. Full-system CTS remain not_run (89 cases).

## WP-011 opt-in Linux two-account implementation, 2026-12-13

Implemented the default-off service/client account profile accepted in [ADR-024](spec/adr/ADR-024-separate-linux-accounts.md) and merged through [PR #115](https://github.com/JayM0826/PAOS/pull/115). The daemon checks the configured kernel peer UID before reading the handshake; the client pins the server UID; and the socket path requires a service-owned `02710` directory and verified `0620` socket. The same-account invocation remains the default. Disposable-account CI checks wrong-GID startup without database changes, incomplete options, preserved symlink/stale paths, wrong server UID/GID pins, database/WAL/SHM ownership and access, third-UID rejection before handshake, replay, revocation, and authorization recheck on an established session. GitHub Actions passed Rust/spec CI on x86_64 and ARM64 ([run 49090918304](https://github.com/JayM0826/PAOS/actions/runs/49090918304)) and QEMU boot/persistent-state checks on both architectures ([run 49090918287](https://github.com/JayM0826/PAOS/actions/runs/49090918287)). The service account and root remain trusted; this does not establish production isolation. This Windows host has no Rust toolchain. All 89 canonical system CTS and all 10 language-evaluation tasks remain `not_run`.

## WP-011 local message freshness and replay, 2026-12-13

ADR-025 now fixes the first Linux mock envelope window at 30 seconds old / 2 seconds future, inclusive, for both requests and responses. The daemon rejects stale/future requests before Core dispatch; the client treats stale/future responses as `UNAVAILABLE` so an unknown invocation can be retried with the same logical binding. Reconnect still relies on Core's durable idempotency and authorization recheck; transport message IDs are only unique within a session and no cross-session ledger was added. GitHub Actions passed Rust format, workspace tests, build, Clippy, migration/rollback, TypeScript and Linux bundle checks on Ubuntu 24.04 x86_64 and ARM64; spec/oracle, layout, bilingual and WP-002 structural checks passed ([CI](https://github.com/JayM0826/PAOS/actions/runs/49051370510)). New Linux regressions verified stale/future requests leave completion and quota unchanged, exact time-window boundaries, response freshness and the pre-dispatch clock-failure gate. The Windows host had no Cargo/WSL, so Rust evidence comes from CI. Pre-Core stale/future rejects are now logged as transport security events by follow-up [PR #111](https://github.com/JayM0826/PAOS/pull/111), not invocation-audit rows; REQ-034 remains partial. All 89 canonical CTS, including CTS-023, remain `not_run`. [ADR-025](spec/adr/ADR-025-local-message-freshness-and-replay.md) · [PR #110](https://github.com/JayM0826/PAOS/pull/110)

## WP-011 本地消息时效与重放，2026-12-13

ADR-025 已为首个 Linux 模拟配置确定消息时间窗口：请求与响应均接受早 30 秒至晚 2 秒的闭区间。后台在调用 Core 前拒绝过旧/超前请求；客户端将过旧/超前响应视为 `UNAVAILABLE`，以便使用相同逻辑绑定恢复未知调用。重连仍依靠 Core 持久幂等和当前授权复核；传输消息 ID 只要求单会话唯一，不增加跨会话账本。GitHub Actions 已在 Ubuntu 24.04 x86_64 与 ARM64 通过 Rust 格式、工作区测试、构建、Clippy、迁移/回滚、TypeScript 和 Linux 安装包检查；规范/oracle、布局、双语及 WP-002 结构校验通过（[CI](https://github.com/JayM0826/PAOS/actions/runs/49051370510)）。新增 Linux 回归验证了过旧/超前请求不改变完成数和配额、时效窗口边界、响应时效及派发前时钟失败门禁。当前 Windows 主机没有 Cargo/WSL，因此 Rust 证据来自 CI。Core 派发前的过旧/超前拒绝现在由后续 [PR #111](https://github.com/JayM0826/PAOS/pull/111) 作为传输安全事件记录，而非调用审计行；REQ-034 仍为部分覆盖。89 项规范 CTS（包括 CTS-023）仍全部为 `not_run`。[ADR-025](spec/adr/ADR-025-local-message-freshness-and-replay.md) · [PR #110](https://github.com/JayM0826/PAOS/pull/110)

## WP-011 transport rejection audit, 2026-12-13

The Linux mock now records authenticated, structurally valid stale/future requests as `transport.request.reject` before replying. The append-only audit entry uses Core-observed time, fixed actor/domain, the validated message ID, and `STALE`/`FUTURE`; it omits invocation fields and request content. Audit failure returns retryable `UNAVAILABLE` without dispatch. Linux regressions cover both classifications, unchanged invocation/quota state, persistence after daemon restart, visibility in the audit page/export, and injected audit-write failure. GitHub Actions passed Rust format, workspace tests, build, Clippy, migration/rollback, TypeScript and Linux bundle checks on Ubuntu 24.04 x86_64 and ARM64 ([CI](https://github.com/JayM0826/PAOS/actions/runs/49069426353)); QEMU boot/persistent-state checks passed on x86_64 and aarch64 ([QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/49069426117)). The audit file remains mutable by its owner and has no automatic retention. REQ-034 is partial, and all 89 canonical CTS remain `not_run`. [ADR-025](spec/adr/ADR-025-local-message-freshness-and-replay.md) · [PR #111](https://github.com/JayM0826/PAOS/pull/111)

## WP-011 传输拒绝审计，2026-12-13

Linux 模拟后台现在会在回复前，将已核验、结构有效但过旧/超前的请求记为 `transport.request.reject`。只追加审计记录使用 Core 读取的时间、固定主体/域、已验证消息 ID 及 `STALE`/`FUTURE` 结果，不包含调用字段或请求正文。审计失败时返回可重试 `UNAVAILABLE`，不派发请求。Linux 回归覆盖两类拒绝、调用/配额不变、后台重启后记录保留、审计分页/导出可见，以及注入审计写入失败。GitHub Actions 已在 Ubuntu 24.04 x86_64 与 ARM64 通过 Rust 格式、工作区测试、构建、Clippy、迁移/回滚、TypeScript 和 Linux 安装包检查（[CI](https://github.com/JayM0826/PAOS/actions/runs/49069426353)）；QEMU 在 x86_64 和 aarch64 的启动/状态持久化检查也已通过（[QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/49069426117)）。数据库属主仍可修改审计文件，且无自动保留策略。REQ-034 仍为部分覆盖，89 项规范 CTS 仍全部为 `not_run`。[ADR-025](spec/adr/ADR-025-local-message-freshness-and-replay.md) · [PR #111](https://github.com/JayM0826/PAOS/pull/111)

## WP-060 hosted runner provenance, 2026-12-12

The QEMU workflow now records the source commit, target/machine architecture, hosted runner OS/image identifiers, kernel, and versions for the host tools used to build and verify the ISO. The verifier checks the record, source and architecture consistency, and exact base-image/snapshot lock before accepting boot evidence. GitHub Actions passed the spec/oracle and Rust/pilot jobs on x86_64 and ARM64 and QEMU build/boot/persistent-state jobs on x86_64 and aarch64 ([Rust/pilot CI](https://github.com/JayM0826/PAOS/actions/runs/49005066580) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/49005066560)). git diff --check passed. This is per-run provenance, not a pin of the hosted runner image; all 89 canonical CTS remain not_run. [PR #107](https://github.com/JayM0826/PAOS/pull/107)

## WP-060 托管 runner 来源记录，2026-12-12

QEMU 工作流现在会记录源码提交、目标/机器架构、托管 runner 的操作系统/镜像标识、内核，以及构建和验证 ISO 所用宿主工具的版本。校验器会检查来源记录、源码与架构一致性，以及基础镜像/软件包快照锁，符合后才接受启动证据。GitHub Actions 的规范/试点校验与 Rust 任务已在 x86_64、ARM64 通过；QEMU 构建、启动和状态持久化任务已在 x86_64、aarch64 通过（[Rust/试点 CI](https://github.com/JayM0826/PAOS/actions/runs/49005066580) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/49005066560)）。git diff --check 通过。这是每次运行的环境来源记录，并未固定托管 runner 镜像；89 项规范 CTS 仍全部为 not_run。[PR #107](https://github.com/JayM0826/PAOS/pull/107)

## WP-060 pinned QEMU builder inputs, 2026-12-12

The QEMU container builder pins the multi-architecture Debian Trixie image by index digest and resolves packages from the fixed Debian snapshot 20261123T000000Z. CI records both lock inputs and the installed package versions. Snapshot downloads use HTTP because TLS certificate validation fails in the pinned builder; APT signature and package-hash verification remain enabled. GitHub Actions passed the Rust/pilot checks and the QEMU build/boot/persistent-state jobs on x86_64 and ARM64 ([Rust/pilot CI](https://github.com/JayM0826/PAOS/actions/runs/49002124694) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/49002125267)). git diff --check passed. The container inputs are pinned; the hosted runner image is still mutable. This is G6 build-input evidence, not a distributable image or full-system validation; all 89 canonical CTS remain not_run. [PR #106](https://github.com/JayM0826/PAOS/pull/106)

## WP-060 固定 QEMU 构建输入，2026-12-12

QEMU 容器构建器按多架构索引摘要固定 Debian Trixie 镜像，并从固定快照 20261123T000000Z 解析软件包。CI 同时记录锁定输入与已安装软件包版本。由于固定构建器中的 TLS 证书校验失败，快照改用 HTTP 下载；APT 签名和软件包哈希校验仍启用。GitHub Actions 的 Rust/试点检查，以及 x86_64、ARM64 的 QEMU 构建、启动和状态持久化任务均通过（[Rust/试点 CI](https://github.com/JayM0826/PAOS/actions/runs/49002124694) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/49002125267)）。git diff --check 通过。容器依赖已固定，托管 runner 镜像仍会变化。这是 G6 构建输入证据，不代表已有可分发镜像或完整系统验证；89 项规范 CTS 仍全部为 not_run。[PR #106](https://github.com/JayM0826/PAOS/pull/106)


## WP-011 local client error classification, 2026-12-12

The local operator client now classifies OS failures as `PERMISSION_DENIED`, `INVALID_ARGUMENT`, `RESOURCE_EXHAUSTED`, or `UNAVAILABLE` instead of treating every connection error as temporary unavailability. Retryability follows the selected class. A Linux-only unit regression covers these mappings. Windows x86_64 GNU / Rust 1.100.1 formatting and `git diff --check` passed; bilingual and layout checks passed. GitHub CI passed workspace tests, build, Clippy and package verification on x86_64 and ARM64; QEMU boot/persistent-state checks passed on both architectures ([Rust/pilot CI](https://github.com/JayM0826/PAOS/actions/runs/48982536222) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48982536297)). This adds partial REQ-007/009 error-semantics evidence only; all system CTS remain `not_run`.

## WP-011 structured local client failures, 2026-12-12

The Linux operator client now gives its local transport failures canonical `code`, `message`, `retryable`, and `correlation_id` fields. This covers an absent socket, an unverified peer, an incomplete handshake, a lost invocation reply, and an invalid protocol response. Retrying an uncertain invocation is explicitly tied to the same invocation ID and idempotency key. Two Linux process regressions cover a missing endpoint and a peer that closes before completing the handshake. On Windows x86_64 GNU / Rust 1.100.1, formatting, `git diff --check`, and bilingual/layout checks passed; Linux-only process tests were not run locally. GitHub CI passed workspace tests, build, Clippy, migration/rollback, TypeScript, and Linux bundle checks on x86_64 and ARM64; QEMU boot and persistent-state checks also passed on both architectures ([Rust/pilot CI](https://github.com/JayM0826/PAOS/actions/runs/48979960894) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48979960936)). This is partial REQ-009 / CTS-009 evidence only; all system CTS remain `not_run`.

## WP-011 Linux daemon startup guards, 2026-12-12

Two Linux process regressions cover the first daemon's fail-closed startup boundary: an existing non-socket file at the socket path remains byte-for-byte untouched, while a database with group/world permissions or a parent directory with exposed permissions is rejected before any socket is created. Windows formatting, `paos-local` unit tests, Clippy and `git diff --check` passed; the Linux-only process tests are not runnable on this Windows host. GitHub CI ran both new tests on Ubuntu x86_64 and ARM64; Rust, QEMU, spec and pilot-oracle checks passed. This hardens the local boundary in support of ADR-023 and is partial REQ-071 evidence only. It did not change the same-UID trust boundary or complete WP-011; the optional two-account mock profile was added later under [ADR-024](spec/adr/ADR-024-separate-linux-accounts.md) and [PR #115](https://github.com/JayM0826/PAOS/pull/115). All 89 canonical system CTS remain `not_run`. [PR #95](https://github.com/JayM0826/PAOS/pull/95) · [ADR-023](spec/adr/ADR-023-first-local-daemon.md)

## WP-001 fresh CLI lifecycle smoke, 2026-12-12

On main `84051dd`, I exercised the built CLI against a newly created local database on Windows x86_64 GNU with rustc 1.100.1. Discovery returned the mock temperature capability. An explicit grant allowed one invocation returning `simulated: true` and 25.3 °C; the same request replayed the stored receipt, and status remained at one completed invocation and one consumed call. Audit pages returned contiguous sequences 1–2 and 3–4. After revocation, another invocation returned `REVOKED` with exit code 1. This is a native Windows CLI smoke, not the Linux daemon suite or a completed CTS. All 89 canonical system CTS remain `not_run`.

## WP-001 workspace revalidation, 2026-12-12

At main commit `8828a4c`, native Windows GNU with rustc/cargo 1.100.1 passed `cargo fmt --all -- --check`, `cargo test --workspace --locked` (49 passed, 2 QEMU-only cases ignored), `cargo build --workspace --locked`, and workspace Clippy with warnings denied. The spec validator, independent Python/SQLite pilot oracle, layout verifier, and bilingual structure verifier also passed; they explicitly leave all 89 system CTS cases `not_run`. The same commit passed GitHub CI on x86_64 and ARM64, including the Rust test/build/Clippy jobs and Linux pilot bundle verification. This records a healthy starter-kit baseline, not completion of G0/G1 or the full system. [GitHub CI run](https://github.com/JayM0826/PAOS/actions/runs/48960103364)

## WP-011 idle-session shutdown, 2026-12-12

SIGINT/SIGTERM now closes accepted session sockets after stopping the listener, waking idle workers instead of making them race the same five-second timeout as the shutdown drain budget. A Linux process regression holds an authenticated session idle, sends SIGTERM, requires clean exit in under two seconds, and checks that the socket is removed. Formatting and all 11 `paos-local` unit tests passed on Windows; the Linux-only process suite is excluded there. GitHub CI passed the Linux daemon suite on x86_64 and ARM64, and the x86_64 log confirms `shutdown_closes_idle_sessions_before_the_read_timeout` passed. The spec/oracle and QEMU CI checks also passed. This does not change the same-UID trust boundary or grant rules and is lifecycle evidence only; WP-011 and all 89 system CTS remain incomplete. [PR #88](https://github.com/JayM0826/PAOS/pull/88) · [Linux Rust CI](https://github.com/JayM0826/PAOS/actions/runs/48957455191) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48957455171)

## WP-012 grant-administration denial audit, 2026-12-12

Core now commits audit outcomes for valid-ID grant issue/revoke denials, including duplicate issue (`CONFLICT`), revoking an absent grant (`NOT_FOUND`), and an inactive operator (`PERMISSION_DENIED`). A regression checks the exact events and confirms grant state is unchanged. On Windows, `cargo test -p paos-core --locked` passed 4 unit and 23 integration tests, with two QEMU-only cases ignored. `cargo test --workspace --locked` passed all active workspace suites (48 passed, 2 ignored). The Linux-only daemon process suite does not run on Windows; Linux CI remains the cross-platform check. Invalid input and storage failures can still prevent durable audit. This is partial REQ-034 evidence, not a completed system CTS.

## WP-012 complete local audit export, 2026-12-12

The CLI streams the complete demo-domain audit history as a versioned JSON document from one read-only SQLite snapshot. Streaming keeps memory use bounded by one event and does not write to the database. On Windows, `cargo test --workspace --locked` passed 48 active tests (2 QEMU-only cases ignored), workspace Clippy passed, and the specification, independent pilot oracle, layout and bilingual checks passed. GitHub CI passed the Rust suite, build, Clippy, pilot bundle and QEMU boot experiments on x86_64 and ARM64. Windows still cannot run the Linux-only daemon process integration tests. The export contains only pilot event fields; full REQ-034 access/retention controls and tamper-evident digests remain unimplemented. [PR #82](https://github.com/JayM0826/PAOS/pull/82) · [Rust/pilot CI](https://github.com/JayM0826/PAOS/actions/runs/48949987878) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48949988024)

## WP-012 audit export from validated snapshots, 2026-12-12

`audit-export` now reads either the active pilot database or a pilot snapshot after checking its version and SQLite integrity, and includes the source in its versioned JSON. The CLI regression compares the snapshot's three earlier events with the active database after revocation, which has four events. A damaged snapshot is rejected before any export bytes are written. On Windows, formatting, `cargo test --workspace --locked` (49 active tests passed, 2 QEMU-only tests ignored), build and workspace Clippy passed. Specification, independent pilot oracle, layout and bilingual static checks passed. Linux-only daemon process integration tests were not run on Windows. GitHub spec/oracle, Rust and QEMU boot checks passed on x86_64 and ARM64 ([spec/Rust CI](https://github.com/JayM0826/PAOS/actions/runs/48953208745), [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48953208756)); [PR #84](https://github.com/JayM0826/PAOS/pull/84) is merged. The 89 system CTS remain `not_run`. The export remains a local pilot format, not full REQ-034 access/retention controls or tamper evidence.

## WP-002 method review checklist, 2026-12-12

Expanded the bilingual review worksheet with five explicit decisions before freezing the shared method contract: canonical grant mapping, trusted consent evidence, the same-UID identity/storage assumption, time and retry rules, and per-method error mapping. This is review preparation only; the approved mock capability remains unchanged and grant administration stays disabled over the daemon. WP-002 verification tools pass structural checks; they do not test live identity, consent or authorization. Maintainer review remains open. [Review issue #2](https://github.com/JayM0826/PAOS/issues/2) · [Transport proposal](docs/WP-002-LOCAL-TRANSPORT-PROPOSAL.md)

## WP-030 foreground plan watcher, 2026-12-12

The operator-started `watch-due` command now checks saved plans on a bounded interval, dispatches due batches, and retries blocked plans on later passes. The Linux bundle verifier confirmed due-time enforcement, denial without a grant, a later retry after the operator supplied the grant, and safe continuation after restarting the watcher. The exact verifier passed on x86_64 and ARM64 in CI. This remains a foreground local pilot, not an installed operating-system service; the mock temperature capability is still its only operation. The 89 system CTS remain `not_run`. [PR #77](https://github.com/JayM0826/PAOS/pull/77) · [CI](https://github.com/JayM0826/PAOS/actions/runs/48930418679) · [QEMU](https://github.com/JayM0826/PAOS/actions/runs/48930418676)

## WP-042 task and run continuity before recovery

The local snapshot comparison now checks task ownership and the lifecycle of each previously recorded run. A regression using exported pilot snapshots detected a changed owner, a missing queued run, and a canceled run returned to the queue while the previously verified audit, grant, receipt and replay checks remained independent. A queued run completing between the two exports passed. This extends the read-only preflight for REQ-027 and REQ-019. [Commands and scope](docs/WP-042-LOCAL-SNAPSHOT.md)

## WP-061 interruption during inactive-slot staging

The x86_64 BIOS lab cuts power after the guest flushes the first MiB of the B initramfs to a temporary path. The verifier compares the on-disk prefix with the source, checks that no trial was armed, compares the PAOS data disk before and after the cut, and checks A's invocation, quota, revocation and audit after reboot. The existing failed and healthy trials load complete B bytes from the writable slot disk. This exercises one interruption point for CTS-035. [Change and CI evidence](https://github.com/JayM0826/PAOS/pull/56) · [Signed admission and forbidden-version review](https://github.com/JayM0826/PAOS/pull/57)

## WP-030 TypeScript client and two-way replacement

The Node.js client uses the existing native CLI in the same-account pilot. The download-bundle check exercises both Python → TypeScript → native and TypeScript → Python → native on separate databases. Each path checks a missing grant, bilingual receipt replay, exactly one quota charge and completion, complete audit history, and denial after persistent revocation. Clients are removed and the daemon restarted at each handoff. [Change and CI evidence](https://github.com/JayM0826/PAOS/pull/55). Independent Harness identities, managed runtime installation and isolation remain open. REQ-067 remains partially exercised.

## WP-030 offline Python client

The extracted Linux pilot bundle ran the Python client on x86_64 and ARM64. The test rejected an unsupported prompt locally and a missing grant in Core, then obtained the same simulated temperature receipt from English and Chinese prompts. It removed its deployed adapter, restarted the daemon and recovered the receipt with the native client. The total remained one completion and one quota charge. Revocation rejected the next call, and the audit retained all eight events. This exercises part of REQ-067 with the existing same-account operator boundary. [Linux bundle tests](https://github.com/JayM0826/PAOS/actions/runs/48720973585)

## WP-012 process interruption before SQLite commit

The Core regression forces SQLite to write uncommitted WAL frames and stops a child process in the SQLite commit callback. Reopening preserved the prior receipt, quota and audit events, and the interrupted run remained queued. Retrying committed it once, while subsequent replay used that receipt without charging quota again. The targeted test passed on Windows. This covers a local process interruption path of CTS-049. Guest-wide pre-commit power loss and interruptions under near-full storage remain separate tests.

## WP-061 healthy trial confirmation, 2026-12-11

After the failure and fallback sequence, a second B trial checked the original completed invocation, one quota charge, revocation and orderly daemon shutdown before writing its confirmation to the control disk. The next guest booted B with an empty one-time request. The control disk had the same SHA-256 before and after the default B boot, and the audit preserved every earlier event. The fixture uses distinct boot payloads built from the same pilot version. [Confirmation and reboot evidence](https://github.com/JayM0826/PAOS/actions/runs/48479432181)

## WP-061 one-time boot fallback, 2026-12-10

In x86_64 BIOS QEMU, GRUB booted A, consumed a one-time request for B and returned to A after B failed before mounting the pilot data. The state disk SHA-256 was unchanged across the failed boot. The last A boot retained the completed invocation, one quota charge and the original audit records. The already revoked grant returned `REVOKED` again. This covers boot fallback and preserved revocation in part of CTS-035. Signature verification, forbidden-version rejection, successful-slot promotion, interrupted update writes and data migration remain open. [Fallback logs and disk checksums](https://github.com/JayM0826/PAOS/actions/runs/48477514765)

## WP-060 QEMU boot lab, 2026-12-10

An ARM64 runner built two byte-identical 40,763,392-byte ARM64 ISOs. GRUB and Linux reported UEFI in both clean boots, and Linux reported `aarch64` in all four ARM64 boots. The UEFI reboot and direct-boot virtual power cut each recovered the original receipt, preserved one quota charge and denied a later request after revocation. The x86_64 BIOS, UEFI and power-cut checks passed in the same workflow. This extends partial CTS-038 and CTS-049 evidence to ARM64 QEMU. [Both architectures' logs and checksums](https://github.com/JayM0826/PAOS/actions/runs/48475718947)

One 22,243,328-byte x86_64 ISO booted twice with BIOS and twice with OVMF UEFI. The boot catalog lists both boot entries. GRUB reported the expected platform before Linux, and Linux independently confirmed firmware type. Each firmware path recovered its first receipt and retained one quota charge. The verifier also checked revocation, the audit sequence and the separate power-cut pair. The two builds had byte-identical EFI boot images, initramfs archives and full ISOs. This extends partial CTS-038 evidence. [BIOS and UEFI boot evidence](https://github.com/JayM0826/PAOS/actions/runs/48474117785)

Two locked builds in fresh Cargo output directories yielded identical PAOS executables. Two independent assembly directories then produced byte-identical initramfs and BIOS ISO files. The first ISO passed two BIOS boots and the recovery checks. The same run also passed the direct-boot virtual power-cut pair. The comparison fixed the source timestamp and used one resolved package set. [Rebuild checksums and serial logs](https://github.com/JayM0826/PAOS/actions/runs/48472539733)

The BIOS firmware booted the same 22,640,640-byte ISO twice from a virtual optical drive. The El Torito catalog reported a bootable BIOS entry, and both serial transcripts showed GRUB before the Linux boot ID. The first boot wrote the receipt to a separate ext4 disk and the second recovered it with one quota charge. The direct-boot virtual power-cut case passed in the same workflow. This adds bootable-media evidence to CTS-038. [BIOS ISO evidence](https://github.com/JayM0826/PAOS/actions/runs/48471242812)

On a fresh virtual disk, the guest returned the receipt and signaled that the daemon was still running with a nonempty SQLite WAL. The host sent SIGKILL to QEMU and checked exit status 137 before booting with the same disk. The verifier confirmed four distinct boot IDs across the clean and interrupted cases, identical receipt contents after replay, one quota charge, revocation and all six audit events. This is post-commit virtual interruption evidence for REQ-045 and part of CTS-049. Interruption before commit, near-full storage under interruption and physical power-loss testing are still open. [Virtual power-cut evidence](https://github.com/JayM0826/PAOS/actions/runs/48440037976)

QEMU 10.0.13 started two x86_64 guests with distinct Linux boot IDs using the Debian 6.12.121 cloud kernel and a BusyBox initramfs. The first boot wrote the simulated receipt to ext4 and shut down cleanly. The second boot used the same disk, recovered the identical receipt with the replay flag set, retained one completed invocation and one quota charge, and rejected the next call after revocation. The host verifier checked all six audit events. The workflow archived both serial logs and hashes for the kernel, initramfs and state disk. This is partial CTS-038 evidence for REQ-038 and REQ-039. G6 still requires a distributable image, update and rollback, abrupt power-loss recovery, ARM and security review. [Lab instructions](distribution/README.md) · [Verified run and artifact](https://github.com/JayM0826/PAOS/actions/runs/48438733830)

## Developer preview baseline, 2026-12-08

| Work | Observed result |
| --- | --- |
| WP-000 specification and localization | Four Python checks exited 0 on Windows with Python 3.11.7. The spec contains 35 chapters, 78 requirements and 89 planned system CTS. The independent executable oracle covered 21 policy vectors, SQLite constraints and 23 embedded SQL queries. |
| WP-001 Rust baseline | On `x86_64-pc-windows-gnu`, Rust/Cargo 1.100.1 and GCC 14.2.0 passed formatting, locked test and build, and Clippy with warnings denied. The checked-in toolchain and lockfile are used by Linux CI. |
| WP-001 dependency review | `rusqlite 0.41.1` and bundled `libsqlite3-sys 0.39.1` address the SQLite advisory found in the original resolution. OSV returned zero advisory matches for the 29 locked registry package versions on this date. [RustSec advisory](https://rustsec.org/advisories/RUSTSEC-2026-0459.html) |
| WP-010 PILOT-001 | 12 Rust tests passed, including 8 Core cases and a separate-process CLI case. A forced SQLite receipt-write failure rolled back the invocation, quota and audit writes. The same request succeeded after reopening the database and clearing the failure. |
| WP-010 CLI smoke | First and replay invocations each returned 25.3°C and the same run ID. Replay reported `replayed: true`. Quota exhaustion, a changed grant binding and replay after revocation exited 1 with `RESOURCE_EXHAUSTED`, `CONFLICT` and `REVOKED`. Final counters stayed at one call and one completed invocation. |
| WP-010 concurrent startup | The Windows GNU regression reproduced SQLITE_BUSY at the initial WAL mode change. With a bounded retry, both connections opened fresh SQLite files and shared the same persisted authorization and quota. |
| WP-012 local audit read | The Windows GNU CLI test reopened the database across commands and paged through grant, invocation, replay, revocation and denied events. Invalid bounds returned INVALID_ARGUMENT. |
| WP-011 first Linux daemon | The Linux integration tests exercised the actual client and private socket, kernel UID validation, invocation denial and authorized replay through the daemon. Local Windows ran 33 Core/codec/CLI tests. [Ubuntu run](https://github.com/JayM0826/PAOS/actions/runs/48203295589) · [Demo](docs/WP-011-LINUX-MOCK.md) |
| WP-012 local capability discovery | Windows GNU tests verified read-only discovery before grant issuance. Disabled records, inactive membership and mismatched provider or version are hidden. An invocation without a grant was denied. |
| WP-012 local revoke/replay and status | Windows GNU tests verified both controlled commit orders and a contended schedule, including persistent revocation and unchanged quota. Status is read-only and returns one snapshot during concurrent commits. |
| WP-012 recover a lost local reply | On Windows GNU, a read-only stdout handle reproduced a panic after SQLite had committed. The regression closes the stdout pipe reader before launch. The fixed subprocess returns `UNAVAILABLE`; reopening and retrying the same authorized invocation returns its receipt and leaves one quota charge and one completion. |
| WP-012 recover a lost revocation reply | The CLI test closes the stdout reader for the first revocation. A different process observes `REVOKED` before the original operator retries. The retry reports the revoked state and leaves one `grant.revoke` audit event. |
| WP-012 SQLite capacity failure | A page cap on a temporary file database produced `SQLITE_FULL` during invocation completion. Reopening preserved the earlier receipt and audit, with the interrupted run still queued and its key unbound. After removing the test fault, retry completed once. This exercises one local failure path of CTS-049. Host disk exhaustion and power loss remain untested. |
| WP-002 local methods | [Review draft](docs/WP-002-LOCAL-METHOD-REVIEW.md) for issuance, revocation and invocation. Seven proposed payload examples and 21 negative shapes passed schema validation. Both fictional invocation exchanges passed; eleven mismatched exchanges were rejected. The [Linux transport proposal](docs/WP-002-LOCAL-TRANSPORT-PROPOSAL.md) and authorization semantics were approved for the first mock transport only. The other method policies still await review. [Review issue](https://github.com/JayM0826/PAOS/issues/2) |

GitHub Actions on Ubuntu 24.04 passed both jobs for commit `795582e`, including all four Python checks and all four Cargo checks. [Verified Linux run](https://github.com/JayM0826/PAOS/actions/runs/48077457128) All 89 full-system CTS and all 10 language evaluations remain `not_run` in the canonical files. G0 and G1 remain in progress. The remaining roadmap includes independently isolated service/operator identities, component lifecycle and recovery, cross-kernel validation and a bootable image. [Actions](https://github.com/JayM0826/PAOS/actions) · [Roadmap](ROADMAP.md) · [Validation commands](VALIDATION.txt)

---

# PAOS 研发证据与后续工作

## 2026-12-13 WP-012 ext4 真实空间耗尽基线

[PR #118](https://github.com/JayM0826/PAOS/pull/118) 增加了显式启用的 Linux 集成验证，使用一次性 ext4 loop 镜像。在 [Linux pilot CI run 49096615129](https://github.com/JayM0826/PAOS/actions/runs/49096615129) 中，调用开始时文件系统剩余 4 MiB；审计事务尝试写入 32 MiB 数据，子进程观察到 `SQLITE_FULL` 映射为 `RESOURCE_EXHAUSTED`，当时可用空间为 0。随后验证了事务回滚、状态与审计不变、任务仍排队且未绑定、旧回执可重放，并在删除填充文件后成功重试一次。这只证明当前 SQLite 回滚路径；尚未实现存储预留、降级模式或断电恢复策略。CTS-049 仍为 `not_run`。

## 2026-12-13 WP-002 三个方法自评审

capability.invoke、grant.issue、grant.revoke 的自评审记录在 [PR #112](https://github.com/JayM0826/PAOS/pull/112)、[PR #113](https://github.com/JayM0826/PAOS/pull/113) 和 [PR #114](https://github.com/JayM0826/PAOS/pull/114)，对照英文架构梳理候选授权、失败、重试、状态、审计及信息披露规则。自审发现，候选错误表还没有为每种情况明确 retryable；冻结共享契约前必须解决这一问题。提案及待裁定的策略问题见 [issue #2](https://github.com/JayM0826/PAOS/issues/2)。后台仍只开放已批准的模拟调用，授权签发与撤销仍未开放。运行时语义没有变化。此前文档提交已通过 x86_64、aarch64 的规范/试点及 Linux 原型 CI；运行记录见相关评审 PR。完整系统 CTS 仍为 not_run（89 项）。

## 2026-12-13 WP-011 Linux 显式双账户实现

可选的后台/客户端分账户配置已按 [ADR-024](spec/adr/ADR-024-separate-linux-accounts.md) 实现并通过 [PR #115](https://github.com/JayM0826/PAOS/pull/115) 合入。后台在握手前核验内核对端 UID；客户端固定核验后台 UID；套接字目录/权限分别为后台属主 `02710` 和已核验的 `0620`。原单账户调用仍为默认方式。一次性跨账户 CI 覆盖错误 GID、账户参数、符号链接和陈旧套接字、后台 UID/GID 固定值、数据库/WAL/SHM 访问、第三 UID 拒绝、持久重放与撤权，也验证已建立会话撤权后重新检查授权。GitHub Actions 已在 x86_64 和 ARM64 通过 Rust/规范检查（[run 49090918304](https://github.com/JayM0826/PAOS/actions/runs/49090918304)），并通过两架构 QEMU 启动/状态持久化检查（[run 49090918287](https://github.com/JayM0826/PAOS/actions/runs/49090918287)）。后台账户与 root 仍在信任边界内；这不构成生产级隔离。本机 Windows 没有 Rust 工具链。89 项规范系统 CTS 和 10 项语言评估仍全部为 `not_run`。

## 2026-12-12 WP-011 本地客户端结构化传输错误

Linux 操作者客户端现在会用规范字段 `code`、`message`、`retryable` 和 `correlation_id` 报告本地传输失败，覆盖套接字缺失、对端身份未核验、握手未完成、调用回执未收到及协议响应无效。遇到结果未知时，错误会提示使用相同调用 ID 和幂等键重试。新增两项 Linux 子进程回归，覆盖端点缺失和对端在握手完成前关闭连接。Windows x86_64 GNU / Rust 1.100.1 上格式、`git diff --check`、双语及布局检查通过；Linux 专用进程测试未在本机运行。GitHub CI 的工作区测试、构建、Clippy、迁移/回滚、TypeScript 和 Linux 下载包检查在 x86_64、ARM64 均通过；两种架构的 QEMU 启动及持久状态检查也通过（[Rust/pilot CI](https://github.com/JayM0826/PAOS/actions/runs/48979960894) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48979960936)）。这仅为 REQ-009 / CTS-009 的部分证据；所有系统 CTS 仍为 `not_run`。

## 2026-12-12 WP-011 本地客户端错误分类

本地操作者客户端现在会把操作系统故障区分为 `PERMISSION_DENIED`、`INVALID_ARGUMENT`、`RESOURCE_EXHAUSTED` 或 `UNAVAILABLE`，不再把所有连接错误一律说成暂时不可用；是否可重试由错误类别决定。新增 Linux 专用单元回归检查这些映射。Windows x86_64 GNU / Rust 1.100.1 上格式与 `git diff --check` 通过，双语和布局检查通过。GitHub CI 的工作区测试、构建、Clippy 和下载包验证在 x86_64、ARM64 均通过；两种架构的 QEMU 启动及持久状态检查也通过（[Rust/pilot CI](https://github.com/JayM0826/PAOS/actions/runs/48982536222) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48982536297)）。这仅为 REQ-007/009 错误语义提供部分证据；所有系统 CTS 仍为 `not_run`。

## 2026-12-12 WP-001 全新数据库 CLI 生命周期冒烟

在 main `84051dd` 上，使用 rustc 1.100.1、x86_64 Windows GNU 对新建本地数据库运行 CLI。能力发现返回模拟温度能力；显式授权后首次调用返回 `simulated: true` 和 25.3°C。相同请求重放既有回执，状态仍为一次已完成调用、一次配额扣减。审计分页连续返回序号 1–2 和 3–4。撤权后再次调用返回 `REVOKED`，退出码为 1。这是 Windows 原生 CLI 冒烟，不等于 Linux 后台套件或完整 CTS 通过。89 项规范系统 CTS 仍全部为 `not_run`。

## 2026-12-12 WP-001 工作区复核

在 main 提交 `8828a4c` 上，Windows GNU 环境使用 rustc/cargo 1.100.1 执行格式检查、`cargo test --workspace --locked`（49 项通过，2 项 QEMU 专用用例忽略）、workspace 构建和零警告 Clippy，全部通过。规范校验、独立 Python/SQLite pilot oracle、布局检查和双语结构检查也通过；校验结果明确标记全部 89 项系统 CTS 为 `not_run`。同一提交的 GitHub CI 在 x86_64 和 ARM64 上通过 Rust 测试/构建/Clippy，以及 Linux pilot 下载包验证。这说明 Starter Kit 基线健康，不代表 G0/G1 或完整系统已完成。[GitHub CI 运行记录](https://github.com/JayM0826/PAOS/actions/runs/48960103364)

## 2026-12-12 WP-011 空闲会话退出

后台停止监听后，现在会关闭已接纳的会话套接字，唤醒空闲线程，避免它们和退出清理共用同一个五秒超时边界。新增 Linux 进程回归：保持一个已完成握手的会话空闲，发送 SIGTERM，要求两秒内正常退出，并检查套接字已清理。Windows 上格式检查和 `paos-local` 的 11 个单元测试通过；Linux 专用进程套件在 Windows 不运行。GitHub CI 的 x86_64 与 ARM64 Linux 后台套件通过，且可从 x86_64 日志确认 `shutdown_closes_idle_sessions_before_the_read_timeout` 通过。规范/oracle 和 QEMU 检查也通过。信任边界仍是同 UID，授权行为未变；这只是生命周期证据，WP-011 和 89 项完整系统 CTS 都未完成。[PR #88](https://github.com/JayM0826/PAOS/pull/88) · [Linux Rust CI](https://github.com/JayM0826/PAOS/actions/runs/48957455191) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48957455171)

## 2026-12-12 WP-012 授权管理拒绝审计

Core 现在会在同一事务中记录合法 ID 的授权签发/撤销拒绝结果，包括重复签发（`CONFLICT`）、撤销不存在的授权（`NOT_FOUND`）及操作者失效（`PERMISSION_DENIED`）。回归用例核对了审计内容，并确认授权状态没有改变。Windows 上 `cargo test -p paos-core --locked` 通过 4 个单元测试和 23 个集成测试，两个 QEMU 专用用例按条件忽略。`cargo test --workspace --locked` 的全部适用套件通过（48 通过、2 忽略）。Linux 专用后台进程集成测试不会在 Windows 上运行，Linux CI 负责对应平台验证。非法输入和存储故障仍可能无法持久写入审计。这是 REQ-034 的部分证据，不代表系统 CTS 完成。

## 2026-12-12 WP-012 本地完整审计导出

CLI 现在可从同一个只读 SQLite 快照中逐条流式导出固定演示域的完整审计记录，格式为带版本号的 JSON。Windows 上 `cargo test --workspace --locked` 活动测试 48 项通过（2 项 QEMU 用例按条件忽略），workspace Clippy 和规范、独立 pilot oracle、布局、双语检查均通过。GitHub CI 的 Rust 测试、构建、Clippy、下载包及 QEMU 启动实验在 x86_64 和 ARM64 均通过。Windows 仍无法运行 Linux 专用后台进程集成测试。导出仅含原型事件字段；完整 REQ-034 访问/保留控制和防篡改摘要尚未实现。[PR #82](https://github.com/JayM0826/PAOS/pull/82) · [Rust/pilot CI](https://github.com/JayM0826/PAOS/actions/runs/48949987878) · [QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48949988024)

## 2026-12-12 WP-012 从已验证快照导出审计

`audit-export` 现在既能读取活动 pilot 数据库，也能读取经版本和 SQLite 完整性检查的 pilot 快照，并在带版本的 JSON 中标明来源。CLI 回归用例对比了快照中撤权前的 3 条记录与撤权后活动库中的 4 条记录；人为损坏的快照会在写出任何导出字节前被拒绝。Windows 上格式检查、`cargo test --workspace --locked`（49 项活动测试通过、2 项 QEMU 专用测试忽略）、构建和 workspace Clippy 均通过；规范、独立 pilot oracle、布局及双语静态检查也通过。Windows 未运行 Linux 专用后台进程集成测试。GitHub x86_64 和 ARM64 的规范/oracle、Rust、QEMU 启动检查均通过（[规范/Rust CI](https://github.com/JayM0826/PAOS/actions/runs/48953208745)、[QEMU CI](https://github.com/JayM0826/PAOS/actions/runs/48953208756)）；[PR #84](https://github.com/JayM0826/PAOS/pull/84) 已合并。89 项系统 CTS 仍为 `not_run`。此导出仍是本地原型格式，不是完整 REQ-034 访问/保留控制或防篡改证据。

## 2026-12-12 WP-002 方法评审清单

在双语评审工作表中明确了冻结共享方法契约前的五项决定：规范授权记录映射、可信同意证据、同 UID 身份/存储假设、时间与重试规则，以及逐方法错误码映射。这仅用于准备评审；已批准的模拟能力保持不变，后台仍不开放授权管理。WP-002 校验器只检查结构，不验证运行时身份、同意或授权。维护者评审仍待进行。[评审 Issue #2](https://github.com/JayM0826/PAOS/issues/2) · [传输提案](docs/WP-002-LOCAL-TRANSPORT-PROPOSAL.md)

## 2026-12-12 WP-030 前台计划调度

本机操作者启动的 `watch-due` 现在按有界间隔检查已保存计划、派发到期批次，并在后续轮询重试受阻计划。Linux 下载包验证覆盖到期时间、缺少授权时拒绝、操作者补齐授权后的重试，以及后台进程重启后的安全续跑。x86_64 与 ARM64 的 CI 均通过同一验证器。这仍是本地前台试点，不是已安装的操作系统服务；唯一可调用能力仍是模拟温度传感器。89 项系统 CTS 仍为 `not_run`。[PR #77](https://github.com/JayM0826/PAOS/pull/77) · [CI](https://github.com/JayM0826/PAOS/actions/runs/48930418679) · [QEMU](https://github.com/JayM0826/PAOS/actions/runs/48930418676)

## WP-042 恢复前核对任务和运行的连续性

本地快照比较现在检查任务归属和已有运行的生命周期。使用试点导出的快照回归测试，发现了任务归属改变、排队运行丢失、已取消运行退回排队三种差异。原有审计、授权、回执和重放绑定各项仍独立通过核验；在两次导出之间正常完成的排队运行也通过比较。当前覆盖 REQ-027 和 REQ-019 的本地只读预检环节。[命令与适用范围](docs/WP-042-LOCAL-SNAPSHOT.md)

## WP-061 候选槽写入中断

x86_64 BIOS 虚拟机把 B 槽 initramfs 的开头 1 MiB 写入临时路径并刷盘后，由宿主切断虚拟电源。校验程序比较落盘数据和候选镜像开头，核对试启动未设置、断电前后 PAOS 数据盘一致，以及 A 重启后的原调用、配额、撤权和审计。原有失败和健康试启动实验持续验证从可写槽磁盘加载完整 B。该实验覆盖 CTS-035 的一个中断点。[变更和 CI 证据](https://github.com/JayM0826/PAOS/pull/56) · [签名准入和禁用版本评审](https://github.com/JayM0826/PAOS/pull/57)

## WP-030 TypeScript 客户端与双向切换

Node.js 客户端沿用当前同账户原型的原生命令。下载包在两个独立数据库上分别测试 Python → TypeScript → 原生和 TypeScript → Python → 原生。两个顺序都检查缺失授权、中英文重放同一回执、仅一次配额扣减和完成、完整审计，以及持久化撤权后拒绝调用。每次交接都移除当前客户端并重启后台。[变更和 CI 证据](https://github.com/JayM0826/PAOS/pull/55)。独立 Harness 身份、受控运行时安装及隔离仍待实现。本次覆盖 REQ-067 的一部分。

## WP-030 离线 Python 客户端

解压后的 Linux 试点下载包在 x86_64 与 ARM64 上运行了 Python 客户端。实验在客户端拒绝未知问句，由 Core 拒绝缺失授权的请求，随后用中英文问句取回同一份模拟温度回执。移除本次部署的适配器并重启后台后，原生客户端仍能取回回执。成功调用和配额扣减均为一次。撤权后的请求被拒绝，审计保留八条事件。本次在现有同账户操作者范围内验证 REQ-067 的一部分。[Linux 下载包测试](https://github.com/JayM0826/PAOS/actions/runs/48720973585)

## WP-012 SQLite 提交前进程中断

核心回归测试先让 SQLite 写入未提交的 WAL 数据，再在提交回调中强制结束子进程。重开数据库后，原回执、配额及审计事件完整，受影响任务仍在队列。重试只提交一次，后续重放复用回执且不重复扣额。该用例已在 Windows 通过，覆盖 CTS-049 的本地进程中断路径。提交前整机断电和接近满盘时中断仍需单独测试。

## 2026-12-11 WP-061 健康候选槽确认

故障回退之后，第二次试启动 B 核对了原调用、一次配额扣减、撤权和后台正常退出，再把确认写入控制盘。下一次启动时，一次性请求为空，虚拟机依然默认进入 B。默认启动前后的控制盘 SHA-256 一致，审计保留了之前的所有事件。两个启动槽使用同一版本原型构建的不同启动文件。[确认与重启实测](https://github.com/JayM0826/PAOS/actions/runs/48479432181)

## 2026-12-10 WP-061 一次性试启动与回滚

在 x86_64 BIOS QEMU 中，GRUB 先启动 A，随后清除 B 的一次性启动请求并尝试启动 B。B 在挂载数据前失败，下一次启动自动回到 A。失败前后数据盘的 SHA-256 一致。最后一次启动仍保留成功调用、一次配额扣减及原有审计记录，已撤销的授权再次返回 `REVOKED`。本实验覆盖 CTS-035 中的部分启动回滚及撤权保留路径。更新签名校验、拒绝不允许的版本、候选槽转正、更新写入途中断电和数据迁移仍待验证。[回滚日志及磁盘校验和](https://github.com/JayM0826/PAOS/actions/runs/48477514765)

## 2026-12-10 WP-060 QEMU 启动实验

ARM64 构建机两次生成逐字节一致的 ARM64 ISO，每份 40,763,392 字节。两次正常启动中，GRUB 和 Linux 均报告 UEFI。四次 ARM64 启动的 Linux 均报告 `aarch64`。UEFI 重启和直接启动的虚拟断电实验都恢复了原回执，配额保持扣减一次，撤权后再次调用被拒绝。同一工作流的 x86_64 BIOS、UEFI 和虚拟断电检查也通过。这为 ARM64 QEMU 补充了 CTS-038 和 CTS-049 的部分证据。[双架构日志和校验和](https://github.com/JayM0826/PAOS/actions/runs/48475718947)

同一个 22,243,328 字节的 x86_64 ISO 分别以 BIOS 和 OVMF UEFI 启动两次，引导目录列出两个可启动项。GRUB 在 Linux 启动前报告固件类型，Linux 随后独立核实。两种固件各自恢复首次回执，并维持一次配额扣减。校验程序同时核对撤权、审计顺序及单独的虚拟断电对照。两次构建的 EFI 引导镜像、initramfs 和完整 ISO 均逐字节一致，为 CTS-038 补充证据。[BIOS 与 UEFI 实测](https://github.com/JayM0826/PAOS/actions/runs/48474117785)

两次从空 Cargo 输出目录编译，所得 PAOS 程序一致。再用两个独立工作目录组装镜像，所得 initramfs 和 BIOS ISO 均逐字节相同。第一份 ISO 两次经 BIOS 启动并通过恢复校验，同一工作流也通过直接启动的虚拟断电对照。比较使用固定源码时间戳和同一组已解析的软件包。[两次构建校验和及串口日志](https://github.com/JayM0826/PAOS/actions/runs/48472539733)

BIOS 从虚拟光驱两次引导同一个 22,640,640 字节的 ISO。El Torito 引导目录列出可启动的 BIOS 项，两次串口日志均先记录 GRUB，再记录 Linux 启动 ID。首次运行将回执写入独立的 ext4 磁盘，第二次从该盘恢复原回执，配额只扣一次。同一工作流的直接启动虚拟断电对照也通过，为 CTS-038 补充了可引导介质的证据。[BIOS ISO 实测](https://github.com/JayM0826/PAOS/actions/runs/48471242812)

在一块新建的虚拟磁盘上，虚拟机先返回回执，再在后台进程仍运行且 SQLite WAL 非空时发出就绪信号。宿主向 QEMU 发送 SIGKILL，核对退出状态 137 后用同一块磁盘启动新虚拟机。校验程序核对了正常关机和异常中断两组共四个不同的启动 ID，并确认重放回执内容一致、配额只扣一次、撤权成功及六条审计事件完整。该结果为 REQ-045 和 CTS-049 提供提交后虚拟中断的部分证据。提交前中断、接近满盘时中断及物理断电仍待测试。[虚拟断电实测](https://github.com/JayM0826/PAOS/actions/runs/48440037976)

QEMU 10.0.13 使用 Debian 6.12.121 云内核和 BusyBox initramfs 两次启动 x86_64 虚拟机，取得不同的 Linux 启动 ID。第一次启动把模拟回执写入 ext4 后正常关机。第二次复用同一磁盘，取回内容一致且标记为重放的回执，成功调用和配额扣减均维持一次，撤权后的请求被拒绝。宿主机检查程序核对了六条审计事件。工作流保存两次串口日志以及内核、initramfs 和状态磁盘的校验和。该实验为 REQ-038 和 REQ-039 提供部分 CTS-038 证据。G6 还须验证可分发镜像、更新与回滚、意外断电恢复和 ARM，并完成安全审查。[实验说明](distribution/README.md) · [实测日志和证据文件](https://github.com/JayM0826/PAOS/actions/runs/48438733830)

## 2026-12-08 开发预览基线

| 工作包 | 实测结果 |
| --- | --- |
| WP-000 规范与双语 | Windows 上用 Python 3.11.7 执行四项检查，退出码均为 0。核对 35 章、78 条需求与 89 项计划系统 CTS。独立检查覆盖 21 条策略向量、SQLite 约束及 23 条内嵌 SQL。 |
| WP-001 Rust 基线 | 在 Windows GNU 上使用 Rust/Cargo 1.100.1、GCC 14.2.0，格式、锁定测试与构建及零警告 Clippy 均通过。Linux CI 使用提交的工具链版本和锁文件。 |
| WP-001 依赖检查 | 最初解析命中 SQLite 公告，升级至 `rusqlite 0.41.1` 和自带 SQLite 的 `libsqlite3-sys 0.39.1`。当日 OSV 对锁定的 29 个注册表版本复查零命中。[RustSec 公告](https://rustsec.org/advisories/RUSTSEC-2026-0459.html) |
| WP-010 原型 | 12 项 Rust 测试通过，包括 8 项 Core 测试和 1 项 CLI 跨进程测试。模拟回执写入失败后，调用、配额及审计记录一并回滚；重开数据库并解除故障后，同一请求可成功重试。 |
| WP-010 CLI 实测 | 首次和重放都返回 25.3°C 及相同 run ID，重放标记为 `true`。耗尽、授权改绑冲突及撤权后重放退出码均为 1，分别返回 `RESOURCE_EXHAUSTED`、`CONFLICT` 和 `REVOKED`。最终配额和成功调用计数均为 1。 |
| WP-010 并发启动 | Windows GNU 测试复现了首次切换 WAL 时的 SQLITE_BUSY。加入限时重试后，两条连接能打开同一新库并读写同一份授权与配额。 |
| WP-012 本地审计读取 | Windows GNU 的 CLI 测试在不同进程中重开库，分页读回签发、调用、重放、撤权及拒绝记录。无效分页值返回 INVALID_ARGUMENT。 |
| WP-011 首个 Linux 后台 | Linux 集成测试运行真实客户端与本地套接字，核验内核 UID、拒绝未授权请求并验证后台重放。Windows 本地 33 项核心、编解码和 CLI 测试通过。[Ubuntu 实测](https://github.com/JayM0826/PAOS/actions/runs/48203295589) · [演示](docs/WP-011-LINUX-MOCK.md) |
| WP-012 本地能力发现 | Windows GNU 测试验证签发授权前可只读发现能力。停用记录、非活跃成员关系以及不匹配的提供者或版本均被过滤。无授权调用被拒绝。 |
| WP-012 撤权与重放、状态快照 | Windows GNU 测试覆盖两种受控提交顺序与一次实际竞争，核对撤权持久化及配额不变。状态查询以只读方式读取并发提交期间的同一快照。 |
| WP-012 取回丢失的本地回执 | Windows GNU 上以只读句柄模拟标准输出故障，复现了 SQLite 提交后 CLI 崩溃。跨平台回归测试在启动前关闭标准输出管道的读取端。修复后子进程返回 `UNAVAILABLE`。重开后用相同授权和请求重试，返回原回执，配额只扣一次，成功调用仍为一次。 |
| WP-012 撤权回执丢失后重试 | 命令行测试在首次撤权前关闭标准输出读取端。原操作者重试前，另一进程已收到 `REVOKED`。重试确认授权已撤销，审计中只有一条 `grant.revoke` 事件。 |
| WP-012 SQLite 容量耗尽 | 临时文件数据库设置页数上限，在写入调用完成记录时触发 `SQLITE_FULL`。重开后保留早先的回执和审计记录，中断的任务仍在队列中，其幂等键未绑定。解除测试故障后重试只完成一次。此用例覆盖 CTS-049 的一条本地失败路径；整盘耗尽和断电仍待测试。 |
| WP-002 本地方法 | 已起草[签发、撤权与调用方法](docs/WP-002-LOCAL-METHOD-REVIEW.md)。7 个候选载荷正例与 21 个反例已通过结构校验。另有两组虚构调用交换通过，11 组不匹配交换按预期拒绝。[Linux 本地传输提案](docs/WP-002-LOCAL-TRANSPORT-PROPOSAL.md)和权限语义已获准用于首个模拟调用切片。其余方法的权限仍待评审。[评审任务](https://github.com/JayM0826/PAOS/issues/2) |

Ubuntu 24.04 上提交 `795582e` 的两项工作均通过，包含四项 Python 和四项 Cargo 检查。[Linux 实测记录](https://github.com/JayM0826/PAOS/actions/runs/48077457128)。89 项完整系统 CTS 和 10 项语言评估均仍为 `not_run`。G0、G1 仍在推进。后续包含服务和操作者身份隔离、组件生命周期及恢复、跨内核验证与可启动镜像。[Actions](https://github.com/JayM0826/PAOS/actions) · [路线图](ROADMAP.md) · [验证命令](VALIDATION.txt)
