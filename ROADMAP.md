# PAOS engineering roadmap

The canonical Gate numbering is **G0-G7** (v0.3 section 22), product Gates V0-V4 (section 30). The tasks below are implementation work packages, not new Gates or promises of delivery dates.

| Gate | Work package | Exit evidence | Current status |
| --- | --- | --- | --- |
| G0 | WP-000 verify bilingual spec; WP-001 Rust baseline & lock; WP-002 DTO/IDL/ADR/security review; WP-003 language evaluation design | Reproducible build, typed input/output, authorization matrix, reviewed risk and tests | Partial: Windows and Ubuntu Rust baseline passes; local method shapes checked, transport review and gate evidence open |
| G1 | WP-010 local mock; WP-011 daemon/authenticated IPC; WP-012 authority/registry/journal/outbox; WP-013 component lifecycle & quotas | Trusted local capability dispatch, positive and negative tests, persistence/recovery, safe component removal, no LLM needed | PILOT-001 passes. PRs #95, #97 and #99 cover the Linux mock daemon's startup guards, structured local transport errors and OS error classification. The optional, default-off two-account local mock profile is implemented in [PR #115](https://github.com/JayM0826/PAOS/pull/115); the service account and root remain trusted. Storage recovery [PR #124](https://github.com/JayM0826/PAOS/pull/124) is open at head `6cdbc64`; current-head PR Rust/spec/pilot CI [#49488322234](https://github.com/JayM0826/PAOS/actions/runs/49488322234) and dual-architecture QEMU [#49488322200](https://github.com/JayM0826/PAOS/actions/runs/49488322200) passed, including hot-journal preflight refusal/retry. Its dependent lifecycle journal [PR #125](https://github.com/JayM0826/PAOS/pull/125) is open at head `626799c`, stacked on #124; current-head PR Rust/spec/pilot CI [#49506448750](https://github.com/JayM0826/PAOS/actions/runs/49506448750) and dual-architecture QEMU [#49506448802](https://github.com/JayM0826/PAOS/actions/runs/49506448802) passed, including event-envelope validation regressions. These fixtures provide partial CTS-049 evidence, not physical power-loss qualification. Retention, outbox policy and component removal remain open, and all 89 canonical system CTS are `not_run`. |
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
| G1 | 010 模拟；011 daemon/认证 IPC；012 权限/注册/journal/outbox；013 组件/配额 | 可信本地派发、正负测试、持久恢复、卸载，无需 LLM | PILOT-001 已通过。PR #95、#97、#99 覆盖 Linux 模拟后台启动防护、结构化本地传输错误及操作系统错误分类。默认关闭的本地模拟双账户配置已在 [PR #115](https://github.com/JayM0826/PAOS/pull/115) 实现；后台账户与 root 仍受信。存储恢复 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 当前开放，头部 `6cdbc64`；当前头部 PR Rust/规范/原型 CI [#49488322234](https://github.com/JayM0826/PAOS/actions/runs/49488322234) 和双架构 QEMU [#49488322200](https://github.com/JayM0826/PAOS/actions/runs/49488322200) 已通过，包含热日志恢复预检拒绝/重试。依赖它的生命周期日志 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 当前开放，头部 `626799c` 并堆叠于 #124；当前头部 PR Rust/规范/原型 CI [#49506448750](https://github.com/JayM0826/PAOS/actions/runs/49506448750) 和双架构 QEMU [#49506448802](https://github.com/JayM0826/PAOS/actions/runs/49506448802) 已通过，包含事件信封校验回归。这些夹具只提供 CTS-049 局部证据，不构成实物断电资格验证。保留策略、outbox 策略和组件卸载仍开放；89 项规范系统 CTS 全部为 `not_run`。 |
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

The dependent [PR #125](https://github.com/JayM0826/PAOS/pull/125) is open at head `626799c`, stacked on ext4 reserve/recovery [PR #124](https://github.com/JayM0826/PAOS/pull/124) at head `6cdbc64`. A follow-up self-review found that malformed RFC3339 timestamps, non-object payloads and payloads above 2048 bytes could pass snapshot inspection; active event reads and snapshot inspection now share envelope validation for event type, UTC timestamp, correlation ID and object payloads capped at 2048 bytes, alongside event-ID and continuity checks. This is consistency validation, not cryptographic tamper evidence. Pilot-2 to pilot-3 migration requires all old writers stopped and the database offline until migration completes. The journal has no retention policy, subscriber API, outbox worker or external effects. Code/test-head Rust/spec/pilot CI [#49506448750](https://github.com/JayM0826/PAOS/actions/runs/49506448750) and dual-architecture QEMU [#49506448802](https://github.com/JayM0826/PAOS/actions/runs/49506448802) passed. All 89 canonical CTS remain `not_run`.

依赖的 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 当前开放，头部为 `626799c`，堆叠于头部 `6cdbc64` 的 ext4 预留/恢复 [PR #124](https://github.com/JayM0826/PAOS/pull/124)。后续自审发现格式错误的 RFC3339 时间戳、非对象载荷及超过 2048 字节的载荷可能通过快照检查；现由活动事件读取和快照检查共用信封校验器，核对事件类型、UTC 时间戳、关联 ID、对象载荷及 2048 字节长度上限，并继续检查事件 ID 和连续性。这是数据一致性校验，不是密码学防篡改证明。pilot-2 升级至 pilot-3 要求停止所有旧写入者并保持数据库离线直至迁移完成。日志没有保留策略、订阅 API、outbox worker 或外部副作用。当前代码/测试头部 Rust/规范/原型 CI [#49506448750](https://github.com/JayM0826/PAOS/actions/runs/49506448750) 和双架构 QEMU [#49506448802](https://github.com/JayM0826/PAOS/actions/runs/49506448802) 已通过。89 项规范 CTS 仍全部为 `not_run`。

## Latest G1 storage and outbox status / G1 存储与 outbox 最新状态 (2026-12-15)

[PR #124](https://github.com/JayM0826/PAOS/pull/124) is open at current head `6cdbc64`. Its ext4 fixture covers ENOSPC before the WAL commit record, after SQLite commit but before receipt return, and low-headroom recovery refusal/retry. Latest self-review fixed a recovery-order issue: SQLite's hot rollback journal could be replayed on read-write open before the reserve/headroom preflight. Recovery now checks reserve and 1 MiB headroom under the stable lock before read-write open and rechecks afterward. PR Rust/spec/pilot CI [#49488322234](https://github.com/JayM0826/PAOS/actions/runs/49488322234) and dual-architecture QEMU [#49488322200](https://github.com/JayM0826/PAOS/actions/runs/49488322200) passed. These are partial CTS-049 checks only; QEMU termination does not qualify physical power loss, and fixture cleanup does not implement production asset reclamation.

Its dependent lifecycle journal [PR #125](https://github.com/JayM0826/PAOS/pull/125) is open at synchronized head `626799c`, stacked on #124. Self-review fixed a snapshot format/source downgrade and event-envelope gaps: active reads and snapshot inspection now validate event IDs, stream continuity, event types, RFC3339 UTC timestamps, correlation IDs and object payloads capped at 2048 bytes. The PR Rust/spec/pilot CI [#49506448750](https://github.com/JayM0826/PAOS/actions/runs/49506448750) and dual-architecture QEMU [#49506448802](https://github.com/JayM0826/PAOS/actions/runs/49506448802) passed. Pilot-2 to pilot-3 migration still requires old writers stopped and the database offline.

Durable outbox and unknown-outcome recovery remain design-only in [PR #126](https://github.com/JayM0826/PAOS/pull/126), current head `99587da`. Its current PR CI [#49482565357](https://github.com/JayM0826/PAOS/actions/runs/49482565357) and push CI [#49482558901](https://github.com/JayM0826/PAOS/actions/runs/49482558901) passed. The owner decisions remain open, including whether the fixed-mock provider ledger ships as an opt-in runtime or remains test-only. No outbox runtime is approved; CI does not validate provider recovery policy. All 89 canonical CTS remain `not_run`.

[PR #124](https://github.com/JayM0826/PAOS/pull/124) 当前开放，头部为 `6cdbc64`。ext4 夹具覆盖 WAL 提交记录写入前、SQLite 提交后回执返回前的 ENOSPC，以及余量不足时拒绝恢复和释放空间后重试。最新自审修复恢复顺序问题：SQLite 可能在读写打开时、预留/余量检查前回放热日志。现于稳定锁内先检查预留和 1 MiB 余量，再读写打开，之后复查。PR Rust/规范/原型 CI [#49488322234](https://github.com/JayM0826/PAOS/actions/runs/49488322234) 和双架构 QEMU [#49488322200](https://github.com/JayM0826/PAOS/actions/runs/49488322200) 已通过。这些仅为 CTS-049 局部检查：QEMU 强停不能验证实物断电；测试夹具清理也没有实现生产资产回收。

依赖的生命周期日志 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 当前开放，已同步至头部 `626799c` 并堆叠在 #124 之上。自审修复快照格式降级和事件信封校验缺口；活动读取/快照检查会核验事件 ID、连续性、事件类型、RFC3339 UTC 时间戳、关联 ID 和对象载荷（上限 2048 字节）。当前文档头部 PR Rust/规范/原型 CI [#49506448750](https://github.com/JayM0826/PAOS/actions/runs/49506448750) 和双架构 QEMU [#49506448802](https://github.com/JayM0826/PAOS/actions/runs/49506448802) 已通过。pilot-2 升级至 pilot-3 仍要求停止旧写入者并保持数据库离线。

持久 outbox 与未知结果恢复仍仅为 [PR #126](https://github.com/JayM0826/PAOS/pull/126) 中的设计，当前头部 `99587da`。双语状态、安全和存储门槛已通过推送 CI [#49482558901](https://github.com/JayM0826/PAOS/actions/runs/49482558901) 与 PR CI [#49482565357](https://github.com/JayM0826/PAOS/actions/runs/49482565357)。所有者决策仍待评审，包括固定模拟 provider ledger 是随可选运行时交付还是仅用于测试。尚未批准 outbox 运行时代码；CI 通过不代表 provider 恢复策略已经验证。89 项规范 CTS 仍全部为 `not_run`。

## Latest ext4 TEMP and writer-race evidence / ext4 TEMP 与并发写入最新证据 (2026-12-15)

[PR #124](https://github.com/JayM0826/PAOS/pull/124) remains open at head `1fefdfa`. Its physical ext4 fixture drives SQLite's file-backed TEMP database to real `SQLITE_FULL`, verifies automatic rollback (`autocommit=true`) and unchanged invocation/quota/idempotency state, and confirms degraded read-only behavior after reopen. Recovery checks reserve and 1 MiB headroom under the stable lock before SQLite can replay a hot rollback journal, then checks again; low-space recovery leaves the journal unchanged and can be retried after space is freed. A test-only sampler records available bytes and allocated blocks at five reserve-recreation boundaries. On the disposable Ubuntu x86_64 ext4 fixture, `fallocate` moved available space from 85,803,008 to 85,737,472 bytes while allocating 65,536 bytes to the reserve; file sync, rename and directory sync showed no further decrease. This does not measure transient kernel peaks, marker/audit/WAL transaction costs, other ext4 configurations, or physical power loss. The prior WAL-pinned 4 KiB / 28 KiB net changes and 512 KiB fixture threshold remain fixture-specific; 64 KiB reserve and 1 MiB headroom are still candidates, not proven bounds. Code/test head `e7d9806` passed PR Rust/spec/pilot CI [#49518023482](https://github.com/JayM0826/PAOS/actions/runs/49518023482) and dual-architecture QEMU [#49518023457](https://github.com/JayM0826/PAOS/actions/runs/49518023457); push CI [#49518012988](https://github.com/JayM0826/PAOS/actions/runs/49518012988) and QEMU [#49518013043](https://github.com/JayM0826/PAOS/actions/runs/49518013043) passed. The current documentation-only PR #124 head is being revalidated. `storage-init` still requires all writers stopped and the database offline because the sidecar lock cannot fence an already-open `pilot-1` process. All 89 canonical CTS remain `not_run`; CTS-049 is incomplete.

[PR #124](https://github.com/JayM0826/PAOS/pull/124) 仍开放，当前头部为 `1fefdfa`。真实 ext4 夹具让 SQLite 文件型 TEMP 数据库遭遇 `SQLITE_FULL`，核验自动回滚（`autocommit=true`）、调用/配额/幂等状态不变及重开后降级只读。恢复会在 SQLite 可能回放热回滚日志前，于稳定锁内核验预留与 1 MiB 余量，并在打开后再次检查；空间不足时日志保持不变，释放空间后可重试。测试专用采样器会在预留重建五个阶段记录可用字节数和已分配块。Ubuntu x86_64 一次性 ext4 夹具显示：`fallocate` 使可用空间从 85,803,008 字节变为 85,737,472 字节，预留分配 65,536 字节；文件同步、改名和目录同步没有额外空间下降。这不测量瞬时峰值、标记/审计/WAL 事务成本、其他 ext4 配置或实物断电。此前 WAL 快照保护的 4 KiB/28 KiB 净变化和 512 KiB 夹具阈值仍仅适用于特定测试；64 KiB 预留、1 MiB 余量仍是候选值，尚未证明为上界。代码/测试头部 `e7d9806` 已通过 PR Rust/规范/原型 CI [#49518023482](https://github.com/JayM0826/PAOS/actions/runs/49518023482) 和双架构 QEMU [#49518023457](https://github.com/JayM0826/PAOS/actions/runs/49518023457)；推送 CI [#49518012988](https://github.com/JayM0826/PAOS/actions/runs/49518012988) 与双架构 QEMU [#49518013043](https://github.com/JayM0826/PAOS/actions/runs/49518013043) 也已通过。当前仅文档头部正在重跑检查。`storage-init` 仍要求停止全部写入者并让数据库保持离线；89 项规范 CTS 仍全部为 `not_run`，CTS-049 尚未完成。
