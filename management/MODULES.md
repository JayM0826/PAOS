# Module map / 模块导航

## [221–240 · Consistent recovery / 一致恢复](PLAN-221-240.md)

[ADR-054 · Same-generation recovery / 同代恢复](../spec/adr/ADR-054-recovery.md) · [Journal / 双槽日志](../distribution/unified/journal.py) · [Checkpoint / 检查点](../distribution/unified/checkpoint.py) · [Transaction / 事务](../distribution/unified/transaction.py) · [Guest / 来宾](../distribution/unified/recovery_guest.py) · [Lab / 台架](../distribution/unified/RECOVERY-240.md)

## [201–220 · Core and declarative applications / Core 与声明式应用](PLAN-201-250.md)

[ADR-053 · Admission, isolation and rollback / 准入、隔离与回退](../spec/adr/ADR-053-core-apps.md) · [Manifest / 声明](../distribution/unified/app_manifest.py) · [Registry / 注册表](../distribution/unified/app_registry.py) · [Linux CLI / Linux 命令行](../distribution/unified/app_tool.py) · [Runtime / 运行时](../distribution/unified/app_runtime.py) · [Broker / 代理](../distribution/unified/app_broker.py) · [Shared memory service / 共用内存读取服务](../distribution/standalone/guest.py)

[Full launcher / Full 启动器](../distribution/standalone/core_vm.py) · [PID 1 / 初始进程](../distribution/standalone/init.sh) · [Guest / 来宾](../distribution/unified/core_guest.py) · [Guest tests / 来宾测试](../distribution/unified/test_core_guest.py) · [Evidence levels / 证据等级](BATCHES.md)

## Earlier guest and system work / 前期来宾与系统工作

[ADR-052 · Full process and guest network boundaries / Full 进程与来宾网络边界](../spec/adr/ADR-052-guest-boundaries.md) · [Statistics / 统计进程](../distribution/unified/app_process.py) · [Guest classification / 来宾分类](../distribution/unified/alpha_guest.py)

[151–170 · Guest services / 来宾服务](PLAN-151-170.md) · [ADR-051](../spec/adr/ADR-051-guest-services.md)

[111–150](ROAD-111-150.md) · [Eight workstreams / 八条研发线](WORKSTREAMS.md) · [Full workspace / 交互桌面](../distribution/unified/INTERACTIVE.md) · [ADR-047](../spec/adr/ADR-047-workspace.md)

[Coordinator, Dot, Cloud and Linux / 主进程、Dot、云端与 Linux](QA.md) · [Review / 评审](../tools/qa_review.py) · [Cloud / 云端](../tools/qa_cloud.sh) · [Lab / 台架](../tools/qa_linux.sh)

## [131–140 · Documents, report advice and USB candidate / 文档、报告建议与 USB 候选文件](PLAN-131-140.md)

[Documents / 文档](../distribution/unified/documents.py) · [Private store / 私有存储](../distribution/unified/filestore.py) · [Apps / 应用](../distribution/unified/APP_CATALOG.md) · [Reboot frames / 重启画面](../distribution/unified/check_documents.py) · [Host preview / 宿主预览](../distribution/inference/REPORT_SERVICE.md) · [Simulated review / 模拟复核](../distribution/unified/ADVICE.md) · [Full USB file / Full USB 文件](../distribution/unified/USB_CANDIDATE.md) · [ADR-049](../spec/adr/ADR-049-workspace-services.md)

## [121–130 · Save notes and renew a stopped pair / 便签保存与停机卷对续期](PLAN-121-130.md)

[Editor / 编辑](../distribution/unified/notes.py) · [Storage / 存储](../distribution/unified/notestore.py) · [Reboot frames / 重启画面](../distribution/unified/check_saved.py) · [Lifetime and consent / 期限与确认](../distribution/unified/renewal_consent.py) · [Identity / 身份](../distribution/unified/anchor.py) · [Staging / 暂存](../distribution/unified/renewal_stage.py) · [Recovery / 恢复](../distribution/unified/cutover.py) · [Offline trial checks / 离线联验检查](../distribution/inference/TRIAL_SERVICE.md)

## [101–110 · Continuity and recovery / 连续运行与恢复](INTEGRATION-101-110.md)

[Start / 启动](../distribution/unified/STARTUP.md) · [History / 历史](../distribution/unified/HISTORY.md) · [Edge](../distribution/unified/LINK_STATE.md) · [Micro](../distribution/unified/MICRO_RECOVERY.md) · [Lifetime / 时限](../distribution/unified/LIFETIME.md) · [PC](../distribution/unified/PC_PREFLIGHT.md) · [Stopped pair / 停机卷](../distribution/unified/RECONCILE.md) · [Continuity / 连续性](../cts/CONTINUITY.md) · [Joint checks / 联验](../distribution/unified/AGREEMENT.md)

## [96–100 · Unified system / 统一系统](INTEGRATION-96-100.md)

[Build / 构建](../distribution/unified/BUILD.md) · [Boot / 启动](../distribution/unified/IMAGE.md) · [Desktop / 桌面](../distribution/unified/PANEL.md) · [Volumes / 卷](../distribution/unified/PROVISION.md) · [Network / 组网](../distribution/unified/NETWORK.md) · [Reports / 报告](../distribution/unified/REPORTS.md) · [Micro](../distribution/unified/micro/README.md) · [Audit / 核验](../distribution/unified/AUDIT.md)

## [91–95 · Independent boot / 独立启动](INTEGRATION-91-95.md)

[Desktop / 桌面](../distribution/standalone/README.md) · [Storage / 存储](../distribution/resident/VAULT.md) · [Inspection / 核验](../distribution/resident/INSPECT.md) · [Evaluation / 模型联验](../tools/codex_lab/README.md) · [Pi](../hardware/bench/pi/README.md) · [ESP](../hardware/bench/micro/README.md)

## [86–90 · Resident / 常驻原型](INTEGRATION-86-90.md)

[Boot / 引导](../distribution/resident/IMAGE.md) · [Controller / 控制器](../distribution/resident/guest.py) · [Identity / 身份](../distribution/resident/IDENTITY.md) · [Core / 核心](../distribution/resident/CORE.md) · [Network / 网络](../distribution/resident/NETWORK.md) · [Micro](../distribution/resident/micro/README.md) · [Assistant / 助理](../distribution/resident/ASSISTANT.md) · [Panel / 界面](../distribution/resident/PANEL.md) · [Runner / 联验](../distribution/resident/RUN.md)

## [81–85 · Authenticated reads / 认证读取](INTEGRATION-81-85.md)

[Bench / 台架](../hardware/bench/README.md) · [Kernel / 内核](../distribution/link/kernel/README.md) · [Enrollment / 配发](../distribution/link/identity/README.md) · [TLS](../distribution/link/tls/README.md) · [Service / 服务](../distribution/link/guest/README.md) · [Replay / 复验](../distribution/link/README.md)

## [76–80 · Hardware and autonomous recovery / 板级适配与自治恢复](INTEGRATION-76-80.md)

[PC](../hardware/probe/README.md) · [Pi 3B](../hardware/armboard/README.md) · [ESP32-S3](../distribution/triad/rtos/README.md) · [Full](../distribution/autonomy/full/README.md) · [Edge](../distribution/autonomy/edge/README.md) · [Signed messages / 签名](../distribution/autonomy/trust/README.md) · [State / 状态](../distribution/autonomy/journal/README.md) · [Fault injection / 故障注入](../distribution/autonomy/RELAY.md)

## [71–75 · Full, Edge, Micro](INTEGRATION-71-75.md)

[Recipes / 配方](../distribution/triad/BUILD.md) · [Linux / 内核](../distribution/triad/kernel/README.md) · [Full](../distribution/triad/full/README.md) · [Edge](../distribution/triad/edge/README.md) · [Micro](../distribution/triad/micro/README.md) · [RTOS](../distribution/triad/rtos/README.md) · [Relay / 中继](../distribution/triad/RUN.md)

[Image and guest services / 镜像与来宾服务](../distribution/fabric/README.md) · [Scope and evidence / 范围与证据](INTEGRATION-46-65.md) · [Trust boundary / 信任边界](../spec/adr/ADR-034-guest-network.md)

## General Core / 通用 Core

[ADR-037](../spec/adr/ADR-037-general-core.md) · [Twelve checks / 十二项核查](../docs/TRACEABILITY.md) · [Reproduction / 复现](../distribution/README.md#core-lab)

| Batch / 批次 | Entry points / 入口 | Boundary / 范围 |
|---|---|---|
| 61 | [System](../crates/paos-core/src/system/mod.rs) · [Headless build](../tools/verify_core_headless.py) | One private store per domain, local commands under a trusted Linux account / 每域一个私有存储，受信 Linux 账户执行本地命令 |
| 62 | [Registry](../crates/paos-core/src/system/registry.rs) | Register service instances separately from task grants. Recheck user, device, deployment and grant / 分别登记服务实例与任务授权，复核用户、设备、部署和授权 |
| 63 | [Tasks](../crates/paos-core/src/system/tasks.rs) · [Workers](../crates/paos-core/src/system/scheduler.rs) · [Events](../crates/paos-core/src/system/events.rs) | Ordered steps within a task, bounded parallel callbacks across tasks, one durable cursor per subscriber / 任务内步骤有序，跨任务回调有界并行，每个订阅者单独保存进度 |
| 64 | [Service host](../docs/CORE-HOST.md) · [Ledger](../crates/paos-core/src/system/ledger.rs) · [Restart](../distribution/corelab/check.py) | Trusted in-process handler lifecycle, single settlement and unresolved charges. Separate process supervision remains open / 受信进程内处理器生命周期、单次结算与未决费用。独立进程监管待实现 |
| 65 | [Desktop](../distribution/assistant/core.py) · [Server and Edge](../distribution/assistant/peer_core.py) · [Profiles](../distribution/corelab/profiles.py) | Guest-local stores, Fabric peer checks and a separate offline comparison with the Micro C implementation / 来宾各自维护本地存储，Fabric 核验对端，另行离线比对 Micro 的 C 实现 |

## Other entry points / 其他入口

| Area / 方向 | Start here / 入口 | Work / 工作包 | Check / 验证重点 |
|---|---|---|---|
| Boot task / 启动任务 | [Guest / 来宾](../distribution/assistant/guest.py) · [Run / 复现](../distribution/assistant/README.md) | WP-011/012/033B/042/060 · [ADR-036](../spec/adr/ADR-036-boot-task.md) | User confirmation, guest classification, offline recovery and replay denial / 用户确认、来宾分类、离线恢复和重放拒绝 |
| Inference / 推理 | [Runtime](../distribution/inference/runtime.py) · [Checks](../distribution/inference/ACCEPTANCE.md) | WP-033A/B · [ADR-035](../spec/adr/ADR-035-online-inference.md) | Separate ratings, transfer approval and spending / 区分评级、外发授权与费用许可 |
| Pilot Core / 原型核心 | [Core](../crates/paos-core/) | WP-010 | Replay and quota / 重放与配额 |
| Security / 安全 | [Policy](../crates/paos-policy/) · [Daemon](../crates/paos-local/) · [ADR-030](../spec/adr/ADR-030-application-identity.md) · [Offline sessions / 离线会话](../tools/app_identity/) | WP-002/011 | Linux account, proposed application identity and transfer denial / Linux 账户、应用身份提案与转交拒绝 |
| Distributed / 分布式 | [Snapshot / 快照](../docs/WP-042-LOCAL-SNAPSHOT.md) | WP-040–042 | Local snapshot only / 仅本地快照 |
| Storage / 存储 | [Pilot](../docs/PILOT-001.md) · [History / 日志](../crates/paos-core/src/history.rs) · [Integrity / 一致性](../crates/paos-core/tests/journal_integrity.rs) · [Scale / 规模](../crates/paos-core/tests/history_scale.rs) | WP-012 | Receipt origin, rollback and recovery / 回执来源、回滚与恢复 |
| Plans / 计划 | [Named plans / 命名计划](../docs/WP-030-LOCAL-PLANS.md) | WP-030 | Prefix and authorization / 顺序与授权 |
| Intelligence / 智能 | [ADR-029](../spec/adr/ADR-029-intelligence.md) · [References / 目录映射](../docs/WP-033-DIRECTORY-BINDING.md) · [Planner / 调度原型](../tools/placement/README.md) | WP-033A/B | Ratings and re-selection / 评级与重选 |
| Platform / 平台 | [Candidate review / 候选评审](../hardware/ports/WP-062-first-board-review.md) · [PC packet / PC 材料](../hardware/ports/README.md) · [Build and boot / 构建启动](../distribution/README.md) | WP-060/062 | Image integrity and recovery / 镜像完整性与恢复 |
| SDK and ecosystem / 开发生态 | [SDK](../sdk/) · [ADR-027](../spec/adr/ADR-027-service-discovery.md) · [Directory / 服务目录](../tools/service_directory/README.md) · [Recheck / 复核](../tools/service_directory/selection.py) | WP-020, WP-053/053A | Discovery and independent revocation / 发现与独立撤权 |
| QA / 质量 | [CTS](../spec/tests/acceptance.json) · [Partial checks / 局部检查](../cts/README.md) · [CI](../.github/workflows/) | G0–G7 | [Traceability / 追踪](../docs/TRACEABILITY.md) |

Consult [priorities / 优先级](CURRENT.md) before claiming work. A path alone does not prove completion. / 领取任务前检查优先级，目录存在不代表实现完成。
