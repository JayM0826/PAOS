# PAOS engineering roadmap

The canonical Gate numbering is **G0-G7** (v0.3 section 22), product Gates V0-V4 (section 30). The tasks below are implementation work packages, not new Gates or promises of delivery dates.

| Gate | Work package | Exit evidence | Current status |
| --- | --- | --- | --- |
| G0 | WP-000 verify bilingual spec; WP-001 Rust baseline & lock; WP-002 DTO/IDL/ADR/security review; WP-003 language evaluation design | Reproducible build, typed input/output, authorization matrix, reviewed risk and tests | Partial: Windows and Ubuntu Rust baseline passes; local method shapes checked, transport review and gate evidence open |
| G1 | WP-010 local mock; WP-011 daemon/authenticated IPC; WP-012 authority/registry/journal/outbox; WP-013 component lifecycle & quotas | Trusted local capability dispatch, positive and negative tests, persistence/recovery, safe component removal, no LLM needed | PILOT-001 passes. PRs #95, #97 and #99 cover the Linux mock daemon's startup guards, structured local transport errors and OS error classification. The optional, default-off two-account local mock profile is implemented in [PR #115](https://github.com/JayM0826/PAOS/pull/115); the service account and root remain trusted. Storage recovery [PR #124](https://github.com/JayM0826/PAOS/pull/124) is open at head `f199294`; current-head Rust/spec/pilot CI [#49447991138](https://github.com/JayM0826/PAOS/actions/runs/49447991138) and dual-architecture QEMU [#49447991049](https://github.com/JayM0826/PAOS/actions/runs/49447991049) passed. Its dependent lifecycle journal [PR #125](https://github.com/JayM0826/PAOS/pull/125) is open at head `35a6507`; current-head CI [#49465125235](https://github.com/JayM0826/PAOS/actions/runs/49465125235) and dual-architecture QEMU [#49465125251](https://github.com/JayM0826/PAOS/actions/runs/49465125251) passed. These fixtures provide partial CTS-049 evidence, not physical power-loss qualification. Retention and component removal remain open, and all 89 canonical system CTS are `not_run`. |
| G2 | WP-020 Micro SDK and two ports; WP-021 device auth, transport & replay; WP-022 platform CTS | Same Micro Profile on ESP-IDF/FreeRTOS and Zephyr, behavior/safety evidence | WP-020 binary64 conversion candidate [PR #122](https://github.com/JayM0826/PAOS/pull/122), head `3d1e2a8`, passes host UBSan and ESP32-S3 emulation on both RTOS benches; maintainer review and physical-board report remain open. Device authentication and Micro CTS are pending. |
| G3 | WP-030 Harness A/B; WP-031 model interface/egress; WP-032 runtime install & sandboxed Python; WP-033 Compute Manager | Replaceable Harness, bounded execution, sandbox escape tests, no secret access | [WP-030 offline clients and saved-plan scheduling](docs/WP-030-LOCAL-PLANS.md); independent Harness identity and isolation pending |
| G4 | WP-040 second Full & sync; WP-041 leases/fencing; WP-042 backup & device recovery | Recovery with distinct keys, partition/revocation and durable task ownership | [Local pilot snapshot export and inspection](docs/WP-042-LOCAL-SNAPSHOT.md); device recovery and sync planned |
| G5 | WP-050 family policy & sharing; WP-051 signed package distribution/removal & mock transactions; WP-052 open communication | Domain isolation, multi-approval, mock unknown-outcome reconciliation, community-compatible software | Planned |
| G6 | WP-060 independent QEMU image; WP-061 rootfs/init/update; WP-062 ARM board | Independent boot, failure rollback, reproducible image, security review | [Dual-architecture boot, x86_64 BIOS fallback and trial confirmation verified in QEMU](distribution/README.md). The container builder pins its Debian base digest and package snapshot; host runner versions are recorded. G6 remains in progress. |
| G7 | WP-070 BSP/suspend/resume; WP-071 PAD tiers/benchmarks; WP-072 production hardening/community/release | Measured power/compute/storage, pilot user feedback, safety and compliance before product claims | Planned |

## First issues in priority order

| ID | Task | Completion test | Owner |
| --- | --- | --- | --- |
| WP-001 | Compile current workspace, resolve and review lockfile, format and CI | `cargo test`, `cargo build`, `cargo clippy` pass with versions recorded; CLI smoke | Core maintainer |
| [WP-002](docs/WP-002-LOCAL-METHOD-REVIEW.md) | Resolve blockers in ADR-004/005/007/009/012/020, add IDL for minimal methods | Explicit request/response/error/auth context; conflict and migration cases; approved decisions | Spec & security maintainers |
| [WP-003](docs/WP-003-EVALUATION-PLAN.md) | Preregister language evaluation and review ADR-022 | Frozen fixtures, negative tests, model/harness/tool versions, budgets and target hardware; results not_run until actually executed | Spec & evaluation maintainers |
| WP-010 | Stabilize PILOT-001 without expanding privileges | All local vectors and durable/replay/concurrency/revoke tests actually pass | Core maintainer |
| WP-011 | Separate trusted daemon, local peer identity and protected storage | No caller-supplied identity trusted; bypass attempts fail; real policy tests | Security maintainer |
| WP-012 | Complete small G1 registry/authority/task and event journal; implement recovery/outbox | Crash and failure-path tests, no external effects until reviewed | Core maintainer |
| WP-013 | Component manifest/deployment & removal journal | Dependency and last-provider guards, user data retained, interrupted uninstall recovery | Component maintainer |
| WP-020 | Port minimal protocol to FreeRTOS/Zephyr | One shared Micro CTS on two targets; report memory and behavior | Platform maintainers |

## Product progression

V0: specification and local core; V1: assistant device prototype with independent boot, replaceable Harness, optional Python and dual Micro ports; V2: validated PAD product; V3: personal transaction main-device candidate; V4: general-purpose platform with mature open ecosystem. Price/value tiers remain independent of system Profile and security baseline. No production claims without measurements and review.

## Language rollout

Preserve G0-G7/V0-V4. G0/G1 Rust/SQL and Python validation; G2 C Micro; G3 Python reference harness, TypeScript second harness and cross-language SDK/optional runtimes; G4/G5 distributed services and native communication; G6/G7 platform/graphics/power. ADR-022 and `spec/language-matrix.json` define per-module choices; `spec/language-evaluation.json` specifies the planned comparison. No new gate sequence or implied completion.

---

# PAOS 研发路线图（中文）

沿用 v0.3 §22 G0–G7、§30 V0–V4；WP 是实施任务，不是新 Gate 或工期承诺。

| Gate | 工作包 | 退出证据 | 当前状态 |
|---|---|---|---|
| G0 | WP-000 双语规范；001 Rust/锁定；002 DTO/IDL/ADR/安全审查；003 语言评估 | 可复现构建、类型化输入输出、授权矩阵、审查风险与测试 | 部分；Windows 与 Ubuntu Rust 基线通过，候选方法结构已校验，传输评审及门槛证据待补 |
| G1 | 010 模拟；011 daemon/认证 IPC；012 权限/注册/journal/outbox；013 组件/配额 | 可信本地派发、正负测试、持久恢复、卸载，无需 LLM | PILOT-001 已通过。PR #95、#97、#99 覆盖 Linux 模拟后台启动防护、结构化本地传输错误及操作系统错误分类。默认关闭的本地模拟双账户配置已在 [PR #115](https://github.com/JayM0826/PAOS/pull/115) 实现；后台账户与 root 仍受信。存储恢复 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 当前开放，头部 `f199294`；当前头部 Rust/规范/原型 CI [#49447991138](https://github.com/JayM0826/PAOS/actions/runs/49447991138) 和双架构 QEMU [#49447991049](https://github.com/JayM0826/PAOS/actions/runs/49447991049) 已通过。依赖它的生命周期日志 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 当前开放，头部 `35a6507`；当前头部 CI [#49465125235](https://github.com/JayM0826/PAOS/actions/runs/49465125235) 与双架构 QEMU [#49465125251](https://github.com/JayM0826/PAOS/actions/runs/49465125251) 已通过。这些夹具只提供 CTS-049 局部证据，不构成实物断电资格验证。保留策略和组件卸载仍开放；89 项规范系统 CTS 全部为 `not_run`。 |
| G2 | 020 Micro SDK/两个端口；021 认证/传输/防重放；022 平台 CTS | ESP-IDF/FreeRTOS 与 Zephyr 同规格行为、安全证据 | WP-020 binary64 换算候选 [PR #122](https://github.com/JayM0826/PAOS/pull/122)，头部 `3d1e2a8`，已通过主机 UBSan 和两种 RTOS 的 ESP32-S3 仿真；仍待维护者评审和实体板报告。设备认证及 Micro CTS 待做。 |
| G3 | 030 Harness A/B；031 模型/外发；032 运行时安装/Python 沙箱；033 计算管理 | Harness 可替换、有限额执行、逃逸测试、无秘密访问 | [WP-030 离线客户端及已保存计划调度](docs/WP-030-LOCAL-PLANS.md)；独立 Harness 身份和隔离待做 |
| G4 | 040 第二 Full/同步；041 租约/fencing；042 备份/恢复 | 独立密钥恢复、分区/撤权、持久任务归属 | [本地试点快照导出和检查](docs/WP-042-LOCAL-SNAPSHOT.md)；设备恢复及同步待做 |
| G5 | 050 家庭策略/共享；051 签名分发/卸载/模拟交易；052 开放通信 | 域隔离、多方审批、未知交易对账、社区兼容 | 计划 |
| G6 | 060 独立 QEMU；061 rootfs/init/更新；062 ARM 板 | 独立启动、失败回滚、可复现镜像、安全审查 | [QEMU 已验证双架构独立启动、x86_64 BIOS 失败回退与健康槽确认](distribution/README.md)。容器构建器固定了 Debian 基础镜像摘要和软件包快照；宿主 runner 版本另行记录。G6 仍在进行。 |
| G7 | 070 BSP/休眠唤醒；071 PAD 分档/基准；072 生产加固/社区/发布 | 功耗/计算/存储实测、用户反馈、安全及合规 | 计划 |

## 优先任务
| ID | 任务 | 完成条件 | 负责角色 |
|---|---|---|---|
| WP-001 | 编译/审查锁文件/格式/CI | cargo test/build/clippy、CLI 冒烟及版本证据 | Core |
| [WP-002](docs/WP-002-LOCAL-METHOD-REVIEW.md) | 解决 ADR-004/005/007/009/012/020；最小 IDL | 请求/响应/错误/认证上下文、冲突和迁移、决策获批 | 规范与安全 |
| [WP-003](docs/WP-003-EVALUATION-PLAN.md) | 预注册评估、审查 ADR-022 | 固定样例、负向测试、模型/Harness/工具版本、预算、硬件；实测前 not_run | 规范与评估 |
| WP-010 | 稳定 PILOT-001，不扩权 | 向量、持久、重放、并发、撤权实际通过 | Core |
| WP-011 | 独立可信 daemon、对端身份、保护存储 | 不信客户端 ID，绕过失败，真实策略测试 | 安全 |
| WP-012 | G1 注册/权限/任务/事件日志、恢复/outbox | 崩溃/失败测试，审查前无外部副作用 | Core |
| WP-013 | 组件 manifest/deployment/卸载 journal | 依赖/最后提供者保护、保留资产、中断恢复 | 组件 |
| WP-020 | FreeRTOS/Zephyr 最小协议 | 两目标共享 Micro CTS，内存与行为证据 | 平台 |

V0 规范/本地核心；V1 独立启动助理机原型、可换 Harness、可选 Python、双 Micro；V2 实测 PAD；V3 事务主终端候选；V4 通用开放平台。价格与规格、安全独立，实测与审查前不宣称生产可用。

语言引入：G0/G1 Rust/SQL、Python 校验；G2 C Micro；G3 Python/TypeScript Harness、跨语言 SDK/可选运行时；G4/G5 分布式与通信；G6/G7 平台/图形/功耗。见 ADR-022 和矩阵/评估；不新设 Gate 或暗示已完成。

## Latest lifecycle-journal update / 生命周期日志最新进展 (2026-12-15)

The dependent [PR #125](https://github.com/JayM0826/PAOS/pull/125) is open at head `35a6507`, stacked on ext4 reserve/recovery [PR #124](https://github.com/JayM0826/PAOS/pull/124). Self-review fixed a snapshot format/source downgrade that could bypass lifecycle-table validation; inspection now enforces format/table pairing, validates event-ID bindings and stream continuity, and syncs the destination directory after snapshot publication. This detects inconsistent state; it is not cryptographic tamper evidence. Pilot-2 to pilot-3 migration requires all old writers stopped and the database offline until migration completes. The journal has no retention policy, subscriber API, outbox worker or external effects. Current-head Rust/spec/pilot CI [#49465125235](https://github.com/JayM0826/PAOS/actions/runs/49465125235), dual-architecture QEMU [#49465125251](https://github.com/JayM0826/PAOS/actions/runs/49465125251), and push checks [#49465117247](https://github.com/JayM0826/PAOS/actions/runs/49465117247) [#49465117182](https://github.com/JayM0826/PAOS/actions/runs/49465117182) passed. All 89 canonical CTS remain `not_run`.

依赖的 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 当前开放，头部为 `35a6507`，堆叠于 ext4 预留/恢复 [PR #124](https://github.com/JayM0826/PAOS/pull/124)。自审修复了快照格式/来源标签同时降级、绕过生命周期表核验的问题；检查现强制格式/表对应关系，验证事件 ID 绑定与流连续性，并在快照发布后同步目标目录。这能发现不一致，但不是密码学防篡改证明。pilot-2 升级至 pilot-3 要求停止所有旧写入者并保持数据库离线直至迁移完成。日志没有保留策略、订阅 API、outbox worker 或外部副作用。当前头部 Rust/规范/原型 CI [#49465125235](https://github.com/JayM0826/PAOS/actions/runs/49465125235)、双架构 QEMU [#49465125251](https://github.com/JayM0826/PAOS/actions/runs/49465125251) 与推送检查 [#49465117247](https://github.com/JayM0826/PAOS/actions/runs/49465117247) [#49465117182](https://github.com/JayM0826/PAOS/actions/runs/49465117182) 均已通过。89 项规范 CTS 仍全部为 `not_run`。

## Latest G1 storage and outbox status / G1 存储与 outbox 最新状态 (2026-12-15)

[PR #124](https://github.com/JayM0826/PAOS/pull/124) is open at current head `f199294`. The ext4 implementation and its recovery tests remain in this branch; the newest commit updates measurement documentation only. The fixture covers ENOSPC before the WAL commit record, after SQLite commit but before receipt return, low-headroom recovery refusal and retry after space is released. Current-head PR Rust/spec/pilot CI [#49447991138](https://github.com/JayM0826/PAOS/actions/runs/49447991138) and dual-architecture QEMU [#49447991049](https://github.com/JayM0826/PAOS/actions/runs/49447991049) passed; push Rust/spec/pilot CI [#49447985349](https://github.com/JayM0826/PAOS/actions/runs/49447985349) also passed. These are partial CTS-049 checks only; QEMU termination does not qualify physical power loss, and fixture cleanup does not implement production asset reclamation.

Its dependent lifecycle journal [PR #125](https://github.com/JayM0826/PAOS/pull/125) is open at synchronized head `35a6507`, stacked on #124. Self-review fixed a snapshot format/source downgrade that could bypass lifecycle-table validation; inspection now enforces format/table pairing, validates deterministic event IDs and continuity, and syncs the destination directory after publishing a snapshot. Current-head PR Rust/spec/pilot CI [#49465125235](https://github.com/JayM0826/PAOS/actions/runs/49465125235), dual-architecture QEMU [#49465125251](https://github.com/JayM0826/PAOS/actions/runs/49465125251), and push Rust/spec/pilot CI [#49465117247](https://github.com/JayM0826/PAOS/actions/runs/49465117247) passed. Pilot-2 to pilot-3 migration still requires old writers stopped and the database offline.

Durable outbox and unknown-outcome recovery remain design-only in [PR #126](https://github.com/JayM0826/PAOS/pull/126), current head `b0e3a8f`. Self-review aligned the English and Chinese pre-dispatch terminal-state mapping. Push CI [#49467041633](https://github.com/JayM0826/PAOS/actions/runs/49467041633) and PR CI [#49467047704](https://github.com/JayM0826/PAOS/actions/runs/49467047704) passed. The 11 owner decisions remain open, including whether the fixed-mock provider ledger ships as an opt-in runtime or remains test-only. No outbox runtime is approved; CI does not validate provider recovery policy. All 89 canonical CTS remain `not_run`.

[PR #124](https://github.com/JayM0826/PAOS/pull/124) 当前开放，头部为 `f199294`。ext4 实现与恢复测试仍在该分支；最新提交只更新测量说明。夹具覆盖 WAL 提交记录写入前、SQLite 提交后回执返回前的 ENOSPC，中断后余量不足时拒绝恢复，以及释放空间后的恢复重试。当前头部 PR Rust/规范/原型 CI [#49447991138](https://github.com/JayM0826/PAOS/actions/runs/49447991138) 和双架构 QEMU [#49447991049](https://github.com/JayM0826/PAOS/actions/runs/49447991049) 已通过；推送 Rust/规范/原型 CI [#49447985349](https://github.com/JayM0826/PAOS/actions/runs/49447985349) 也已通过。这些仅为 CTS-049 局部检查：QEMU 强停不能验证实物断电；测试夹具清理也没有实现生产资产回收。

依赖的生命周期日志 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 当前开放，已同步至头部 `35a6507`，并堆叠在 #124 之上。最新提交只同步基线；日志运行时代码提供状态与事件原子提交、确定性事件 ID 核验及连续性检查。当前头部 PR Rust/规范/原型 CI [#49465125235](https://github.com/JayM0826/PAOS/actions/runs/49465125235)、双架构 QEMU [#49465125251](https://github.com/JayM0826/PAOS/actions/runs/49465125251) 和推送 Rust/规范/原型 CI [#49465117247](https://github.com/JayM0826/PAOS/actions/runs/49465117247) 均已通过。pilot-2 升级至 pilot-3 仍要求停止旧写入者并保持数据库离线。

持久 outbox 与未知结果恢复仍仅为 [PR #126](https://github.com/JayM0826/PAOS/pull/126) 中的设计，当前头部 `b0e3a8f`。自审已对齐中英文“派发前”终态映射。推送 CI [#49467041633](https://github.com/JayM0826/PAOS/actions/runs/49467041633) 与 PR CI [#49467047704](https://github.com/JayM0826/PAOS/actions/runs/49467047704) 均通过。11 项所有者决策仍待评审，包括固定模拟 provider ledger 是随可选运行时交付还是仅用于测试。尚未批准 outbox 运行时代码；CI 通过不代表 provider 恢复策略已经验证。89 项规范 CTS 仍全部为 `not_run`。

## Latest ext4 TEMP and writer-race evidence / ext4 TEMP 与并发写入最新证据 (2026-12-15)

[PR #124](https://github.com/JayM0826/PAOS/pull/124) remains open at head `f199294`. Its physical ext4 fixture drives SQLite's file-backed TEMP database to real `SQLITE_FULL`, verifies automatic rollback (`autocommit=true`) and unchanged invocation/quota state, and confirms the store remains degraded/read-only after reopen. Separate cross-process checks exercise the reserve-release failure transition and recovery under the sidecar lock; both writers are rejected without creating a run or extra audit entry. A new WAL-pinned measurement records a 4 KiB net available-space drop for degraded admission with a 64 KiB reserve and 28 KiB for the recovery transaction with a 128 KiB reserve. The 512 KiB threshold applies only to this disposable 128 MiB loop-ext4 fixture, database state, and execution path; it is not a peak-write measurement, universal bound, or production reserve recommendation. PR Rust/spec/pilot CI [#49447991138](https://github.com/JayM0826/PAOS/actions/runs/49447991138), PR dual-architecture QEMU [#49447991049](https://github.com/JayM0826/PAOS/actions/runs/49447991049) passed. Self-review found no additional high-confidence defect in this storage path; `storage-init` still requires every writer stopped and the database offline because the sidecar lock cannot fence an already-open `pilot-1` process. This is partial CTS-049 evidence only: QEMU is not physical power-loss qualification, and all 89 canonical CTS remain `not_run`.

[PR #124](https://github.com/JayM0826/PAOS/pull/124) 仍开放，当前头部为 `f199294`。真实 ext4 夹具让 SQLite 文件型 TEMP 数据库遭遇真实 `SQLITE_FULL`，核实自动回滚（`autocommit=true`）、调用/配额未变化，并确认重开后继续降级只读。跨进程回归覆盖预留释放故障转换和旁路锁下的恢复；两个 writer 都被拒绝，未新建 run 或额外审计。新增 WAL 快照保护测量记录：64 KiB 预留容量下，降级准入路径净可用空间减少 4 KiB；128 KiB 预留容量下，恢复事务净减少 28 KiB。512 KiB 阈值仅适用于这份一次性 128 MiB loop ext4 夹具、数据库状态和运行路径；不代表过程峰值、通用上界或生产预留容量建议。PR Rust/规范/原型 CI [#49447991138](https://github.com/JayM0826/PAOS/actions/runs/49447991138)、PR 双架构 QEMU [#49447991049](https://github.com/JayM0826/PAOS/actions/runs/49447991049)。ext4 自审没有发现新的高置信度缺陷；执行 `storage-init` 仍须停止全部写入者并保持数据库离线，因为旁路锁无法隔离已打开的 `pilot-1` 进程。这只是 CTS-049 局部证据：QEMU 不构成真实物理断电资格验证，89 项规范 CTS 仍全部为 `not_run`。
