# PAOS engineering roadmap

The canonical Gate numbering is **G0-G7** (v0.4 section 22), product Gates V0-V4 (section 30). The tasks below are implementation work packages, not new Gates or promises of delivery dates.

**v0.4 hardware track.** Keep G1 local authorization and recovery in progress. In parallel, bind the two virtual boot targets to recorded image inputs under G6. Select the first ARM64 evaluation carrier under WP-062 only after documenting drivers, power, serviceable boot and recovery. WP-070 advances to physical suspend, wake, privacy and consent measurements. [PAOS ONE](hardware/README.md) · [Decision and migration](spec/adr/ADR-028-open-hardware.md)

| Gate | Work package | Exit evidence | Current status |
| --- | --- | --- | --- |
| G0 | WP-000 verify bilingual spec; WP-001 Rust baseline & lock; WP-002 DTO/IDL/ADR/security review; WP-003 language evaluation design | Reproducible build, typed input/output, authorization matrix, reviewed risk and tests | Partial: Windows and Ubuntu Rust baseline passes; local method shapes checked, transport review and gate evidence open |
| G1 | WP-010 local mock; WP-011 daemon/authenticated IPC; WP-012 authority/registry/journal/outbox; WP-013 component lifecycle & quotas | Trusted local capability dispatch, positive and negative tests, persistence/recovery, safe component removal, no LLM needed | PILOT-001 passes; Ubuntu x86_64/ARM64 CI covers the Linux mock daemon, startup guards, structured transport errors and canonical OS error classification ([PR #95](https://github.com/JayM0826/PAOS/pull/95), [PR #97](https://github.com/JayM0826/PAOS/pull/97), [PR #99](https://github.com/JayM0826/PAOS/pull/99)). The opt-in two-account profile is merged ([PR #115](https://github.com/JayM0826/PAOS/pull/115)). Linux ext4 reserve/recovery implementation is open for review in [PR #124](https://github.com/JayM0826/PAOS/pull/124), code head `4a8da55`. V2 durably arms a SQLite write intent before each protected mutation; a crash leaves fresh processes read-only until explicit recovery. Rust/spec/pilot/ext4 [PR CI #49708647472](https://github.com/JayM0826/PAOS/actions/runs/49708647472), dual-architecture [QEMU PR CI #49708647466](https://github.com/JayM0826/PAOS/actions/runs/49708647466), and matching push runs [#49708641358](https://github.com/JayM0826/PAOS/actions/runs/49708641358) and [#49708641456](https://github.com/JayM0826/PAOS/actions/runs/49708641456) passed. These verify Rust checks on x86_64/ARM64, ext4 loop fixtures at 1/2/4 KiB blocks and QEMU failure/recovery cuts on both architectures. Physical power-loss qualification, production reserve sizing and CTS-049 remain open. Dependent lifecycle journal [PR #125](https://github.com/JayM0826/PAOS/pull/125) is synchronized to PR #124 head `9ec8468` at integrated head `520a933`; Rust/spec/pilot/ext4 PR CI [#49711968805](https://github.com/JayM0826/PAOS/actions/runs/49711968805) and dual-architecture QEMU PR CI [#49711968711](https://github.com/JayM0826/PAOS/actions/runs/49711968711) passed, as did push runs [#49711961008](https://github.com/JayM0826/PAOS/actions/runs/49711961008) and [#49711961076](https://github.com/JayM0826/PAOS/actions/runs/49711961076). Pilot-2 to pilot-3 migration still requires all old writers stopped and the database offline until startup migration completes.  The paired mount-profile [PR #128](https://github.com/JayM0826/PAOS/pull/128) is synchronized to #124 at head `c932c38`; its ext4/Rust PR matrix [#49711970235](https://github.com/JayM0826/PAOS/actions/runs/49711970235), push Rust matrix [#49711961191](https://github.com/JayM0826/PAOS/actions/runs/49711961191), and dual-architecture QEMU push run [#49711961173](https://github.com/JayM0826/PAOS/actions/runs/49711961173) passed. Component removal remains design-only in [PR #14](https://github.com/JayM0826/PAOS/pull/14); retention, quota and clock trade-offs need maintainer review. Independent identities, outbox policy and full system CTS remain open; all 89 canonical CTS are `not_run`. |
| G2 | WP-020 Micro SDK and two ports; WP-021 device auth, transport & replay; WP-022 platform CTS | Same Micro Profile on ESP-IDF/FreeRTOS and Zephyr, behavior/safety evidence | [Shared C temperature result on both benches](profiles/micro/README.md); device auth and Micro CTS pending |
| G3 | WP-030 Harness A/B; WP-031 model interface/egress; WP-032 runtime install & sandboxed Python; WP-033 Compute Manager | Replaceable Harness, bounded execution, sandbox escape tests, no secret access | [WP-030 offline clients and saved-plan scheduling](docs/WP-030-LOCAL-PLANS.md); independent Harness identity and isolation pending |
| G4 | WP-040 second Full & sync; WP-041 leases/fencing; WP-042 backup & device recovery | Recovery with distinct keys, partition/revocation and durable task ownership | [Local pilot snapshot export and inspection](docs/WP-042-LOCAL-SNAPSHOT.md); device recovery and sync planned |
| G5 | WP-050 family policy & sharing; WP-051 signed package distribution/removal & mock transactions; WP-052 open communication; [WP-053 service discovery](spec/adr/ADR-027-service-discovery.md) | Domain isolation, multi-approval, mock unknown-outcome reconciliation, community-compatible software, independent clients with equivalent discovery rights | WP-053 draft, behavior tests pending |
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

**v0.4 硬件方向。** 继续完善 G1 本地授权和恢复，同时在 G6 关联两种虚拟启动目标与镜像输入。WP-062 先核对驱动、供电、可维护启动及恢复方案，再选首块 ARM64 评估底板。WP-070 实测休眠、唤醒、隐私与授权控制。[PAOS ONE](hardware/README.md#zh) · [决策与迁移](spec/adr/ADR-028-open-hardware.md#zh)

沿用 v0.4 §22 G0–G7、§30 V0–V4；WP 是实施任务，不是新 Gate 或工期承诺。

| Gate | 工作包 | 退出证据 | 当前状态 |
|---|---|---|---|
| G0 | WP-000 双语规范；001 Rust/锁定；002 DTO/IDL/ADR/安全审查；003 语言评估 | 可复现构建、类型化输入输出、授权矩阵、审查风险与测试 | 部分；Windows 与 Ubuntu Rust 基线通过，候选方法结构已校验，传输评审及门槛证据待补 |
| G1 | WP-010 本地模拟；WP-011 后台/认证 IPC；WP-012 权限/注册/日志/outbox；WP-013 组件生命周期与配额 | 可信本地能力分发、正反向测试、持久化/恢复、安全移除组件；无需 LLM | PILOT-001 已通过；Ubuntu x86_64/ARM64 CI 覆盖 Linux 模拟后台、启动守卫、结构化传输错误与操作系统错误分类（[PR #95](https://github.com/JayM0826/PAOS/pull/95)、[PR #97](https://github.com/JayM0826/PAOS/pull/97)、[PR #99](https://github.com/JayM0826/PAOS/pull/99)）。可选双账户配置已合并（[PR #115](https://github.com/JayM0826/PAOS/pull/115)）。Linux ext4 预留/恢复实现已进入开放评审的 [PR #124](https://github.com/JayM0826/PAOS/pull/124)，代码头部 `4a8da55`。v2 会在每次受保护写入前持久化 SQLite 写入意图；进程崩溃后，新进程只读，直至显式恢复。Rust/规范/原型/ext4 [PR CI #49708647472](https://github.com/JayM0826/PAOS/actions/runs/49708647472)、双架构 [QEMU PR CI #49708647466](https://github.com/JayM0826/PAOS/actions/runs/49708647466)，以及对应推送运行 [#49708641358](https://github.com/JayM0826/PAOS/actions/runs/49708641358)、[#49708641456](https://github.com/JayM0826/PAOS/actions/runs/49708641456) 均已通过。验证覆盖 x86_64/ARM64 Rust 检查、1/2/4 KiB ext4 loop 夹具，以及两种架构的 QEMU 故障/恢复切点。实物断电资格验证、生产预留容量和 CTS-049 仍待完成。依赖的生命周期日志 [PR #125](https://github.com/JayM0826/PAOS/pull/125) 已同步至 PR #124 头部 `9ec8468`，集成头部为 `520a933`；Rust/规范/原型/ext4 PR CI [#49711968805](https://github.com/JayM0826/PAOS/actions/runs/49711968805) 和双架构 QEMU PR CI [#49711968711](https://github.com/JayM0826/PAOS/actions/runs/49711968711) 已通过，推送运行 [#49711961008](https://github.com/JayM0826/PAOS/actions/runs/49711961008) 与 [#49711961076](https://github.com/JayM0826/PAOS/actions/runs/49711961076) 也已通过。pilot-2 升级到 pilot-3 仍要求停止所有旧版写入程序，并在启动迁移结束前保持数据库离线。挂载档位配对测量 [PR #128](https://github.com/JayM0826/PAOS/pull/128) 已同步至 #124，头部为 `c932c38`；其 ext4/Rust PR 矩阵 [#49711970235](https://github.com/JayM0826/PAOS/actions/runs/49711970235)、推送 Rust 矩阵 [#49711961191](https://github.com/JayM0826/PAOS/actions/runs/49711961191) 与双架构 QEMU 推送运行 [#49711961173](https://github.com/JayM0826/PAOS/actions/runs/49711961173) 均已通过。组件移除仍仅为设计稿，见 [PR #14](https://github.com/JayM0826/PAOS/pull/14)；日志保留期、配额及计时策略仍需维护者评审。独立身份、outbox 策略和完整系统 CTS 仍待完成；89 项规范 CTS 仍全部为 `not_run`。 |
| G2 | 020 Micro SDK/两个端口；021 认证/传输/防重放；022 平台 CTS | ESP-IDF/FreeRTOS 与 Zephyr 同规格行为、安全证据 | [两个台架共用 C 温度结果](profiles/micro/README.md)；设备认证及 Micro CTS 待做 |
| G3 | 030 Harness A/B；031 模型/外发；032 运行时安装/Python 沙箱；033 计算管理 | Harness 可替换、有限额执行、逃逸测试、无秘密访问 | [WP-030 离线客户端及已保存计划调度](docs/WP-030-LOCAL-PLANS.md)；独立 Harness 身份和隔离待做 |
| G4 | 040 第二 Full/同步；041 租约/fencing；042 备份/恢复 | 独立密钥恢复、分区/撤权、持久任务归属 | [本地试点快照导出和检查](docs/WP-042-LOCAL-SNAPSHOT.md)；设备恢复及同步待做 |
| G5 | 050 家庭策略/共享；051 签名分发/卸载/模拟交易；052 开放通信；[053 服务发现](spec/adr/ADR-027-service-discovery.md#zh) | 域隔离、多方审批、未知交易对账、社区兼容、独立客户端同权查询 | WP-053 已起草，行为测试待执行 |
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
