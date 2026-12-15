# PAOS engineering roadmap

The canonical Gate numbering is **G0-G7** (v0.3 section 22), product Gates V0-V4 (section 30). The tasks below are implementation work packages, not new Gates or promises of delivery dates.

| Gate | Work package | Exit evidence | Current status |
| --- | --- | --- | --- |
| G0 | WP-000 verify bilingual spec; WP-001 Rust baseline & lock; WP-002 DTO/IDL/ADR/security review; WP-003 language evaluation design | Reproducible build, typed input/output, authorization matrix, reviewed risk and tests | Partial: Windows and Ubuntu Rust baseline passes; local method shapes checked, transport review and gate evidence open |
| G1 | WP-010 local mock; WP-011 daemon/authenticated IPC; WP-012 authority/registry/journal/outbox; WP-013 component lifecycle & quotas | Trusted local capability dispatch, positive and negative tests, persistence/recovery, safe component removal, no LLM needed | PILOT-001 passes. PRs #95, #97 and #99 cover the Linux mock daemon's startup guards, structured local transport errors and OS error classification. The optional, default-off two-account local mock profile is implemented in [PR #115](https://github.com/JayM0826/PAOS/pull/115); it checks the kernel peer UID before handshake and separates the service-owned database from a different unprivileged client UID. The service account and root remain trusted; production identity management and full system CTS remain open. Storage recovery is under review in [PR #124](https://github.com/JayM0826/PAOS/pull/124), current head `0061f76`, with dependent lifecycle journal [PR #125](https://github.com/JayM0826/PAOS/pull/125), synchronized head `5dacdcc`. PR #124 passes Rust/spec/pilot [CI](https://github.com/JayM0826/PAOS/actions/runs/49426829344) and dual-architecture [QEMU](https://github.com/JayM0826/PAOS/actions/runs/49426829329); #125 passes [CI](https://github.com/JayM0826/PAOS/actions/runs/49408430531) / [QEMU](https://github.com/JayM0826/PAOS/actions/runs/49408430394). The ext4 fixtures cover near-full ENOSPC cuts before and after SQLite commit and prove low-headroom recovery refuses writes until the operator completes recovery. This is partial CTS-049 evidence, not physical power-loss qualification. Component lifecycle/removal and retention remain open. All 89 canonical system CTS are `not_run`. |
| G2 | WP-020 Micro SDK and two ports; WP-021 device auth, transport & replay; WP-022 platform CTS | Same Micro Profile on ESP-IDF/FreeRTOS and Zephyr, behavior/safety evidence | [Shared C temperature result on both benches](profiles/micro/README.md); device auth and Micro CTS pending |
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
| G1 | 010 模拟；011 daemon/认证 IPC；012 权限/注册/journal/outbox；013 组件/配额 | 可信本地派发、正负测试、持久恢复、卸载，无需 LLM | PILOT-001 已通过。PR #95、#97、#99 覆盖 Linux 模拟后台启动防护、结构化本地传输错误及操作系统错误分类。默认关闭的本地模拟双账户配置已在 [PR #115](https://github.com/JayM0826/PAOS/pull/115) 实现：后台在握手前核验内核对端 UID，并将后台数据库与不同的普通客户端 UID 隔离；后台账户与 root 仍受信，生产身份管理及完整系统 CTS 仍待完成。存储恢复 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 当前文档头部为 `e0cc32e`（运行时/测试 `75ca2c2`）；依赖它的生命周期日志 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 已同步至 `5dacdcc`。两者的 Rust/规范/原型与双架构 QEMU 检查均通过：#124 [CI](https://github.com/JayM0826/PAOS/actions/runs/49408361206) / [QEMU](https://github.com/JayM0826/PAOS/actions/runs/49408361332)；#125 [CI](https://github.com/JayM0826/PAOS/actions/runs/49408430531) / [QEMU](https://github.com/JayM0826/PAOS/actions/runs/49408430394)。ext4 夹具覆盖 SQLite 提交前后的近满盘 ENOSPC 中断；这只是 CTS-049 局部证据，不构成实物断电资格验证。组件生命周期/卸载与保留策略仍开放；89 项规范系统 CTS 全部为 `not_run`。 |
| G2 | 020 Micro SDK/两个端口；021 认证/传输/防重放；022 平台 CTS | ESP-IDF/FreeRTOS 与 Zephyr 同规格行为、安全证据 | [两个台架共用 C 温度结果](profiles/micro/README.md)；设备认证及 Micro CTS 待做 |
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

The dependent [PR #125](https://github.com/JayM0826/PAOS/pull/125) is open at head `79ba4b4`, stacked on ext4 reserve/recovery [PR #124](https://github.com/JayM0826/PAOS/pull/124). Its latest change recomputes deterministic event IDs from domain, source stream and sequence during active event reads and snapshot inspection, rejecting mismatches. This detects inconsistent identifiers; it does not provide cryptographic tamper evidence. The pilot-2 to pilot-3 database migration requires all old writers stopped and the database offline until migration completes. The journal has no retention policy, subscriber API, outbox worker or external effects. Current-head Rust/spec/pilot CI [#49437755286](https://github.com/JayM0826/PAOS/actions/runs/49437755286) and dual-architecture QEMU [#49437755290](https://github.com/JayM0826/PAOS/actions/runs/49437755290) passed. This is partial G1/CTS-049 evidence; all 89 canonical system CTS remain `not_run`.

依赖的 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 当前头部为 `79ba4b4`，仍堆叠于 ext4 预留/恢复 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 之上。最新改动会在活动事件读取和快照检查时，根据域、来源流和序号重算确定性事件 ID，并拒绝不匹配项。这可以发现标识不一致，但不提供密码学防篡改证明。pilot-2 至 pilot-3 数据库迁移要求先停止所有旧写入者，并在迁移完成前保持数据库离线。该日志没有保留策略、订阅 API、outbox worker 或外部副作用。当前头部 Rust/规范/原型 CI [#49437755286](https://github.com/JayM0826/PAOS/actions/runs/49437755286) 与双架构 QEMU [#49437755290](https://github.com/JayM0826/PAOS/actions/runs/49437755290) 均已通过。这只是 G1/CTS-049 局部证据；89 项规范系统 CTS 仍全部为 `not_run`。
## Latest G1 storage and outbox status / G1 存储与 outbox 最新状态 (2026-12-15)

[PR #124](https://github.com/JayM0826/PAOS/pull/124) is open at head `0061f76`. Its dual-architecture QEMU checks cover near-full ext4 `ENOSPC` after SQLite commit but before receipt return, plus `ENOSPC` before the WAL commit record. A new physical-ext4 test proves that successful reserve recreation with insufficient recovery headroom leaves writes denied, including after disk space is freed until recovery commits. Recovery also checks the queued request, prior audit and receipt, one-charge retry, and fixture-only pressure-file cleanup. Current-head PR Rust/spec/pilot CI [#49426829344](https://github.com/JayM0826/PAOS/actions/runs/49426829344) and dual-architecture QEMU [#49426829329](https://github.com/JayM0826/PAOS/actions/runs/49426829329) passed; push CI [#49426823548](https://github.com/JayM0826/PAOS/actions/runs/49426823548) and QEMU [#49426823473](https://github.com/JayM0826/PAOS/actions/runs/49426823473) also passed. Its dependent lifecycle journal [PR #125](https://github.com/JayM0826/PAOS/pull/125) is open at synchronized head `5dacdcc`; PR Rust/spec/pilot CI [#49408430531](https://github.com/JayM0826/PAOS/actions/runs/49408430531) and dual-architecture QEMU [#49408430394](https://github.com/JayM0826/PAOS/actions/runs/49408430394) passed. These are partial CTS-049 checks. QEMU SIGKILL is not physical power-loss qualification; the sentinel only guards test-fixture cleanup, not production asset reclamation.

Durable outbox and unknown-outcome recovery remain design-only in [PR #126](https://github.com/JayM0826/PAOS/pull/126), current head `accd81b`. Its English and Chinese decision lists now align at 11 items and explicitly ask whether the fixed-mock provider ledger is shipped as an opt-in local runtime or remains test-only. No outbox runtime is approved. PR Rust/spec/pilot CI [#49414986167](https://github.com/JayM0826/PAOS/actions/runs/49414986167) and push CI [#49414977501](https://github.com/JayM0826/PAOS/actions/runs/49414977501) passed repository checks and Rust on x86_64/ARM64, including the physical ext4 fixture; these checks do not validate provider recovery policy. All 89 canonical CTS remain `not_run`.

[PR #124](https://github.com/JayM0826/PAOS/pull/124) 当前头部为 `0061f76`。双架构 QEMU 覆盖两种近满 ext4 `ENOSPC`：SQLite 提交后、回执返回前中断，以及 WAL 提交记录写入前中断。新增真实 ext4 用例证明预留重建成功但恢复余量不足时写入仍被拒绝；即使释放了磁盘空间，在恢复事务提交前仍不能写入。恢复还检查任务队列、原审计与回执、重试只扣额一次，以及仅清理测试夹具压力文件。当前头部 PR Rust/规范/原型 CI [#49426829344](https://github.com/JayM0826/PAOS/actions/runs/49426829344) 与双架构 QEMU [#49426829329](https://github.com/JayM0826/PAOS/actions/runs/49426829329) 均通过；推送 CI [#49426823548](https://github.com/JayM0826/PAOS/actions/runs/49426823548) 和 QEMU [#49426823473](https://github.com/JayM0826/PAOS/actions/runs/49426823473) 也通过。依赖的生命周期日志 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 仍开放，同步头部为 `5dacdcc`；PR Rust/规范/原型 CI [#49408430531](https://github.com/JayM0826/PAOS/actions/runs/49408430531) 和双架构 QEMU [#49408430394](https://github.com/JayM0826/PAOS/actions/runs/49408430394) 均通过。这些只是 CTS-049 局部检查；QEMU SIGKILL 不等于实物断电资格验证，哨兵只用于测试夹具清理，不证明生产资产回收。

持久 outbox 与未知结果恢复仍仅为 [PR #126](https://github.com/JayM0826/PAOS/pull/126) 中的设计提案，当前头部 `accd81b`。中英文决策清单现统一为 11 项，并明确要求决定固定模拟 provider ledger 是作为可选本地运行时交付，还是仅用于测试。尚未批准 outbox 运行时代码。PR Rust/规范/原型 CI [#49414986167](https://github.com/JayM0826/PAOS/actions/runs/49414986167) 和推送 CI [#49414977501](https://github.com/JayM0826/PAOS/actions/runs/49414977501) 已通过仓库检查及 x86_64/ARM64 Rust 检查，包含真实 ext4 夹具；这些检查不验证 provider 恢复策略。89 项规范 CTS 仍全部为 `not_run`。

## Latest ext4 TEMP and writer-race evidence / ext4 TEMP 与并发写入最新证据 (2026-12-15)

[PR #124](https://github.com/JayM0826/PAOS/pull/124) remains open at head `f0fd140`. Its physical ext4 fixture drives SQLite's file-backed TEMP database to real `SQLITE_FULL`, verifies automatic rollback (`autocommit=true`) and unchanged invocation/quota state, and confirms the store remains degraded/read-only after reopen. Separate cross-process checks exercise the reserve-release failure transition and recovery under the sidecar lock; both writers are rejected without creating a run or extra audit entry. A new WAL-pinned measurement records a 4 KiB net available-space drop for degraded admission with a 64 KiB reserve and 28 KiB for the recovery transaction with a 128 KiB reserve. The 512 KiB threshold applies only to this disposable 128 MiB loop-ext4 fixture, database state, and execution path; it is not a peak-write measurement, universal bound, or production reserve recommendation. PR Rust/spec/pilot CI [#49432641557](https://github.com/JayM0826/PAOS/actions/runs/49432641557), PR dual-architecture QEMU [#49432641498](https://github.com/JayM0826/PAOS/actions/runs/49432641498), push CI [#49432633878](https://github.com/JayM0826/PAOS/actions/runs/49432633878), and push QEMU [#49432633855](https://github.com/JayM0826/PAOS/actions/runs/49432633855) passed. This is partial CTS-049 evidence only: QEMU is not physical power-loss qualification, and all 89 canonical CTS remain `not_run`.

[PR #124](https://github.com/JayM0826/PAOS/pull/124) 仍开放，当前头部为 `f0fd140`。真实 ext4 夹具让 SQLite 文件型 TEMP 数据库遭遇真实 `SQLITE_FULL`，核实自动回滚（`autocommit=true`）、调用/配额未变化，并确认重开后继续降级只读。跨进程回归覆盖预留释放故障转换和旁路锁下的恢复；两个 writer 都被拒绝，未新建 run 或额外审计。新增 WAL 快照保护测量记录：64 KiB 预留容量下，降级准入路径净可用空间减少 4 KiB；128 KiB 预留容量下，恢复事务净减少 28 KiB。512 KiB 阈值仅适用于这份一次性 128 MiB loop ext4 夹具、数据库状态和运行路径；不代表过程峰值、通用上界或生产预留容量建议。PR Rust/规范/原型 CI [#49432641557](https://github.com/JayM0826/PAOS/actions/runs/49432641557)、PR 双架构 QEMU [#49432641498](https://github.com/JayM0826/PAOS/actions/runs/49432641498)、推送 CI [#49432633878](https://github.com/JayM0826/PAOS/actions/runs/49432633878) 和推送 QEMU [#49432633855](https://github.com/JayM0826/PAOS/actions/runs/49432633855) 均已通过。这只是 CTS-049 局部证据：QEMU 不构成真实物理断电资格验证，89 项规范 CTS 仍全部为 `not_run`。
