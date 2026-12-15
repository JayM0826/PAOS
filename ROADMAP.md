# PAOS engineering roadmap

## Latest G1 storage recovery measurements / G1 存储恢复测量进展 (2026-12-15)

The ext4 implementation [PR #124](https://github.com/JayM0826/PAOS/pull/124) remains open and unmerged. Its code/test head is [473e6b1](https://github.com/JayM0826/PAOS/commit/473e6b1a57cf22c3e3c1c4fb9225cfc91379617f), and its bilingual evidence/docs head is [3e915d9](https://github.com/JayM0826/PAOS/commit/3e915d961b9dfee4c888ae97fd2fca586ae8a0fa). The three-size disposable ext4 matrix artifacts are in [PR CI run #49606262826](https://github.com/JayM0826/PAOS/actions/runs/49606262826): Ubuntu 24.04 x86_64, kernel 7.0.0-1020-azure, default mount options; each job recorded 63 phase markers, 54 intervals and no trace-buffer loss. The 65,536-byte reserve was observed as 64, 32 and 16 allocated blocks with 1,024-, 2,048- and 4,096-byte filesystem blocks. Successful recovery-transaction windows reported about 24–28 KiB of gross block allocations. Current-head PR checks passed: [Rust/spec/pilot #49610146127](https://github.com/JayM0826/PAOS/actions/runs/49610146127) and [dual-architecture QEMU #49610146804](https://github.com/JayM0826/PAOS/actions/runs/49610146804). These marked-fixture observations omit some metadata/journal activity; they do not establish total peaks, universal bounds or production sizing. The 64 KiB reserve and 1 MiB recovery headroom remain candidates. [PR #125](https://github.com/JayM0826/PAOS/pull/125) remains an open local lifecycle journal stacked on #124. [PR #126](https://github.com/JayM0826/PAOS/pull/126) is design-only and does not authorize outbox runtime changes. All 89 canonical system CTS remain `not_run`; CTS-049 and physical power-loss qualification are incomplete.

ext4 实现 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 仍开放、未合并：代码/测试头部为 [473e6b1](https://github.com/JayM0826/PAOS/commit/473e6b1a57cf22c3e3c1c4fb9225cfc91379617f)，双语证据/文档头部为 [3e915d9](https://github.com/JayM0826/PAOS/commit/3e915d961b9dfee4c888ae97fd2fca586ae8a0fa)。三档一次性 ext4 矩阵工件见 [PR CI 运行 #49606262826](https://github.com/JayM0826/PAOS/actions/runs/49606262826)：Ubuntu 24.04 x86_64、内核 7.0.0-1020-azure、默认挂载选项；每档记录 63 个阶段标记、54 个区间且追踪缓冲区无丢失。65,536 字节预留在 1,024、2,048 和 4,096 字节文件系统块下，分别观测为 64、32 和 16 个已分配块。成功恢复事务窗口累计观察约 24–28 KiB 分配。当前头部 PR 检查已通过：[Rust/规范/原型 #49610146127](https://github.com/JayM0826/PAOS/actions/runs/49610146127) 与[双架构 QEMU #49610146804](https://github.com/JayM0826/PAOS/actions/runs/49610146804)。这些标记夹具数据未覆盖部分元数据/日志活动，不能证明总峰值、通用上界或生产容量。64 KiB 预留与 1 MiB 恢复余量仍是候选值。[PR #125](https://github.com/JayM0826/PAOS/pull/125) 仍是堆叠于 #124 之上的本地生命周期日志提案。[PR #126](https://github.com/JayM0826/PAOS/pull/126) 仅为设计提案，没有授权 outbox 运行时代码。89 项规范系统 CTS 仍全部为 `not_run`；CTS-049 与实物断电资格验证尚未完成。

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
| G1 | WP-010 local mock; WP-011 daemon/authenticated IPC; WP-012 authority/registry/journal/outbox; WP-013 component lifecycle & quotas | Trusted local capability dispatch, positive and negative tests, persistence/recovery, safe component removal, no LLM needed | PILOT-001 and the Linux mock daemon are implemented; PR #115 remains opt-in and local. PR #124 is open with the 1/2/4 KiB ext4 block matrix passing on one Ubuntu 24.04 kernel/default mount setup; candidate reserve/headroom remain unqualified. PR #125 is an open local journal stacked on #124. Outbox policy in #126 is design-only. Retention, component removal, CTS-049 and full system CTS remain open. |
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

The dependent [PR #125](https://github.com/JayM0826/PAOS/pull/125) is open at synchronized head [`b60e07b`](https://github.com/JayM0826/PAOS/commit/b60e07b077cd9f993be79c347aabcc955c78ebe0), stacked on PR #124. Active reads and snapshot inspection validate event IDs, stream continuity, event types, UTC timestamps, correlation IDs and object payloads capped at 2048 UTF-8 bytes. Current-head Rust/spec/pilot CI [#49594293120](https://github.com/JayM0826/PAOS/actions/runs/49594293120) and dual-architecture QEMU [#49594293033](https://github.com/JayM0826/PAOS/actions/runs/49594293033) passed. The synchronized stack includes the latest bilingual ext4 process-abort evidence. This is consistency validation, not cryptographic tamper evidence. Pilot-2 to pilot-3 migration requires all old writers stopped and the database offline until migration completes. The journal has no retention policy, subscriber API, outbox worker or external effects. All 89 canonical CTS remain `not_run`.

依赖的 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 当前开放，同步头部为 [`b60e07b`](https://github.com/JayM0826/PAOS/commit/b60e07b077cd9f993be79c347aabcc955c78ebe0)，堆叠在 PR #124 之上。活动读取与快照检查会核验事件 ID、日志连续性、事件类型、UTC 时间戳、关联 ID 和 2048 UTF-8 字节以内的对象载荷。当前头部 Rust/规范/原型 CI [#49594293120](https://github.com/JayM0826/PAOS/actions/runs/49594293120) 与双架构 QEMU [#49594293033](https://github.com/JayM0826/PAOS/actions/runs/49594293033) 均已通过，同步栈纳入最新双语 ext4 进程中止证据。这是数据一致性校验，不是密码学防篡改证明。pilot-2 升级至 pilot-3 要求停止所有旧写入者并保持数据库离线直至迁移完成。日志没有保留策略、订阅 API、outbox worker 或外部副作用。89 项规范 CTS 仍全部为 `not_run`。

## Latest G1 storage and outbox status / G1 存储与 outbox 最新状态 (2026-12-15)

[PR #124](https://github.com/JayM0826/PAOS/pull/124) is open at code/test head [473e6b1](https://github.com/JayM0826/PAOS/commit/473e6b1a57cf22c3e3c1c4fb9225cfc91379617f) and evidence/docs head [3e915d9](https://github.com/JayM0826/PAOS/commit/3e915d961b9dfee4c888ae97fd2fca586ae8a0fa). The block-size matrix and current CI results are summarized above. This remains disposable-fixture evidence: peak allocation across bounded writes/configurations, full metadata/journal activity and physical power-loss behavior are not qualified. Keep the reserve/headroom values as candidates.

The dependent local lifecycle journal [PR #125](https://github.com/JayM0826/PAOS/pull/125) is open at head [b60e07b](https://github.com/JayM0826/PAOS/commit/b60e07b077cd9f993be79c347aabcc955c78ebe0), stacked on #124. Active event reads and snapshot inspection validate event IDs, stream continuity, event types, RFC3339 UTC timestamps, correlation IDs and object payloads capped at 2,048 UTF-8 bytes. Pilot-2 to pilot-3 migration still requires stopping all old writers and keeping the database offline; the journal is local and has no external subscriber or outbox.

Durable external-effect recovery remains a design question in [PR #126](https://github.com/JayM0826/PAOS/pull/126); do not treat that proposal as approval for runtime outbox changes. Retention, component removal, CTS-049 and all 89 system CTS remain incomplete.

[PR #124](https://github.com/JayM0826/PAOS/pull/124) 当前代码/测试头部为 [473e6b1](https://github.com/JayM0826/PAOS/commit/473e6b1a57cf22c3e3c1c4fb9225cfc91379617f)，证据/文档头部为 [3e915d9](https://github.com/JayM0826/PAOS/commit/3e915d961b9dfee4c888ae97fd2fca586ae8a0fa)，均仍开放。块大小矩阵和当前 CI 结果见上文。证据仍来自一次性夹具：有界写入各路径的峰值、完整元数据/日志活动及实物断电行为尚未获得资格验证；预留与余量仍是候选值。

依赖的本地生命周期日志 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 仍开放，头部为 [b60e07b](https://github.com/JayM0826/PAOS/commit/b60e07b077cd9f993be79c347aabcc955c78ebe0)，堆叠于 #124。活动事件读取和快照检查会校验事件 ID、日志连续性、事件类型、RFC3339 UTC 时间戳、关联 ID，以及不超过 2,048 个 UTF-8 字节的对象载荷。pilot-2 升级至 pilot-3 仍要求停止全部旧写入者并保持数据库离线；该日志仅供本地使用，没有外部订阅者或 outbox。

持久化外部副作用的恢复仍是 [PR #126](https://github.com/JayM0826/PAOS/pull/126) 中的设计问题；该提案不代表批准 outbox 运行时代码。日志保留、组件卸载、CTS-049 和全部 89 项系统 CTS 仍未完成。

## Earlier ext4 TEMP and writer-race baseline / ext4 TEMP 与并发写入基线 (2026-12-15)

[PR #124](https://github.com/JayM0826/PAOS/pull/124) remains open at head `1fefdfa`. Its physical ext4 fixture drives SQLite's file-backed TEMP database to real `SQLITE_FULL`, verifies automatic rollback (`autocommit=true`) and unchanged invocation/quota/idempotency state, and confirms degraded read-only behavior after reopen. Recovery checks reserve and 1 MiB headroom under the stable lock before SQLite can replay a hot rollback journal, then checks again; low-space recovery leaves the journal unchanged and can be retried after space is freed. A test-only sampler records available bytes and allocated blocks at five reserve-recreation boundaries. On the disposable Ubuntu x86_64 ext4 fixture, `fallocate` moved available space from 85,803,008 to 85,737,472 bytes while allocating 65,536 bytes to the reserve; file sync, rename and directory sync showed no further decrease. This does not measure transient kernel peaks, marker/audit/WAL transaction costs, other ext4 configurations, or physical power loss. The prior WAL-pinned 4 KiB / 28 KiB net changes and 512 KiB fixture threshold remain fixture-specific; 64 KiB reserve and 1 MiB headroom are still candidates, not proven bounds. Code/test head `e7d9806` passed PR Rust/spec/pilot CI [#49518023482](https://github.com/JayM0826/PAOS/actions/runs/49518023482) and dual-architecture QEMU [#49518023457](https://github.com/JayM0826/PAOS/actions/runs/49518023457); push CI [#49518012988](https://github.com/JayM0826/PAOS/actions/runs/49518012988) and QEMU [#49518013043](https://github.com/JayM0826/PAOS/actions/runs/49518013043) passed. The documentation-only PR #124 head `1fefdfa` passed PR CI [#49520487784](https://github.com/JayM0826/PAOS/actions/runs/49520487784), push CI [#49520477988](https://github.com/JayM0826/PAOS/actions/runs/49520477988), and dual-architecture QEMU [#49520487771](https://github.com/JayM0826/PAOS/actions/runs/49520487771). `storage-init` still requires all writers stopped and the database offline because the sidecar lock cannot fence an already-open `pilot-1` process. All 89 canonical CTS remain `not_run`; CTS-049 is incomplete.

[PR #124](https://github.com/JayM0826/PAOS/pull/124) 仍开放，当前头部为 `1fefdfa`。真实 ext4 夹具让 SQLite 文件型 TEMP 数据库遭遇 `SQLITE_FULL`，核验自动回滚（`autocommit=true`）、调用/配额/幂等状态不变及重开后降级只读。恢复会在 SQLite 可能回放热回滚日志前，于稳定锁内核验预留与 1 MiB 余量，并在打开后再次检查；空间不足时日志保持不变，释放空间后可重试。测试专用采样器会在预留重建五个阶段记录可用字节数和已分配块。Ubuntu x86_64 一次性 ext4 夹具显示：`fallocate` 使可用空间从 85,803,008 字节变为 85,737,472 字节，预留分配 65,536 字节；文件同步、改名和目录同步没有额外空间下降。这不测量瞬时峰值、标记/审计/WAL 事务成本、其他 ext4 配置或实物断电。此前 WAL 快照保护的 4 KiB/28 KiB 净变化和 512 KiB 夹具阈值仍仅适用于特定测试；64 KiB 预留、1 MiB 余量仍是候选值，尚未证明为上界。代码/测试头部 `e7d9806` 已通过 PR Rust/规范/原型 CI [#49518023482](https://github.com/JayM0826/PAOS/actions/runs/49518023482) 和双架构 QEMU [#49518023457](https://github.com/JayM0826/PAOS/actions/runs/49518023457)；推送 CI [#49518012988](https://github.com/JayM0826/PAOS/actions/runs/49518012988) 与双架构 QEMU [#49518013043](https://github.com/JayM0826/PAOS/actions/runs/49518013043) 也已通过。仅文档头部 `1fefdfa` 已通过 PR CI [#49520487784](https://github.com/JayM0826/PAOS/actions/runs/49520487784)、推送 CI [#49520477988](https://github.com/JayM0826/PAOS/actions/runs/49520477988) 和双架构 QEMU [#49520487771](https://github.com/JayM0826/PAOS/actions/runs/49520487771)。`storage-init` 仍要求停止全部写入者并让数据库保持离线；89 项规范 CTS 仍全部为 `not_run`，CTS-049 尚未完成。
