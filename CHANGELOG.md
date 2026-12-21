# PAOS v0.5 draft / 架构草案

## v0.7 Alpha · 96–100 · 2026-12-21

Added [three coordinated builds](distribution/unified/BUILD.md), service recovery, external state, a saved report page, link recovery, firmware idle sleep and scoped [compatibility checks](cts/UNIFIED.md). Older profiles and volumes stay separate. Development milestone only.

新增[三规格联合构建](distribution/unified/BUILD.md)、服务恢复、外置状态盘、报告页、断线恢复、固件空闲休眠及[兼容性检查](cts/UNIFIED.md)。旧规格和旧卷独立保留。本次为研发里程碑，未发布正式版本。

## v0.6 Alpha · 91–95 · 2026-12-20

Added a [standalone RAM desktop](distribution/standalone/README.md), [durable paired lab](distribution/resident/DURABLE.md), offline receipt audit, Pi and ESP diagnostics and a [development-only Codex adapter](tools/codex_lab/README.md). Preserved the default PC build and Core format. No release or device activation.

新增独立内存桌面、跨进程持久协作实验、离线回执核验、树莓派和 ESP 诊断，以及仅限研发的 Codex 适配器。保留默认 PC 构建和核心格式。未发版或激活设备。

## 86–90 · Resident prototype / 常驻原型

Added an opt-in [shared boot image and Micro firmware](distribution/resident/README.md), independent ledgers, repeated authorized comparisons, a supervised assistant and eight desktop views. The default PC image and existing database format are unchanged. No release or physical activation.

新增按需构建的统一启动镜像与 Micro 固件、独立账本、可重复授权比较、受监管的助理及八页桌面。默认 PC 镜像和既有数据库格式保持不变。未发版或激活实机。

## v0.6 Alpha development · 81–85 · 2026-12-20

[Diagnostic candidates](hardware/bench/README.md) cover PC keyboard controls, Pi volume verification and a persistent public token on ESP32-S3. [Native networking](distribution/link/README.md) adds offline enrollment and mutual TLS between two guest architectures. The [previous signed task](distribution/autonomy/README.md) remains a separate experiment. No Core database migration, formal certification or release.

新增 PC 键盘交互、树莓派卷校验和 ESP32-S3 公开标记持久化。两种架构的来宾可用离线配发的凭据进行双向 TLS 认证。上一轮签名任务独立保留。无需迁移 Core 数据库，未作正式认证或发版。

## v0.6 Alpha development · 66–70 · 2026-12-20

[Core store v2](docs/CORE-UPGRADE.md) adds durable identity bindings, certificate rotation, suspension and restart accounting. The [Linux lab](distribution/continuity/README.md) runs one isolated median service and restores read-only archives. The optional assistant checks observed peer evidence after a cold boot. Stop every old client before upgrading a v1 store. No automatic upgrade or new public wire protocol.

[Core 存储 v2](docs/CORE-UPGRADE.md)增加持久身份绑定、凭证轮换、暂停和重启记账。[Linux 实验](distribution/continuity/README.md)运行隔离的中位数服务并恢复只读归档。选配助理冷启动后核验此前记录的对端信息。升级 v1 前须停止全部旧客户端。不会自动升库，外部通信协议保持不变。

## v0.6 Alpha development · 61–65 · 2026-12-20

[General Core](docs/GENERAL-CORE.md) introduces empty domains, dynamic services, task-specific grants, concurrent execution, durable events and a shared budget. The [optional assistant](distribution/assistant/CORE.md) now uses Core for dispatch, charging and offline recovery. [Twelve checks](spec/en/PAOS-Architecture-v0.5-en.md#s22-core-phase-one) define the scope. Pilot state is separate. No migration, live provider, hardware certification or new wire version.

[通用 Core](docs/GENERAL-CORE.md)支持空白域、动态服务、任务授权、并发执行、持久事件和统一预算。[选配助理](distribution/assistant/CORE.md)现通过 Core 派发、记账和离线恢复。[十二项标准](spec/zh/PAOS-Architecture-v0.5-zh.md#s22-core-phase-one)规定验收范围。原有试验状态保持独立，本轮不含旧库迁移、真实模型调用、实机认证或通信协议升版。

## v0.6 Alpha development · 56–60 · 2026-12-20

[One task across two boots](distribution/assistant/README.md) adds confirmed input, in-guest HTTPS evaluation, authenticated memory comparison, a Micro receipt and offline recovery on the same optional UEFI image. The [three delivery questions](management/BATCHES.md) now apply to every checkpoint. [61–65](management/INTEGRATION-46-65.md) remain proposals.

[一项任务，两次启动](distribution/assistant/README.md)在同一选配 UEFI 镜像内串联输入确认、来宾 HTTPS 评测、经认证的跨机内存比较、Micro 回执与离线恢复。每个检查点均须回答[三项交付问题](management/BATCHES.md)。[第 61–65 批](management/INTEGRATION-46-65.md)仅作规划。

## v0.6 Alpha development · 51–55 · 2026-12-20

[Inference selection](distribution/inference/README.md) adds an approved HTTPS path, measured optional CPU admission, six-sample ratings, an atomic local ledger and revocation checks around dispatch. This Linux pilot keeps the boot image offline. [Scope and evidence](https://github.com/JayM0826/PAOS/issues/243).

[推理调度](distribution/inference/README.md)接入经批准的 HTTPS 端点，增加可选 CPU 准入、六样本评级、本地原子账本和派发前撤权复查。Linux 实验保持原镜像离线。[范围与证据](https://github.com/JayM0826/PAOS/issues/243)。

## v0.6 Alpha development · 46–50 · 2026-12-20
[Shared UEFI image](distribution/fabric/README.md), isolated guest discovery, TLS 1.3 peers and a checked Micro receipt. [Delivery rules](management/BATCHES.md) and [plan through 65](management/INTEGRATION-46-65.md). No product release or formal CTS verdict.

[共用 UEFI 镜像](distribution/fabric/README.md)、隔离来宾发现、TLS 1.3 双向认证和 Micro 回执核验。[交付原则](management/BATCHES.md)与[至 65 批的计划](management/INTEGRATION-46-65.md)同步更新。尚未发布产品或判定正式 CTS。

## v0.5 · Native intelligence · 2026-12-17

[ADR-029](spec/adr/ADR-029-intelligence.md) connects configuration ratings, budget-aware scheduling and per-operation service declarations. §§40–44 add REQ-091–105 and CTS-102–118, including target builds and decision privacy. All 118 system cases remain `not_run`. Runtime APIs and grants are unchanged. Existing listings need reviewed declarations before automatic selection.

The platform vision covers user control and continuity across devices. Android/iOS replacement is a mobile product goal. CTS-071 separates product and port reviews. CTS-117 covers equal discovery rights. CTS-118 checks model placement across local devices, personal-domain peers and cloud providers under one policy.

## v0.5 · 原生智能 · 2026-12-17

[ADR-029](spec/adr/ADR-029-intelligence.md#zh) 串联配置评级、预算内自动调度和服务发布时的逐操作声明。第 40–44 章新增 REQ-091–105、CTS-102–118，覆盖目标构建和决策隐私。118 项系统验收均为 `not_run`。运行时 API 和授权保持不变。旧条目须经审核补充声明后方可参与自动调度。

明确跨设备延续个人计算环境、由用户掌握控制权的愿景。替代 Android/iOS 限于移动产品目标。CTS-071 区分产品与移植验收，CTS-117 验证服务发现同权，CTS-118 验证本机、个人域内其他设备与云端模型适用统一策略。

# PAOS Architecture v0.4 draft · 2026-12-17 / 架构草案

- Prioritize ports to existing x86_64 PCs and ARM64 boards. Keep PAOS ONE as the long-term open, integrated device. Track hosted execution, physical boot and product acceptance separately.
- 优先适配现有 x86_64 电脑和 ARM64 板卡，长期目标是自主设计开放整机 PAOS ONE。宿主运行、实机启动和整机验收分开记录。

- [ADR-028](spec/adr/ADR-028-open-hardware.md) introduces hardware and software co-design, open reference designs and compatibility evidence in chapters 36–39. Added REQ-079–090 and CTS-090–101. All 101 system cases remain planned.
- Aligned the version wording of REQ-024, 028, 032 and 038 with the existing architecture. Preserved the method catalog, grants, runtime schemas and pilot data. The v0.3 language matrix and evaluation plan still apply.
- [设计决策](spec/adr/ADR-028-open-hardware.md#zh)说明第 36–39 章的软硬件协同、开放参考设计与兼容性证据。新增 12 条需求和 12 项验收计划，共 101 项系统用例，均待执行。
- 同步 REQ-024、028、032、038 的版本措辞。保留方法目录、授权、运行时格式、原型数据及 v0.3 语言矩阵与评估计划。

# Unreleased developer preview | 开发预览

- Added [WP-053](spec/adr/ADR-027-service-discovery.md) to the architecture draft with a system discovery interface, third-party directory and app roles, and fictional lookup examples.
- 在架构草案中增加[服务发现提案](spec/adr/ADR-027-service-discovery.md#zh)，明确系统接口、第三方目录与应用职责，并补充虚构查询示例。

- Established a locked Rust baseline, fixed Windows verification, and tested transaction rollback after a simulated receipt write error.
- Upgraded the bundled SQLite dependency, added the bilingual contributor call and adopted Apache-2.0 for original project materials.
- Prepared the first local methods for WP-002 review.

- 建立 Rust 锁定基线，修复 Windows 校验，验证模拟回执写入失败后的事务回滚。
- 升级自带 SQLite 依赖，增加双语共建招募，原创项目材料采用 Apache-2.0。
- 起草 WP-002 首批本地方法供评审。

# v0.2.0-docsync (2026-12-08)

- Updated to PAOS Architecture v0.3: 35 chapters, 78 REQs, 89 planned CTS, 48-module matrix, 10 planned evaluations.
- Added ADR-022; retained ADR-021 local pilot and canonical Gate numbering.
- Synchronized Codex instructions, roadmap, traceability and static validators; no Rust/SQL pilot source, manifest, API or runtime schema changes. No new build or language benchmark evidence.

---

# Changelog

## Starter Kit 0.1.0-draft

- Imported unchanged bilingual PAOS Architecture v0.2 and shared machine contracts.
- Added local Rust reference slice PILOT-001, four workspace crates, SQL schema, policy vectors and authored unit/integration tests.
- Added independent Python oracle and SQL smoke, bilingual monorepo validation, developer instructions, roadmap, traceability, CI and proposed community files.
- Rust tooling unavailable in the authoring environment; compile, dependency resolution and Rust tests remain unverified. All canonical CTS remain not_run. No real OS, daemon, network, crypto, hardware or production sandbox.
- Apache-2.0 is a proposed choice, awaiting owner approval; no public repo or finalized license.

Architecture changes v0.1 to v0.2: see `spec/en/CHANGELOG.md` and `spec/zh/CHANGELOG.md`.

---

# 变更日志（中文）

## v0.2.0-docsync（2026-12-08）
- 架构升级到 v0.3：35 章、78 REQ、89 项计划 CTS、48 模块矩阵、10 项计划评估。
- 新增 ADR-022，保留 ADR-021 本地原型和原 Gate 编号。
- 同步 Codex、路线、追踪及校验；Rust/SQL pilot、manifest、API、runtime schema 未改；没有新增编译或语言实测证据。

## Starter Kit 0.1.0-draft
- 导入 v0.2 双语规范与共享契约；新增 PILOT-001、四个 crate、SQL、策略向量及编写的测试。
- 新增独立 Python oracle、SQL 冒烟、双语 monorepo 校验、开发说明、路线图、追踪、CI 与社区草案。
- 交付环境缺少 Rust 工具链，编译/解析依赖/Rust 测试未验证，完整 CTS 仍未运行；无真实 OS、daemon、网络、密码、硬件或生产沙箱。
- Apache-2.0 为待批准候选，未公开仓库或确定许可。

架构变更见 `spec/en/CHANGELOG.md`、`spec/zh/CHANGELOG.md`。本双语归档新增翻译与阅读映射，不改变实现版本、协议及测试状态。
