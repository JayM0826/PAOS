# PAOS 完整双语研发包 | Complete bilingual developer package

[Recovery / 一致恢复](distribution/unified/RECOVERY-240.md) · [ADR-054](spec/adr/ADR-054-recovery.md) · [221–240](management/PLAN-221-240.md)

[Core applications / Core 应用](distribution/unified/CORE-APPS.md) · [ADR-053](spec/adr/ADR-053-core-apps.md) · [201–250](management/PLAN-201-250.md)

[v0.8 Alpha · Guest TLS and processes / 来宾 TLS 与应用进程](distribution/unified/ALPHA.md) · [ADR-052](spec/adr/ADR-052-guest-boundaries.md) · [171–200](management/PLAN-171-200.md)

[v0.7 Beta · Guest execution / 系统内执行](distribution/unified/BETA.md) · [ADR-051](spec/adr/ADR-051-guest-services.md)

[ADR-050 · Independent storage / 独立存储](spec/adr/ADR-050-independent-storage.md) · [Demo / 演示](distribution/unified/INDEPENDENT.md)

[ADR-049 · Workspace services and host boundaries / 工作区服务与宿主边界](spec/adr/ADR-049-workspace-services.md) · [Built-in apps / 内置应用](distribution/unified/APP_CATALOG.md)

[Full desktop / 交互桌面](spec/adr/ADR-047-workspace.md) · [ADR-048 · Saved notes and paired renewal / 便签留存与双端续期](spec/adr/ADR-048-renewal.md) · [Optional inference trial / 可选推理联验](distribution/inference/TRIAL_SERVICE.md)

[Continuity and recovery / 连续运行与恢复](management/INTEGRATION-101-110.md) · [Lab / 台架](distribution/unified/README.md) · [ADR-046](spec/adr/ADR-046-continuity.md)

[Engineering verification / 研发验证](management/QA.md) · [ADR-045](spec/adr/ADR-045-verification.md)

[Identity / 身份](docs/IDENTITY.md) · [Linux lab / 联验](distribution/continuity/README.md) · [Upgrade / 升级](docs/CORE-UPGRADE.md) · [Recovery / 恢复](docs/RESTART.md) · [ADR-038](spec/adr/ADR-038-continuity.md)

[General Core / 通用核心](docs/GENERAL-CORE.md) · [Host / 服务托管](docs/CORE-HOST.md) · [Scheduler / 调度](docs/CORE-SCHEDULER.md) · [Acceptance / 验收](distribution/corelab/ACCEPTANCE.md) · [Profiles / 运行规格](distribution/corelab/PROFILES.md) · [ADR-037](spec/adr/ADR-037-general-core.md)

[One task across two boots / 一项任务，两次启动](distribution/assistant/README.md) · [Delivery questions / 交付三问](management/BATCHES.md) · [ADR-036](spec/adr/ADR-036-boot-task.md)

[Vision / 愿景](VISION.md) · [Engineering memory / 研发记忆](management/README.md) · [Handover / 交接](management/HANDOVER.md)

PAOS v0.5 · Native intelligence and independent builds / 原生智能与独立构建草案。Runtime schemas stay at 0.1 and 0.2. 运行时数据格式版本不变。

| 内容 / Content | 中文 / Chinese | English |
|---|---|---|
| 完整架构 / Architecture (44 chapters) | [中文](spec/zh/PAOS-Architecture-v0.5-zh.md) | [EN](spec/en/PAOS-Architecture-v0.5-en.md) |
| PAOS Live · v0.6–v1.0 | [版本路线与第 21–25 批验收](docs/PAOS-LIVE-ROADMAP.md#zh) | [Versions and acceptance for batches 21–25](docs/PAOS-LIVE-ROADMAP.md#en) |
| PC Live · 第 26–30 批 / Batches 26–30 | [集成计划](management/PC-26-30.md) · [无串口启动、系统页与确认验收](distribution/pc/UNIFIED.md) | [Integration plan](management/PC-26-30.md) · [Offline checks for serial-free boot, System and confirmation](distribution/pc/UNIFIED.md) |
| PC Live · x86_64 | [候选镜像校验与 QEMU 演示](distribution/pc/LIVE.md) · [键盘与回退](distribution/pc/README.md) | [Candidate verification and QEMU demo](distribution/pc/LIVE.md) · [Keyboard and fallback](distribution/pc/README.md) |
| 保护与恢复 / Protection and recovery | [仿真证据与实机缺项](distribution/pc/READINESS.md) · [主机与虚拟状态卷回执实验](distribution/pc/RECEIPTS.md) | [Emulation evidence and hardware gaps](distribution/pc/READINESS.md) · [Host and virtual volume receipt experiments](distribution/pc/RECEIPTS.md) |
| v0.6 · 第 18–20 批实验 / Lab results | [串口](docs/V06-CONSOLE.md) · [推理](docs/V06-INFERENCE.md) · [路由](docs/V06-ROUTING.md) | [Console](docs/V06-CONSOLE.md) · [Inference](docs/V06-INFERENCE.md) · [Routing](docs/V06-ROUTING.md) |
| 原生智能 / Native intelligence | [协议](spec/adr/ADR-029-intelligence.md#zh) · [验收](localization/acceptance.zh-CN.md) | [Protocol](spec/adr/ADR-029-intelligence.md) · [Messages](spec/proposals/wp-033-exchange.json) |
| 软硬件协同 / Co-design | [现有设备与参考终端](hardware/README.md#zh) · [决策](spec/adr/ADR-028-open-hardware.md#zh) | [Existing devices and reference terminal](hardware/README.md) · [Decision](spec/adr/ADR-028-open-hardware.md) |
| 入口 / README | [中文](README.zh-CN.md) | [EN](README.md) |
| 规范说明 / Spec guide | [中文](spec/zh/README.md) | [EN](spec/en/README.md) |
| AI 规则 / AI instructions | [同文件双语 / bilingual](AGENTS.md) | [spec EN](spec/en/AGENTS.md) / [规范中文](spec/zh/AGENTS.md) |
| 变更 / Change logs | [双语](CHANGELOG.md) / [规范中文](spec/zh/CHANGELOG.md) | [bilingual](CHANGELOG.md) / [spec EN](spec/en/CHANGELOG.md) |
| 研发 / Development | [路线图 / Roadmap](ROADMAP.md) | [进展 / Evidence](PROGRESS.md) |
| Codex | [中英文指令 / bilingual](docs/CODEX-START.md) | [Pilot / 原型](docs/PILOT-001.md) |
| 追踪 / Traceability | [中英文](docs/TRACEABILITY.md) | [ADR-021](spec/adr/ADR-021-local-pilot.md) / [ADR-022](spec/adr/ADR-022-language-strategy.md) |
| GitHub & community | [发布 / Publish](docs/GITHUB-PUBLISH.md) · [招募 / Call for contributors](docs/CALL-FOR-CONTRIBUTORS.md) | [贡献 / Contributing](CONTRIBUTING.md) / [治理 / Governance](GOVERNANCE.md) / [安全 / Security](SECURITY.md) / [准则 / Conduct](CODE_OF_CONDUCT.md) |
| 验收 / Acceptance | [118 项中文逐条对照](localization/acceptance.zh-CN.md) | [Canonical test JSON](spec/tests/acceptance.json) |
| 机器契约 / Machine-readable contracts | [双语阅读参考 / bilingual reference](localization/MACHINE-REFERENCE.md) | [contract](spec/contract.json) / [matrix](spec/language-matrix.json) / [evaluation](spec/language-evaluation.json) |
| 代码 / Code | [双语源码及构建说明 / code guide](localization/CODE-GUIDE.md) | [Rust workspace](Cargo.toml) |
| 许可 / Licensing | [中文说明 / bilingual guide](licenses/README.md) | [Apache License 2.0](LICENSE) |
| 校验 / Verification | [双语证据 / bilingual evidence](VALIDATION.txt) | [双语校验 / localization check](tools/verify_bilingual.py) |

所有说明性文档使用中英文成对或同文双语。代码、API 标识、JSON 键、枚举、哈希、命令、版本和官方候选许可证原文不翻译、不复制成两套实现。中文参考与 canonical JSON 的 ID 对应；中文不是独立 wire schema 或可执行授权。All explanatory documents are paired or bilingual; source, commands, machine fields and the original legal text remain single-source. Localized readings never override the machine contracts.

不包含私人商业计划/路演、融资参数、真实凭据、用户数据。No private investor kit, fundraising parameters, credentials or user data is included. The owner approved Apache-2.0 and the public developer preview. See ADR-020. Current evidence is linked above. All full-system CTS cases remain pending. 当前证据见上表，完整系统 CTS 尚未运行。
