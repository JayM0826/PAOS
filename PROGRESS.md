# PAOS development evidence and remaining work

## WP-013 lifecycle design review / WP-013 生命周期设计复审，2026-12-17

Design PR #14 head `0841b68` adds a bilingual candidate resolution set for clock-failure status, reuse of an unconsumed ID after pre-acceptance `REMOVAL_BLOCKED`, explicit re-enable with fresh grants, idempotent recovery of accepted blocked operations, immediate expiry of unaccepted plans on boot-ID change, lifetime retention of accepted outcomes, bounded paged preview details, deterministic effect/audit encoding, and a fictional-data-only plaintext mock boundary. PR CI [#50030134485](https://github.com/JayM0826/PAOS/actions/runs/50030134485) and push CI [#50030123241](https://github.com/JayM0826/PAOS/actions/runs/50030123241) passed the spec/pilot oracle, Rust checks on x86_64/ARM64, and ext4 fixture. Local bilingual/layout/diff checks passed. This remains design-only: no runtime, canonical schema/IDL, or CTS changed. Owner approval and measured numeric quotas are still required before implementation.

设计 PR #14 头部 `0841b68` 新增双语决议候选，覆盖时钟故障状态查询、受理前 `REMOVAL_BLOCKED` 后未消耗 ID 的重用、使用新授权重新启用、已受理受阻操作的幂等恢复、boot ID 改变时立即使未受理计划过期、已受理结果在域生命周期内保留、有界分页计划详情、确定性影响/审计编码及仅虚构数据的明文模拟边界。PR CI [#50030134485](https://github.com/JayM0826/PAOS/actions/runs/50030134485) 与推送 CI [#50030123241](https://github.com/JayM0826/PAOS/actions/runs/50030123241) 已通过规范/pilot oracle、x86_64/ARM64 Rust 检查与 ext4 夹具。本地双语/布局/diff 检查也已通过。本 PR 仍仅限设计：没有改运行时代码、规范 Schema/IDL 或 CTS。实施前仍须负责人批准并测量具体配额。

## WP-012 current ext4 and lifecycle status, 2026-12-17

The approved ext4-reserve-v2 [PR #124](https://github.com/JayM0826/PAOS/pull/124) is open and unmerged at head `b334ad8`. Self-review found that clearing `storage.write_intent` inside the application transaction could expose a clean profile after an ambiguous `COMMIT`. The application transaction now keeps the durable intent active; only a reported-successful application commit is followed by a separate FULL-synchronous autocommit update that clears it. Failed or ambiguous commits retain the cross-process read-only fence. A crash between the successful application commit and intent cleanup also requires explicit recovery. Rust/spec/pilot/ext4 CI [#50020298040](https://github.com/JayM0826/PAOS/actions/runs/50020298040) and dual-architecture QEMU [#50020298055](https://github.com/JayM0826/PAOS/actions/runs/50020298055) passed, including the 1/2/4 KiB ext4 matrix; push equivalents [#50020291843](https://github.com/JayM0826/PAOS/actions/runs/50020291843) and [#50020291780](https://github.com/JayM0826/PAOS/actions/runs/50020291780) also passed.

The paired mount-profile measurement [PR #128](https://github.com/JayM0826/PAOS/pull/128) is synced at head `c22b72b`; the dependent lifecycle journal [PR #125](https://github.com/JayM0826/PAOS/pull/125) is synced at head `f79bbad` (code/test `520a933`). Both now include #124 head `b334ad8`. Current Rust/spec/pilot/ext4 CI passed for #128 [#50024763805](https://github.com/JayM0826/PAOS/actions/runs/50024763805), with push Rust [#50024754792](https://github.com/JayM0826/PAOS/actions/runs/50024754792) and dual-architecture QEMU [#50024754606](https://github.com/JayM0826/PAOS/actions/runs/50024754606). Current Rust/spec/pilot/ext4 and QEMU CI passed for #125 [#50024714989](https://github.com/JayM0826/PAOS/actions/runs/50024714989), [#50024715191](https://github.com/JayM0826/PAOS/actions/runs/50024715191); push Rust and QEMU [#50024700390](https://github.com/JayM0826/PAOS/actions/runs/50024700390), [#50024700369](https://github.com/JayM0826/PAOS/actions/runs/50024700369) also passed. The paired ext4 traces report 63 phase markers, 54 intervals and no trace loss per summary, with each block-size pair tested on the same runner/kernel. They omit some metadata/journal activity and do not establish total filesystem peaks or production reserve sizing. The 64 KiB reserve and 1 MiB headroom are candidates. Physical power-loss/controller-cache behavior and CTS-049 remain unqualified; all 89 canonical system CTS remain `not_run`.

## WP-012 当前 ext4 与生命周期状态，2026-12-17

获批的 ext4-reserve-v2 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 仍开放、尚未合并，头部为 `b334ad8`。自审发现原来在应用事务内清除 `storage.write_intent` 会在 `COMMIT` 结果不确定时暴露 clean 状态；现在应用事务全程保留持久 active 意图，只有 SQLite 报告应用提交成功后，才通过独立的 FULL 同步自动提交更新清除。失败或结果不确定的提交会继续封闭跨进程写入；若在应用提交成功与清理意图之间崩溃，也须显式恢复。Rust/规范/原型/ext4 CI [#50020298040](https://github.com/JayM0826/PAOS/actions/runs/50020298040) 与双架构 QEMU [#50020298055](https://github.com/JayM0826/PAOS/actions/runs/50020298055) 已通过，含 1/2/4 KiB ext4 矩阵；推送对应检查 [#50020291843](https://github.com/JayM0826/PAOS/actions/runs/50020291843) 与 [#50020291780](https://github.com/JayM0826/PAOS/actions/runs/50020291780) 也通过。

配对挂载测量 [PR #128](https://github.com/JayM0826/PAOS/pull/128) 已同步到头部 `c22b72b`；依赖的生命周期日志 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 已同步到头部 `f79bbad`（代码/测试 `520a933`）。两者现均包含 #124 头部 `b334ad8`。#128 当前 Rust/规范/原型/ext4 CI [#50024763805](https://github.com/JayM0826/PAOS/actions/runs/50024763805)、推送 Rust [#50024754792](https://github.com/JayM0826/PAOS/actions/runs/50024754792) 与双架构 QEMU [#50024754606](https://github.com/JayM0826/PAOS/actions/runs/50024754606) 均已通过。#125 当前 Rust/规范/原型/ext4 与 QEMU CI [#50024714989](https://github.com/JayM0826/PAOS/actions/runs/50024714989)、[#50024715191](https://github.com/JayM0826/PAOS/actions/runs/50024715191) 已通过；推送 Rust 和 QEMU [#50024700390](https://github.com/JayM0826/PAOS/actions/runs/50024700390)、[#50024700369](https://github.com/JayM0826/PAOS/actions/runs/50024700369) 也通过。配对 ext4 追踪汇总均报告 63 个阶段标记、54 个区间且无追踪丢失；每种块大小的两种挂载配置由同一 runner/内核运行。追踪未覆盖部分元数据/日志活动，不能证明文件系统总峰值或生产预留容量；64 KiB 预留和 1 MiB 余量仍为候选值。实物断电/控制器缓存行为及 CTS-049 尚未获得资格验证；89 项规范系统 CTS 仍全部为 `not_run`。

## WP-012 phase-marked ext4 block-size matrix, 2026-12-15

PR #124 remains open at runtime/test head [617c19f](https://github.com/JayM0826/PAOS/commit/617c19f) and bilingual evidence/docs head [d76669b](https://github.com/JayM0826/PAOS/commit/d76669bc391c1fa81c2244013b9ff620db106ce6). Runtime/test CI [#49630887810](https://github.com/JayM0826/PAOS/actions/runs/49630887810), documentation-head Rust/spec/pilot CI [#49632543980](https://github.com/JayM0826/PAOS/actions/runs/49632543980) and QEMU [#49632544225](https://github.com/JayM0826/PAOS/actions/runs/49632544225) passed. The three-size disposable ext4 matrix [#49606262826](https://github.com/JayM0826/PAOS/actions/runs/49606262826) recorded 63 markers, 54 intervals and no trace loss per run. A 65,536-byte reserve used 64, 32 and 16 blocks at 1, 2 and 4 KiB block sizes; successful recovery windows recorded 24–28 KiB gross allocation. These marked-fixture observations omit some metadata/journal activity and do not establish total peaks or production sizing. The 64 KiB reserve and 1 MiB headroom remain candidates.

Artifact review found that PR #128's original six independent jobs used two hosted kernels, so that matrix could not isolate mount-profile effects. The workflow now runs the default and explicit `noatime` profiles sequentially on one runner per block size. Paired PR CI [#49663132243](https://github.com/JayM0826/PAOS/actions/runs/49663132243) and push CI [#49663121109](https://github.com/JayM0826/PAOS/actions/runs/49663121109) passed all three paired ext4 jobs and x86_64/ARM64 Rust checks. All six JSON summaries report 63 phase markers, 54 intervals and no trace-buffer loss; each pair reports the same kernel, with actual options `rw,relatime` and `rw,noatime`. Selected reserve/recovery/degraded-state phase metrics matched within each pair in this run. This evidence does not establish general `noatime` effects, total filesystem peaks, or production sizing.

The dependent lifecycle journal PR #125 remains open at progress head [6a26a31](https://github.com/JayM0826/PAOS/commit/6a26a315e79d67d68cf8f48e57c4dc97917e6b16), containing code/test head [70f4568](https://github.com/JayM0826/PAOS/commit/70f456897da7993c270831e15acd0336e26976cd0) on current ext4 head d76669b. A separately named identity trigger installs when an existing pilot-3 database is reopened; a regression reconstructs the old trigger and rejects a re-key attempt. An independent read-only review confirmed the schema path and regression setup. Code/test PR Rust/spec/pilot CI [#49653838293](https://github.com/JayM0826/PAOS/actions/runs/49653838293), push CI [#49653826416](https://github.com/JayM0826/PAOS/actions/runs/49653826416), and dual-architecture QEMU [#49653838431](https://github.com/JayM0826/PAOS/actions/runs/49653838431) passed. Progress-head PR Rust/spec/pilot CI [#49655351378](https://github.com/JayM0826/PAOS/actions/runs/49655351378), push CI [#49655340653](https://github.com/JayM0826/PAOS/actions/runs/49655340653), and QEMU [#49655351554](https://github.com/JayM0826/PAOS/actions/runs/49655351554) also passed. Pilot-2 to pilot-3 migration remains an offline upgrade. This local journal has no retention policy, subscriber API, outbox worker or external effects. CTS-049 and all 89 canonical system CTS remain incomplete/not_run; physical power-loss qualification is outstanding.

PR #124 仍开放，运行时代码/测试头部为 [617c19f](https://github.com/JayM0826/PAOS/commit/617c19f)，双语证据/文档头部为 [d76669b](https://github.com/JayM0826/PAOS/commit/d76669bc391c1fa81c2244013b9ff620db106ce6)。代码/测试 CI [#49630887810](https://github.com/JayM0826/PAOS/actions/runs/49630887810)、文档头部 Rust/规范/原型 CI [#49632543980](https://github.com/JayM0826/PAOS/actions/runs/49632543980) 与 QEMU [#49632544225](https://github.com/JayM0826/PAOS/actions/runs/49632544225) 均已通过。三档一次性 ext4 矩阵 [#49606262826](https://github.com/JayM0826/PAOS/actions/runs/49606262826) 每档记录 63 个标记、54 个区间且无追踪丢失。65,536 字节预留在 1、2、4 KiB 块下分别使用 64、32、16 块；成功恢复窗口记录 24–28 KiB gross 分配。这些标记夹具观测未包含部分元数据/日志活动，也不代表文件系统总峰值或生产容量。64 KiB 预留和 1 MiB 余量仍为候选值。

工件审计发现 PR #128 最初的六个独立任务使用了两个托管内核，因此无法单独判断挂载档位影响。现改为每种块大小在同一 runner 上依次运行默认与显式 `noatime`。配对 PR CI [#49663132243](https://github.com/JayM0826/PAOS/actions/runs/49663132243) 和推送 CI [#49663121109](https://github.com/JayM0826/PAOS/actions/runs/49663121109) 的三个配对 ext4 任务及 x86_64/ARM64 Rust 检查均已通过。六份 JSON 均报告 63 个阶段标记、54 个区间且无追踪缓冲区丢失；每对使用相同内核，实际挂载参数为 `rw,relatime` 与 `rw,noatime`。本次运行中选取的预留/恢复/降级阶段指标在每对配置间相同。这些证据不证明 noatime 的一般影响、文件系统总峰值或生产容量。

依赖的生命周期日志 PR #125 仍开放，进度头部为 [6a26a31](https://github.com/JayM0826/PAOS/commit/6a26a315e79d67d68cf8f48e57c4dc97917e6b16)，其中代码/测试头部为 [70f4568](https://github.com/JayM0826/PAOS/commit/70f456897da7993c270831e15acd0336e26976cd0)，基于当前 ext4 头部 d76669b。独立命名的身份触发器可在重开既有 pilot-3 数据库时安装；回归会重建旧触发器，再正常重开并拒绝改写空日志流标识。独立只读复审确认了 schema 安装路径和回归场景。代码/测试头部通过 PR/推送 Rust/规范/原型与双架构 QEMU 检查；进度头部的 PR Rust/规范/原型 CI [#49655351378](https://github.com/JayM0826/PAOS/actions/runs/49655351378)、推送 CI [#49655340653](https://github.com/JayM0826/PAOS/actions/runs/49655340653) 与 QEMU [#49655351554](https://github.com/JayM0826/PAOS/actions/runs/49655351554) 也已通过。pilot-2 升级至 pilot-3 仍需离线完成。该本地日志没有保留策略、订阅 API、outbox worker 或外部副作用。CTS-049 和 89 项规范系统 CTS 仍未完成；尚未进行实物断电资格验证。

## WP-012 recovery-boundary sampling follow-up / 恢复边界采样后续 (2026-12-15)

PR #124 remains open at code/test head `ae5008f`. Its test-only sampler now covers stable reserve-recreation and selected recovery boundaries: file preflight, SQLite open, before/after the recovery transaction, ready-marker sync and degraded-marker removal. In the disposable Ubuntu x86_64 ext4 fixture, `fallocate` consumed 65,536 available bytes; recovery-transaction samples observed 24,576–28,672 bytes net available-space reduction with WAL growth, and one 4,096-byte degraded-marker removal restored 4,096 available bytes. The ready marker occupied 4,096 allocated bytes while the degraded marker remained until its removal boundary. These are fixture-specific boundary observations, not transient peaks or general capacity bounds. Current-head PR Rust/spec/pilot CI [#49527350502](https://github.com/JayM0826/PAOS/actions/runs/49527350502), including the physical ext4 fixture, and dual-architecture QEMU [#49527350328](https://github.com/JayM0826/PAOS/actions/runs/49527350328) passed. The dependent lifecycle journal is synchronized at PR #125 head `98a4d2c`; its Rust/spec/pilot CI [#49528749020](https://github.com/JayM0826/PAOS/actions/runs/49528749020), ext4 fixture and dual-architecture QEMU [#49528749203](https://github.com/JayM0826/PAOS/actions/runs/49528749203) passed. The 64 KiB reserve and 1 MiB headroom remain candidates; peak allocation across every recovery write, other ext4 configurations and physical power loss remain unqualified. All 89 canonical CTS remain `not_run`.

PR #124 仍开放，代码/测试头部为 `ae5008f`。测试专用采样器现覆盖预留重建及部分恢复稳定边界：文件预检、SQLite 打开、恢复事务前后、ready 标记同步和 degraded 标记移除。在 Ubuntu x86_64 一次性 ext4 夹具中，`fallocate` 消耗 65,536 字节可用空间；恢复事务样本记录到 WAL 增长及 24,576–28,672 字节净空间减少；一次移除已分配 4,096 字节的 degraded 标记后，可用空间回升 4,096 字节。ready 标记分配 4,096 字节，到其同步边界时 degraded 标记仍存在。以上仅为夹具稳定边界观测，不是瞬时峰值或通用容量上界。当前头部 PR Rust/规范/原型 CI [#49527350502](https://github.com/JayM0826/PAOS/actions/runs/49527350502)（含真实 ext4 夹具）及双架构 QEMU [#49527350328](https://github.com/JayM0826/PAOS/actions/runs/49527350328) 已通过。依赖的生命周期日志 PR #125 已同步至头部 `98a4d2c`；Rust/规范/原型 CI [#49528749020](https://github.com/JayM0826/PAOS/actions/runs/49528749020)、ext4 夹具及双架构 QEMU [#49528749203](https://github.com/JayM0826/PAOS/actions/runs/49528749203) 已通过。64 KiB 预留和 1 MiB 余量仍为候选值；每项恢复写入的峰值、其他 ext4 配置和实物断电仍未获验证。89 项规范 CTS 仍全部为 `not_run`。

## WP-012 initial reserve phase-sampling baseline, 2026-12-15

PR #124 remains open at head `1fefdfa`. Its opt-in test sampler records five reserve-recreation boundaries and per-file allocated blocks. In the Ubuntu x86_64 disposable ext4 fixture, the reserve `fallocate` consumed exactly 65,536 available bytes and reported 65,536 allocated bytes; file sync, rename and parent-directory sync showed no further decrease. This is only phase-boundary evidence for reserve recreation; transient peaks, marker/audit/WAL transaction writes, other ext4 configurations and physical power loss remain unmeasured. The 64 KiB reserve and 1 MiB headroom remain candidate values. Runtime/test head `e7d9806` passed PR Rust/spec/pilot CI [#49518023482](https://github.com/JayM0826/PAOS/actions/runs/49518023482) and dual-architecture QEMU [#49518023457](https://github.com/JayM0826/PAOS/actions/runs/49518023457). The implementation-note head `1fefdfa` passed PR CI [#49520487784](https://github.com/JayM0826/PAOS/actions/runs/49520487784), push CI [#49520477988](https://github.com/JayM0826/PAOS/actions/runs/49520477988), and dual-architecture QEMU [#49520487771](https://github.com/JayM0826/PAOS/actions/runs/49520487771). The dependent journal PR #125 is synced at `90c7548`; its PR Rust/spec/pilot CI [#49520576997](https://github.com/JayM0826/PAOS/actions/runs/49520576997), push CI [#49520567537](https://github.com/JayM0826/PAOS/actions/runs/49520567537), and dual-architecture QEMU [#49520577027](https://github.com/JayM0826/PAOS/actions/runs/49520577027) passed. Bilingual docs head `c3b80e2` passed PR CI [#49521074343](https://github.com/JayM0826/PAOS/actions/runs/49521074343) and push CI [#49521065557](https://github.com/JayM0826/PAOS/actions/runs/49521065557). All 89 canonical CTS remain `not_run`.

## WP-012 初始 ext4 预留分阶段采样基线，2026-12-15

PR #124 仍开放，头部为 `1fefdfa`。显式启用的测试采样器会记录预留重建的五个阶段，以及每个相关文件的已分配块。在 Ubuntu x86_64 一次性 ext4 夹具中，预留文件 `fallocate` 恰好消耗 65,536 字节可用空间，并报告分配 65,536 字节；文件同步、改名及父目录同步没有进一步减少空间。这只是预留重建的阶段边界证据；瞬时峰值、标记/审计/WAL 事务写入、其他 ext4 配置和实物断电仍未测量。64 KiB 预留及 1 MiB 余量仍为候选值。运行时代码/测试头部 `e7d9806` 已通过 PR Rust/规范/原型 CI [#49518023482](https://github.com/JayM0826/PAOS/actions/runs/49518023482) 和双架构 QEMU [#49518023457](https://github.com/JayM0826/PAOS/actions/runs/49518023457)。实现说明头部 `1fefdfa` 已通过 PR CI [#49520487784](https://github.com/JayM0826/PAOS/actions/runs/49520487784)、推送 CI [#49520477988](https://github.com/JayM0826/PAOS/actions/runs/49520477988) 和双架构 QEMU [#49520487771](https://github.com/JayM0826/PAOS/actions/runs/49520487771)。依赖的生命周期日志 PR #125 已同步至 `90c7548`，PR Rust/规范/原型 CI [#49520576997](https://github.com/JayM0826/PAOS/actions/runs/49520576997)、推送 CI [#49520567537](https://github.com/JayM0826/PAOS/actions/runs/49520567537) 与双架构 QEMU [#49520577027](https://github.com/JayM0826/PAOS/actions/runs/49520577027) 均通过。双语文档头部 `c3b80e2` 已通过 PR CI [#49521074343](https://github.com/JayM0826/PAOS/actions/runs/49521074343) 和推送 CI [#49521065557](https://github.com/JayM0826/PAOS/actions/runs/49521065557)。89 项规范 CTS 仍全部为 `not_run`。

## Current storage and journal review status, 2026-12-15

The approved ext4 implementation remains open in [PR #124](https://github.com/JayM0826/PAOS/pull/124) at runtime/test head 617c19f and documentation head d76669b. The latest runtime/test and documentation-head Rust/spec/pilot and QEMU checks passed; the three-size ext4 trace remains fixture-specific and does not qualify peak allocation or physical power loss. The 64 KiB reserve and 1 MiB headroom are candidates. Initialization requires all writers stopped and the database offline.

The dependent lifecycle journal [PR #125](https://github.com/JayM0826/PAOS/pull/125) is open at synchronized head 850f6c2, based on the current ext4 branch. Current-head Rust/spec/pilot and dual-architecture QEMU checks passed. Reads and snapshot inspection validate event IDs, stream continuity, event envelopes and a 2048-byte UTF-8 payload cap. Migration requires an offline window; retention, subscribers, outbox delivery and external effects are not implemented. All 89 canonical CTS remain not_run; CTS-049 and REQ-045 are incomplete.

## 当前存储与日志评审状态，2026-12-15

已批准的 ext4 实现仍在 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 开放，运行时代码/测试头部 617c19f、文档头部 d76669b。最新运行时代码/测试和文档头部的 Rust/规范/原型与 QEMU 检查均已通过；三档 ext4 追踪仍是特定夹具的观察，不代表峰值分配或实物断电验证。64 KiB 预留和 1 MiB 余量仍为候选值。执行初始化前须停止全部写入者并让数据库保持离线。

依赖的生命周期日志 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 仍开放，同步头部 850f6c2，基于当前 ext4 分支。当前头部 Rust/规范/原型和双架构 QEMU 检查均已通过。活动读取和快照检查会校验事件 ID、日志连续性、事件信封及 2048 UTF-8 字节载荷上限。迁移须在离线窗口完成；日志保留、订阅、outbox 投递和外部副作用尚未实现。89 项规范 CTS 仍全部为 not_run；CTS-049 与 REQ-045 尚未完成。

## Current G1/G2 evidence, 2026-12-15

The approved local storage slice remains open in [PR #124](https://github.com/JayM0826/PAOS/pull/124) at runtime/test head 617c19f and documentation head d76669b. Measurement PR #128's paired default/noatime runs passed at 1/2/4 KiB block sizes ([PR CI #49663132243](https://github.com/JayM0826/PAOS/actions/runs/49663132243), [push #49663121109](https://github.com/JayM0826/PAOS/actions/runs/49663121109)). Each profile pair used one runner/kernel; selected phase metrics matched, with actual mount options `rw,relatime` and `rw,noatime`. These observations do not qualify peak allocation or physical power loss. The 64 KiB reserve and 1 MiB headroom are candidates; `storage-init` requires all writers stopped and the database offline.

The dependent lifecycle journal [PR #125](https://github.com/JayM0826/PAOS/pull/125) is open at progress head 6a26a31 (code/test head 70f4568) on the current #124 base. Its CI passed, including the existing pilot-3 schema backfill regression, which reinstalls the distinct identity trigger on normal database reopen. Event reads and snapshot inspection validate event envelopes, stream continuity and the 2048-byte UTF-8 payload limit. Migration requires an offline window; retention, subscribers, outbox and external effects remain unimplemented.

Follow-up self-review of the approved ext4 slice [PR #124](https://github.com/JayM0826/PAOS/pull/124) caught the hot-journal replay ordering issue described above; the fix is included at the current head and covered by the ext4 CI. The offline-upgrade limit remains explicit: stop all writers through `storage-init`, because the sidecar lock cannot fence an already-open `pilot-1` process. Current evidence is disposable-loop/QEMU, not physical power-loss qualification.

Durable outbox and unknown-outcome recovery are still design-only in [ADR-026 / PR #126](https://github.com/JayM0826/PAOS/pull/126), head `99587da`. Its current PR CI [#49482565357](https://github.com/JayM0826/PAOS/actions/runs/49482565357) and push CI [#49482558901](https://github.com/JayM0826/PAOS/actions/runs/49482558901) passed. Provider/runtime boundary, authority and revocation, trusted time, capacity/retention, migration and recovery evidence remain explicit implementation gates. No outbox runtime or canonical contract changed. All 89 canonical CTS remain `not_run`.

The WP-020 C binary64 conversion candidate is open in [PR #122](https://github.com/JayM0826/PAOS/pull/122), head `3d1e2a8`. Host UBSan and both ESP-IDF/FreeRTOS and Zephyr ESP32-S3 emulation jobs passed in [Micro CI #49187460738](https://github.com/JayM0826/PAOS/actions/runs/49187460738); Rust/spec CI [#49187460729](https://github.com/JayM0826/PAOS/actions/runs/49187460729) passed on x86_64 and ARM64. Independent review found no mismatch among the candidate, C implementation and shared vectors, but the production conversion relies on callers keeping `FE_TONEAREST`; only the vector test checks the mode, and only when that test runs. Before physical integration, maintainers must decide whether to enforce the mode on every call or use a fixed-point input boundary ([review](https://github.com/JayM0826/PAOS/pull/122#issuecomment-7722907446)). This remains an unapproved candidate contract; no physical-board result is claimed.

The first-device WP-021 review remains design-only in [PR #25](https://github.com/JayM0826/PAOS/pull/25), head `8e7b3ac`. Independent review recommends candidate handling for interrupted sensor reads (`OUTCOME_UNKNOWN` without replaying the physical read), signed centi-degree wire values with canonical binding encoding, detectable loss or rollback of trusted time, and explicit flash commit barriers on each port ([review](https://github.com/JayM0826/PAOS/pull/25#issuecomment-7720976174)). These are recommendations, not approved policy; no enrollment or device runtime is implemented, and physical-board fault evidence is still needed.

These are partial local-pilot evidence only. The ext4 and QEMU results do not qualify physical power loss. CTS-049 still requires near-full storage plus injected full-disk and power-loss cases; all 89 canonical system CTS remain `not_run`, and REQ-045 is incomplete.

## 当前 G1/G2 证据（2026-12-15）

获批的本地存储切片仍在 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 开放，运行时代码/测试头部 617c19f、文档头部 d76669b。测量 PR #128 的默认/noatime 配对重跑覆盖 1/2/4 KiB 块，任务已通过（[PR #49663132243](https://github.com/JayM0826/PAOS/actions/runs/49663132243)、[推送 #49663121109](https://github.com/JayM0826/PAOS/actions/runs/49663121109)）。每对配置使用同一 runner/内核，选取的阶段指标相同，实际挂载参数为 `rw,relatime` 与 `rw,noatime`。这些仍是有限夹具观察，不代表峰值分配或实物断电资格验证。64 KiB 预留和 1 MiB 余量仍为候选值；执行 storage-init 前须停止全部写入者并保持数据库离线。

依赖的生命周期日志 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 仍开放，进度头部 6a26a31（代码/测试头部 70f4568），基于当前 #124 头部。其 CI 已通过，包括既有 pilot-3 数据库在正常重开时补装独立身份触发器的回归。事件读取和快照检查会校验事件信封、日志连续性和 2048 UTF-8 字节载荷上限。迁移须在离线窗口完成；日志保留、订阅、outbox 和外部副作用尚未实现。

对已批准 ext4 切片 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 的后续自审发现了上文所述的热日志回放顺序问题；修复已包含在当前头部并由 ext4 CI 覆盖。离线升级限制仍明确要求执行 `storage-init` 时停止所有写入者，因为旁路锁无法隔离已经打开 pilot-1 数据库的进程。当前证据仍是一次性 loop/QEMU，不是实物断电资格验证。

持久 outbox 与未知结果恢复仍仅为设计提案 [ADR-026 / PR #126](https://github.com/JayM0826/PAOS/pull/126)，当前头部 `99587da`。当前 PR CI [#49482565357](https://github.com/JayM0826/PAOS/actions/runs/49482565357) 与推送 CI [#49482558901](https://github.com/JayM0826/PAOS/actions/runs/49482558901) 均通过。provider/运行时边界、权限和撤权、可信时间、容量/保留、迁移及恢复证据仍是明确的实现门槛。没有修改 outbox 运行时代码或规范契约。89 项规范 CTS 仍全部为 `not_run`。

WP-020 C binary64 换算候选在 [PR #122](https://github.com/JayM0826/PAOS/pull/122) 开放，头部为 `3d1e2a8`。主机 UBSan 以及 ESP-IDF/FreeRTOS 和 Zephyr ESP32-S3 仿真任务均已通过 [Micro CI #49187460738](https://github.com/JayM0826/PAOS/actions/runs/49187460738)；Rust/规范 CI [#49187460729](https://github.com/JayM0826/PAOS/actions/runs/49187460729) 已在 x86_64 与 ARM64 通过。独立复审未发现候选规则、C 实现与共享向量不一致，但生产换算依赖调用方维持 `FE_TONEAREST`；只有向量测试会检查此模式，且仅在运行测试时检查。实体设备接入前，维护者须决定逐次调用强制核验模式，还是改用定点输入边界（[复审意见](https://github.com/JayM0826/PAOS/pull/122#issuecomment-7722907446)）。该契约仍未批准，没有实体开发板结果。

首台设备 WP-021 仍在 [PR #25](https://github.com/JayM0826/PAOS/pull/25) 进行设计评审，头部为 `8e7b3ac`。独立评审建议明确中断读取的处理（标记 `OUTCOME_UNKNOWN` 且不得重放物理读取）、采用有符号百分之一度线上值并固定绑定编码、检测可信时间丢失/回拨，以及为两种固件明确 flash 提交屏障（[评审意见](https://github.com/JayM0826/PAOS/pull/25#issuecomment-7720976174)）。这些仍是建议，未获批准为项目策略；设备入网和运行时代码尚未实现，仍需实体板故障证据。

以上仅是本地原型的部分证据。ext4 夹具和 QEMU 结果不构成真实物理断电资格验证。CTS-049 仍要求接近满盘并注入满盘及断电故障；89 项规范系统 CTS 仍全部为 `not_run`，REQ-045 尚未完成。

## Contributor README audit-page smoke, 2026-12-15

The English and Chinese READMEs now include the same fresh-database audit-pagination example. `tools/verify_readme_audit_pagination.py` runs the actual Rust CLI as separate processes, checks the simulated receipt, verifies page one contains audit sequences 1–2, derives the next cursor from the final returned sequence, and verifies page two contains sequence 3. It also confirms the demo consumed exactly one call. The script passed Python syntax checking and runs in both architecture jobs after the Rust build. Bilingual structure validation and `git diff --check` passed. On implementation head `b35003d`, push workflow [#49457820270](https://github.com/JayM0826/PAOS/actions/runs/49457820270) and PR workflow [#49457826868](https://github.com/JayM0826/PAOS/actions/runs/49457826868) passed the x86_64 and ARM64 Rust jobs, the ext4 fixture, and the specification/oracle checks. This verifies the contributor example; it does not mark any canonical CTS complete. [PR #127](https://github.com/JayM0826/PAOS/pull/127)

## README 贡献者审计分页检查，2026-12-15

英文与中文 README 现在包含相同的全新数据库审计分页示例。`tools/verify_readme_audit_pagination.py` 通过多个独立进程运行真实 Rust CLI，检查模拟回执，确认第一页包含序号 1–2 的审计记录，再从返回的最后一个序号派生下一页游标，并确认第二页包含序号 3；同时核对演示只消耗一次调用。脚本语法检查通过，并在 Rust 构建后的 x86_64 和 ARM64 任务中运行。双语结构校验和 `git diff --check` 均通过。实现头部 `b35003d` 的推送工作流 [#49457820270](https://github.com/JayM0826/PAOS/actions/runs/49457820270) 与 PR 工作流 [#49457826868](https://github.com/JayM0826/PAOS/actions/runs/49457826868) 均通过 x86_64/ARM64 Rust 任务、ext4 夹具及规范/oracle 检查。此验证只证明贡献者示例可运行，不代表任何规范 CTS 已完成。[PR #127](https://github.com/JayM0826/PAOS/pull/127)

The dated entries below preserve earlier evidence snapshots; where branch heads or run links differ, this current section is authoritative. 下方按日期保留历史证据；若分支头部或 CI 链接不同，应以本节最新记录为准。

## G1 roadmap status refresh, 2026-12-14

The English and Chinese G1 roadmap cells now distinguish validated local daemon slices, the open ext4 implementation, its stacked lifecycle-journal PR, and design-only component-removal/outbox proposals. They cite current evidence and retain offline-migration, retention, identity and full-CTS limitations. No runtime or canonical contract files changed. PR #124 head `47eee3d` passed Rust/spec/pilot CI [#918](https://github.com/JayM0826/PAOS/actions/runs/49351738294) and QEMU [#439](https://github.com/JayM0826/PAOS/actions/runs/49351738380); PR #125 head `a1c4e5e` passed CI [#922](https://github.com/JayM0826/PAOS/actions/runs/49355298524) and QEMU [#442](https://github.com/JayM0826/PAOS/actions/runs/49355298662). All 89 canonical system CTS remain `not_run`; CTS-049 and REQ-045 are incomplete.

中英文 G1 路线图现区分已验证的本地后台切片、开放中的 ext4 实现、堆叠其上的生命周期日志 PR，以及仅限设计讨论的组件移除/outbox 提案。条目引用当前验证证据，并保留离线迁移、保留策略、独立身份和完整 CTS 等未完成项。本次未修改运行时代码或规范契约。PR #124 头部 `47eee3d` 已通过 Rust/规范/原型 CI [#918](https://github.com/JayM0826/PAOS/actions/runs/49351738294) 和 QEMU [#439](https://github.com/JayM0826/PAOS/actions/runs/49351738380)；PR #125 头部 `a1c4e5e` 已通过 CI [#922](https://github.com/JayM0826/PAOS/actions/runs/49355298524) 和 QEMU [#442](https://github.com/JayM0826/PAOS/actions/runs/49355298662)。89 项规范系统 CTS 仍全部为 `not_run`；CTS-049 与 REQ-045 尚未完成。

## README and recruitment evidence refresh, 2026-12-14

The English and Chinese README storage/recovery section now includes the latest pre-marker ext4 crash/retry regression, current Rust/spec/pilot and dual-architecture QEMU evidence for PR #124, and the synchronized validation for lifecycle PR #125. The pinned bilingual recruitment issue #1 now reports those current heads and evidence while retaining the open review requests and limits. No runtime or canonical contract files changed. PR #124 head `47eee3d` passed CI [#918](https://github.com/JayM0826/PAOS/actions/runs/49351738294) (Rust workspace on x86_64/ARM64; physical ext4 fixture on x86_64) and QEMU [#439](https://github.com/JayM0826/PAOS/actions/runs/49351738380). PR #125 head `a1c4e5e` passed CI [#922](https://github.com/JayM0826/PAOS/actions/runs/49355298524) and QEMU [#442](https://github.com/JayM0826/PAOS/actions/runs/49355298662). Local bilingual, layout and diff checks passed. All 89 canonical system CTS remain `not_run`; CTS-049, REQ-045 and physical power-loss qualification remain incomplete.

中英文 README 的存储/恢复共建项现已记录初始化标记前的 ext4 崩溃/重试回归、PR #124 当前 Rust/规范/原型和双架构 QEMU 证据，以及生命周期 PR #125 同步后的验证。置顶双语招募帖 issue #1 也已更新当前分支头部与证据，同时保留开放评审任务和验证边界。本次未修改运行时代码或规范契约。PR #124 头部 `47eee3d` 已通过 CI [#918](https://github.com/JayM0826/PAOS/actions/runs/49351738294)（Rust 工作区在 x86_64/ARM64 通过；真实 ext4 夹具在 x86_64 通过）和 QEMU [#439](https://github.com/JayM0826/PAOS/actions/runs/49351738380)。PR #125 头部 `a1c4e5e` 已通过 CI [#922](https://github.com/JayM0826/PAOS/actions/runs/49355298524) 和 QEMU [#442](https://github.com/JayM0826/PAOS/actions/runs/49355298662)。本地双语、布局和 diff 检查通过。89 项规范系统 CTS 仍全部为 `not_run`；CTS-049、REQ-045 和实物断电资格验证仍未完成。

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
