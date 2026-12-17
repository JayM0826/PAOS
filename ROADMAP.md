# PAOS engineering roadmap

## Latest G1 storage recovery measurements / G1 存储恢复测量进展 (2026-12-17)

Approved ext4-reserve-v2 [PR #124](https://github.com/JayM0826/PAOS/pull/124) remains open at head `b334ad8`. Its durable `storage.write_intent=active` stays set throughout each protected application transaction and is cleared in a separate FULL-synchronous autocommit update only after SQLite reports the application commit succeeded. Failed or ambiguous application commits keep new processes read-only; a crash between application commit and cleanup also requires explicit recovery with a fresh ID. Rust/spec/pilot/ext4 PR CI [#50020298040](https://github.com/JayM0826/PAOS/actions/runs/50020298040) and dual-architecture QEMU [#50020298055](https://github.com/JayM0826/PAOS/actions/runs/50020298055) passed, including 1, 2 and 4 KiB ext4 fixtures.

Measurement [PR #128](https://github.com/JayM0826/PAOS/pull/128) remains open at synced head `c22b72b` on #124 head `b334ad8`. Its current Rust/spec/pilot and three paired ext4 jobs passed [PR CI #50024763805](https://github.com/JayM0826/PAOS/actions/runs/50024763805); push Rust/spec/pilot [#50024754792](https://github.com/JayM0826/PAOS/actions/runs/50024754792) and dual-architecture QEMU [#50024754606](https://github.com/JayM0826/PAOS/actions/runs/50024754606) also passed. Each block-size pair ran both mount profiles on the same runner/kernel. All six summaries report 63 markers, 54 intervals and no trace loss. The traces omit some filesystem metadata/journal activity and do not establish total peaks, general `noatime` effects, or production sizing; the 64 KiB reserve and 1 MiB headroom remain candidates. Physical power-loss/controller-cache behavior and CTS-049 remain unqualified; all 89 canonical system CTS remain `not_run`.

获批的 ext4-reserve-v2 [PR #124](https://github.com/JayM0826/PAOS/pull/124) 仍开放，头部为 `b334ad8`。每项受保护的应用事务期间，持久化的 `storage.write_intent=active` 都会保持不变；只有 SQLite 报告应用提交成功后，才通过独立的 FULL 同步自动提交更新清除。应用提交失败或结果不确定时，新进程会只读启动；若进程在应用提交与清除意图之间退出，也须使用新的 ID 显式恢复。Rust/规范/原型/ext4 PR CI [#50020298040](https://github.com/JayM0826/PAOS/actions/runs/50020298040) 与双架构 QEMU [#50020298055](https://github.com/JayM0826/PAOS/actions/runs/50020298055) 已通过，覆盖 1、2、4 KiB ext4 夹具。

测量 [PR #128](https://github.com/JayM0826/PAOS/pull/128) 仍开放，已同步至头部 `c22b72b`，基于 #124 头部 `b334ad8`。当前 Rust/规范/原型与三个配对 ext4 任务已通过 [PR CI #50024763805](https://github.com/JayM0826/PAOS/actions/runs/50024763805)；推送 Rust/规范/原型 [#50024754792](https://github.com/JayM0826/PAOS/actions/runs/50024754792) 及双架构 QEMU [#50024754606](https://github.com/JayM0826/PAOS/actions/runs/50024754606) 也已通过。每种块大小都在同一 runner/内核上测试两种挂载配置；六份汇总均报告 63 个标记、54 个区间且无追踪丢失。追踪未覆盖部分文件系统元数据/日志活动，不能证明总峰值、`noatime` 一般影响或生产容量；64 KiB 预留与 1 MiB 余量仍为候选值。实物断电/控制器缓存行为与 CTS-049 尚未获资格验证；89 项规范系统 CTS 仍全部为 `not_run`。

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
| G1 | WP-010 local mock; WP-011 daemon/authenticated IPC; WP-012 authority/registry/journal/outbox; WP-013 component lifecycle & quotas | Trusted local capability dispatch, positive and negative tests, persistence/recovery, safe component removal, no LLM needed | PILOT-001 passes. PRs #95, #97 and #99 cover the local Linux mock daemon; the optional two-account profile is in PR #115. Ext4-reserve-v2 PR #124 remains open at head b334ad8. Its durable write intent now stays active through the application transaction and is cleared only after a reported-successful commit; failed/ambiguous commits remain fenced. Rust/spec/pilot/ext4 and dual-architecture QEMU CI [#50020298040](https://github.com/JayM0826/PAOS/actions/runs/50020298040), [#50020298055](https://github.com/JayM0826/PAOS/actions/runs/50020298055) passed. Measurement PR #128 is synced at c22b72b on #124; current Rust/spec/pilot/ext4 [#50024763805](https://github.com/JayM0826/PAOS/actions/runs/50024763805) and push QEMU [#50024754606](https://github.com/JayM0826/PAOS/actions/runs/50024754606) passed. Lifecycle journal PR #125 is synced at f79bbad (code/test 520a933); current Rust/spec/pilot/ext4 and QEMU [#50024714989](https://github.com/JayM0826/PAOS/actions/runs/50024714989), [#50024715191](https://github.com/JayM0826/PAOS/actions/runs/50024715191) passed, as did push Rust/QEMU [#50024700390](https://github.com/JayM0826/PAOS/actions/runs/50024700390), [#50024700369](https://github.com/JayM0826/PAOS/actions/runs/50024700369). These disposable fixtures are partial CTS-049 evidence, not physical power-loss qualification or production sizing. Retention, outbox policy and component removal remain open; all 89 canonical system CTS are not_run. |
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

## Latest lifecycle-journal update / 生命周期日志最新进展 (2026-12-16)

The dependent [PR #125](https://github.com/JayM0826/PAOS/pull/125) remains open at synced head `f79bbad` (code/test head `520a933`) on current ext4 base `b334ad8`. Lifecycle transitions and event appends share SQLite transactions; active reads and snapshots validate event identity, stream continuity, UTC timestamps, correlation IDs and the 2048-byte payload cap. Current PR Rust/spec/pilot and QEMU [#50024714989](https://github.com/JayM0826/PAOS/actions/runs/50024714989), [#50024715191](https://github.com/JayM0826/PAOS/actions/runs/50024715191), plus push Rust/QEMU [#50024700390](https://github.com/JayM0826/PAOS/actions/runs/50024700390), [#50024700369](https://github.com/JayM0826/PAOS/actions/runs/50024700369) passed. This is consistency validation, not cryptographic tamper evidence. Migration requires stopping every old writer and keeping the database offline until completion. The journal has no retention policy, subscriber API, outbox worker or external effects; all 89 canonical CTS remain `not_run`.

依赖的 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 仍开放，已同步头部 `f79bbad`（代码/测试头部 `520a933`），基于当前 ext4 头部 `b334ad8`。生命周期状态转移与事件追加在同一 SQLite 事务提交；活动读取和快照会核验事件身份、日志连续性、UTC 时间戳、关联 ID 及 2048 字节载荷上限。当前 PR Rust/规范/原型与 QEMU [#50024714989](https://github.com/JayM0826/PAOS/actions/runs/50024714989)、[#50024715191](https://github.com/JayM0826/PAOS/actions/runs/50024715191)，以及推送 Rust/QEMU [#50024700390](https://github.com/JayM0826/PAOS/actions/runs/50024700390)、[#50024700369](https://github.com/JayM0826/PAOS/actions/runs/50024700369) 均已通过。这是数据一致性验证，不是密码学防篡改证明。迁移要求停止所有旧写入者，并保持数据库离线直至完成。该日志没有保留策略、订阅 API、outbox worker 或外部副作用；89 项规范系统 CTS 仍全部为 `not_run`。

## Latest G1 storage and outbox status / G1 存储与 outbox 最新状态 (2026-12-16)

PR #124 remains open at ext4-reserve-v2 head `b334ad8`; Rust/spec/pilot/ext4 and dual-architecture QEMU passed [#50020298040](https://github.com/JayM0826/PAOS/actions/runs/50020298040), [#50020298055](https://github.com/JayM0826/PAOS/actions/runs/50020298055). Its write-intent fence now remains active through the protected transaction and clears only after SQLite reports successful commit. Dependent PRs #125 and #128 are synced to this head and their current CI passed. The reserve and headroom remain candidates; peak allocation, metadata/journal coverage and physical power-loss behavior remain unqualified. Durable external-effect recovery is still design-only in [PR #126](https://github.com/JayM0826/PAOS/pull/126). Retention, component removal, CTS-049 and all 89 system CTS remain incomplete.

PR #124 的 ext4-reserve-v2 头部 `b334ad8` 仍开放；Rust/规范/原型/ext4 与双架构 QEMU 已通过 [#50020298040](https://github.com/JayM0826/PAOS/actions/runs/50020298040)、[#50020298055](https://github.com/JayM0826/PAOS/actions/runs/50020298055)。写入意图现在会在受保护事务期间持续 active，只在 SQLite 报告提交成功后清除。依赖的 PR #125、#128 已同步到该基线，当前检查均已通过。预留和余量仍为候选值，峰值分配、元数据/日志覆盖及实物断电行为尚未获资格验证。外部副作用的持久恢复仍仅是 [PR #126](https://github.com/JayM0826/PAOS/pull/126) 中的设计提案。保留策略、组件卸载、CTS-049 和全部 89 项规范系统 CTS 仍未完成。

## Earlier ext4 TEMP and writer-race baseline / ext4 TEMP 与并发写入基线 (2026-12-15)

[PR #124](https://github.com/JayM0826/PAOS/pull/124) remains open at head `1fefdfa`. Its physical ext4 fixture drives SQLite's file-backed TEMP database to real `SQLITE_FULL`, verifies automatic rollback (`autocommit=true`) and unchanged invocation/quota/idempotency state, and confirms degraded read-only behavior after reopen. Recovery checks reserve and 1 MiB headroom under the stable lock before SQLite can replay a hot rollback journal, then checks again; low-space recovery leaves the journal unchanged and can be retried after space is freed. A test-only sampler records available bytes and allocated blocks at five reserve-recreation boundaries. On the disposable Ubuntu x86_64 ext4 fixture, `fallocate` moved available space from 85,803,008 to 85,737,472 bytes while allocating 65,536 bytes to the reserve; file sync, rename and directory sync showed no further decrease. This does not measure transient kernel peaks, marker/audit/WAL transaction costs, other ext4 configurations, or physical power loss. The prior WAL-pinned 4 KiB / 28 KiB net changes and 512 KiB fixture threshold remain fixture-specific; 64 KiB reserve and 1 MiB headroom are still candidates, not proven bounds. Code/test head `e7d9806` passed PR Rust/spec/pilot CI [#49518023482](https://github.com/JayM0826/PAOS/actions/runs/49518023482) and dual-architecture QEMU [#49518023457](https://github.com/JayM0826/PAOS/actions/runs/49518023457); push CI [#49518012988](https://github.com/JayM0826/PAOS/actions/runs/49518012988) and QEMU [#49518013043](https://github.com/JayM0826/PAOS/actions/runs/49518013043) passed. The documentation-only PR #124 head `1fefdfa` passed PR CI [#49520487784](https://github.com/JayM0826/PAOS/actions/runs/49520487784), push CI [#49520477988](https://github.com/JayM0826/PAOS/actions/runs/49520477988), and dual-architecture QEMU [#49520487771](https://github.com/JayM0826/PAOS/actions/runs/49520487771). `storage-init` still requires all writers stopped and the database offline because the sidecar lock cannot fence an already-open `pilot-1` process. All 89 canonical CTS remain `not_run`; CTS-049 is incomplete.

[PR #124](https://github.com/JayM0826/PAOS/pull/124) 仍开放，当前头部为 `1fefdfa`。真实 ext4 夹具让 SQLite 文件型 TEMP 数据库遭遇 `SQLITE_FULL`，核验自动回滚（`autocommit=true`）、调用/配额/幂等状态不变及重开后降级只读。恢复会在 SQLite 可能回放热回滚日志前，于稳定锁内核验预留与 1 MiB 余量，并在打开后再次检查；空间不足时日志保持不变，释放空间后可重试。测试专用采样器会在预留重建五个阶段记录可用字节数和已分配块。Ubuntu x86_64 一次性 ext4 夹具显示：`fallocate` 使可用空间从 85,803,008 字节变为 85,737,472 字节，预留分配 65,536 字节；文件同步、改名和目录同步没有额外空间下降。这不测量瞬时峰值、标记/审计/WAL 事务成本、其他 ext4 配置或实物断电。此前 WAL 快照保护的 4 KiB/28 KiB 净变化和 512 KiB 夹具阈值仍仅适用于特定测试；64 KiB 预留、1 MiB 余量仍是候选值，尚未证明为上界。代码/测试头部 `e7d9806` 已通过 PR Rust/规范/原型 CI [#49518023482](https://github.com/JayM0826/PAOS/actions/runs/49518023482) 和双架构 QEMU [#49518023457](https://github.com/JayM0826/PAOS/actions/runs/49518023457)；推送 CI [#49518012988](https://github.com/JayM0826/PAOS/actions/runs/49518012988) 与双架构 QEMU [#49518013043](https://github.com/JayM0826/PAOS/actions/runs/49518013043) 也已通过。仅文档头部 `1fefdfa` 已通过 PR CI [#49520487784](https://github.com/JayM0826/PAOS/actions/runs/49520487784)、推送 CI [#49520477988](https://github.com/JayM0826/PAOS/actions/runs/49520477988) 和双架构 QEMU [#49520487771](https://github.com/JayM0826/PAOS/actions/runs/49520487771)。`storage-init` 仍要求停止全部写入者并让数据库保持离线；89 项规范 CTS 仍全部为 `not_run`，CTS-049 尚未完成。
