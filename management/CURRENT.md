# Current priorities / 当前优先级

## [456](PLAN-456.md) · [#521](https://github.com/JayM0826/PAOS/issues/521)

DP1 RC1 draft only. No binary upload or signing. / DP1 RC1 仅草稿，未上传二进制或签名。

## [455](PLAN-455.md) · [#519](https://github.com/JayM0826/PAOS/issues/519)

Full booted in an isolated Debian root. Release gates remain open. / Full 已在隔离 Debian 环境启动，发行审核仍待完成。

## [454](PLAN-454.md) · [#517](https://github.com/JayM0826/PAOS/issues/517)

Private archive accepted in fresh Linux HOME. Release review pending. / 私有归档在空用户目录验收通过，待发行审核。

## [453](PLAN-453.md) · [#515](https://github.com/JayM0826/PAOS/issues/515)

Full private launcher, viewer controls and standalone SDK. / Full 私有启动器、桌面操作栏与独立 SDK。

## [452](PLAN-452.md) · [#513](https://github.com/JayM0826/PAOS/issues/513)

Full supports bounded Chinese queries with separate consent. Private VM only. / Full 支持限定中文查询与独立确认，仅私有虚拟机。

## [451](PLAN-451.md) · [#511](https://github.com/JayM0826/PAOS/issues/511)

Native offline goal entry and one-shot task review in Full. Stop at 451. / Full 原生离线任务输入与单次确认，停在 451。

## [441–450](PLAN-441-450.md) · [#509](https://github.com/JayM0826/PAOS/issues/509)

Full private native keyboard desktop candidate. Review the release checklist and remaining gates before new work. / Full 原生键盘桌面私有候选，后续先核对发行检查表与未完成的验收。

## [431–440](PLAN-431-440.md) · [#507](https://github.com/JayM0826/PAOS/issues/507)

Full CLI and Tk operator control share the same planner and guest. No new batch authorized. / Full 命令行和图形控制台共用规划器与来宾，未授权下一批。

## [421–430](PLAN-421-450.md) · [#505](https://github.com/JayM0826/PAOS/issues/505)

Full offline candidate with a dynamic tool catalog and scoped reads. Next proposed work is model planning through this catalog. Stop at 430. / Full 离线候选已接入动态目录和限定读取，建议下一阶段对接模型规划。停在 430。

## [411–420](PLAN-411-420.md) · [ADR-070](../spec/adr/ADR-070-full-preview.md) · [#503](https://github.com/JayM0826/PAOS/issues/503)

Full DP1 private QEMU candidate. Follow the [public SDK](../sdk/preview/README.md) and [verification record](../PROGRESS.md). Check public binary rights separately. Stop at 420. / Full 首个私有预览候选，按公开 SDK 与验收记录复核，二进制公开分发另审。止于 420。

## [401–410](PLAN-401-410.md) · [ADR-069](../spec/adr/ADR-069-timed-observation.md) · [#500](https://github.com/JayM0826/PAOS/issues/500)

Full stores a bounded timed observation per watch. Ticks record local metadata only; stop, expiry and the observation cap clear the schedule. Check [results](../PROGRESS.md). Verify the exact merge and CI via #500. Stop at 410. / Full 为观察规则保存有界定时观测，tick 仅记录本地元数据，中止、过期与上限均清除时间表。复核[实测](../PROGRESS.md)。通过 #500 复核合并及主线 CI，止于 410。

## [391–400](PLAN-391-400.md) · [ADR-068](../spec/adr/ADR-068-event-memory.md) · [#498](https://github.com/JayM0826/PAOS/issues/498)

Full remembers scoped file watches. Check [results](../PROGRESS.md) and #498 for the one-shot trigger and recovery checks. Stop at 400. / Full 持久保存文件观察偏好。单次触发与恢复核验见[实测](../PROGRESS.md)和 #498。止于 400。

## [381–390](PLAN-381-390.md) · [ADR-067](../spec/adr/ADR-067-goal-replanning.md) · [#496](https://github.com/JayM0826/PAOS/issues/496)

Full survey can replan on a reviewed revision change. Read [results](../PROGRESS.md) and #496. Stop at 390. / Full 巡检可在操作员确认版本变化后重规划。复核[实测](../PROGRESS.md)与 #496，止于 390。

## [371–380](PLAN-371-380.md) · [ADR-066](../spec/adr/ADR-066-plan-review.md) · [#494](https://github.com/JayM0826/PAOS/issues/494)

Full plans require independent operator review. A2 is limited to the assisted scenarios in [evidence](../PROGRESS.md). Inspect #494 for Linux and CI. Stop at 380. / Full 计划需要操作员独立审核。A2 仅限[实测](../PROGRESS.md)的辅助场景。Linux 与 CI 见 #494。止于 380。

## [361–370](PLAN-361-450.md) · [ADR-065](../spec/adr/ADR-065-resource-discovery.md) · [#492](https://github.com/JayM0826/PAOS/issues/492)

Full operators can discover a document version, grant inspection and verify persistent revocation. Check [evidence](../PROGRESS.md) and #492. Stop at 370. The next proposal needs a separately approved model trial. / Full 操作员可发现文档版本、授权检查并验证撤权持久性。复核[证据](../PROGRESS.md)及 #492。止于 370，下一阶段模型联验需另核授权。

## [351–360](PLAN-351-400.md) · [ADR-064](../spec/adr/ADR-064-resident-goals.md) · [#490](https://github.com/JayM0826/PAOS/issues/490)

Full has three bounded offline goals. Review [evidence](../PROGRESS.md) before the proposed USB matrix at 361. Stop at 360. / Full 支持三类离线受限目标。先复核[证据](../PROGRESS.md)。止于 360，第 361 批虚拟 USB 仅为提案。

## [341–350](PLAN-341-350.md) · [ADR-063](../spec/adr/ADR-063-app-sdk.md) · [#488](https://github.com/JayM0826/PAOS/issues/488)

Stop at 350. Full offline SDK and package preview reached guest verification. Review [results](../PROGRESS.md) before proposing virtual USB coverage at 351. / 止于 350。Full 离线 SDK 与应用包预览已完成来宾验证。先审阅[实测](../PROGRESS.md)，351 虚拟 USB 仅为提案。

[New machine bootstrap / 跨机初始化](TAKEOVER.md) · [#486](https://github.com/JayM0826/PAOS/issues/486). Recover context first. Verify exact main CI and ownership before writing. No automatic batch launch. / 先恢复上下文，写入前核对精确主线 CI 和协调权，不自动启动批次。

## [331–340](PLAN-331-340.md) · [Local authority / 本地授权](../spec/adr/ADR-062-local-domain.md)

Stop at 340. Review [#484](https://github.com/JayM0826/PAOS/issues/484), main CI and [handover](HANDOVER.md). Keep originals, private domain volumes and unresolved receipts. The next package milestone needs separate authorization. / 止于 340。核对 #484、主线 CI 与交接，保留原介质、私有卷及未决记录。后续软件包里程碑另行授权。

## [321–330](PLAN-321-380.md) · [Agent console / 智能体终端](../distribution/unified/AGENT_CLI.md)

Stop at 330. Verify [#482](https://github.com/JayM0826/PAOS/issues/482), exact main CI and [handover](HANDOVER.md). Preserve all earlier volumes. Migration and concurrency remain planned. / 止于 330。核对 #482、精确主线 CI 与交接。保留全部早期卷，迁移和并发仅规划。

## [291–320](PLAN-291-320.md) · [Full Home](../distribution/unified/HOME.md) · [Resume / 交接](HANDOVER.md)

Stop at 320. Preserve Home and legacy media separately. Verify [#480](https://github.com/JayM0826/PAOS/issues/480) and main before any new work. / 止于 320，分别保留 Home 与旧卷。继续前核对 #480 和主线。

## [281–290](PLAN-281-290.md) · [Event desktop / 事件驱动桌面](../distribution/unified/EVENT-290.md) · [Resume / 交接](HANDOVER.md)

Stop at 290. Preserve unknown outcomes and the consumed operator trial. Assess service recovery separately. / 止于 290，保留未决记录与已消耗的联验凭证。服务恢复另行评估。

## [271–280](PLAN-271-280.md) · [Async task / 异步任务](../distribution/unified/ASYNC-280.md) · [Resume / 交接](HANDOVER.md)

Stop at 280. Preserve the one-shot trial. Consider completion notifications and stronger isolation next. / 止于 280，保留单次联验，后续建议评估完成通知与更强隔离。

## [261–270](PLAN-261-270.md) · [Resident worker / 常驻工作线程](../distribution/unified/RESIDENT-270.md) · [Resume / 交接](HANDOVER.md)

Stop at 270. Preserve the consumed trial. Prioritize responsive input and process isolation in the next proposal. / 止于 270，保留已消耗的实测记录。下一阶段建议优先解决界面响应和进程隔离。

## [251–260](PLAN-251-260.md) · [Document task / 文档任务](../distribution/unified/DOC-260.md) · [Resume / 交接](HANDOVER.md)

Stop at 260. Keep the public fixture separate from the consumed live attempt. / 止于 260，公开替身与已消耗的线上请求隔离。

## [246–250](PLAN-246-250.md) · [Shared journal / 同卷恢复](../distribution/unified/SHARED-250.md) · [Resume / 交接](HANDOVER.md)

Stop at 250. Preserve test volumes and keep online trials off. / 止于 250，保留测试卷，线上联验保持关闭。

## [241–245](PLAN-241-260.md) · [Meter / 内存应用](../distribution/unified/METER-245.md) · [Resume / 交接](HANDOVER.md)

Stop at 245. Reconcile the separate Meter and document storage designs before considering 246. / 止于 245，评估第 246 批前先核对 Meter 与文档的独立存储设计。

## [221–240](PLAN-221-240.md) · [Results / 实测](../PROGRESS.md) · [Resume / 交接](HANDOVER.md)

Stop at 240. Keep the synthetic recovery disks separate from real installations. / 止于 240，合成恢复卷与真实安装隔离。

## [201–220](PLAN-201-250.md) · [Results / 实测](../PROGRESS.md) · [Resume / 交接](HANDOVER.md)

Stop at 220. Reuse the shared memory path. / 止于 220，复用统一内存任务路径。

## [171–200](PLAN-171-200.md) · [Results / 实测](../PROGRESS.md) · [Resume / 交接](HANDOVER.md)

Stop at 200. Guest TLS and a trusted child verified in separate boots. / 止于 200。分次启动验证来宾 TLS 和可信子进程。

## v0.7 Beta · [151–170](PLAN-151-170.md) · [Results / 实测](../PROGRESS.md) · [Resume / 交接](HANDOVER.md)

Guest-local text processing across boots, two fixed folders and stopped recovery. Stop at 170. / 两个固定目录，重启后系统内处理文本，停机恢复。止于第 170 批。

## 2026-12-23 · [141–150](PLAN-141-150.md) · [Results / 结果](../PROGRESS.md) · [Handover / 交接](HANDOVER.md)

Full reopened a local document across virtual boots. Host file and app bridge verified on the synthetic sample. Provider outcome unresolved. Stop at 150. / Full 虚拟重启后重开文档，宿主文件与应用通过合成样本联验。外部推理结果未决。止于第 150 批。

## 2026-12-23 · [131–140](PLAN-131-140.md) · [Evidence / 实测](../PROGRESS.md) · [Handover / 交接](HANDOVER.md)

Full USB and enrolled file workflows exercised in QEMU. Real provider client tested in isolation only. [#335](https://github.com/JayM0826/PAOS/issues/335) tracks delivery. Stop after 140. / QEMU 已验证纯 USB 与已登记文件流程，线上客户端仅做隔离联验。交付记录见 #335。止于第 140 批。

## 2026-12-23 · [121–130](PLAN-121-130.md) · [Evidence / 证据](../PROGRESS.md) · [Resume / 交接](HANDOVER.md)

Saved notes and offline paired renewal exercised on QEMU. Check [#324](https://github.com/JayM0826/PAOS/issues/324) for final status. Stop at 130. / 已在仿真验证便签留存与双端停机续期。最终核验见 #324。执行范围止于 130。

## 2026-12-23 · [111–120](ROAD-111-150.md) · [Results / 结果](../PROGRESS.md) · [Resume / 交接](HANDOVER.md)

Full workspace, notes, report insights and the three-profile virtual demo have been exercised. Check [#313](https://github.com/JayM0826/PAOS/issues/313) for the final merge, CI and restart record. Proposed next step is explicit saving with recovery. Credential renewal remains required before a 24-hour trial. Earlier entries are historical.

Full 桌面、便签、报告解读及三规格仿真演示已验证。合并、CI 及重启记录见 #313。下一步建议推进显式保存和恢复。24 小时验收仍须先验证凭据续期。以下为历史记录。

2026-12-23 UTC · [Micro regression / Micro 回归](../PROGRESS.md) · Retain the original virtual run and the subsequent test-only fix separately. / 分开记录原始仿真与后续测试修复。

## 2026-12-22 · [101–110 integration / 集成](INTEGRATION-101-110.md)

[Evidence / 证据](../PROGRESS.md) · [PR #303](https://github.com/JayM0826/PAOS/pull/303) · [Resume / 交接](HANDOVER.md)

Full, Edge and Micro share a tested virtual bundle. 21 cold launches and a separate 49-task eight-hour trial matched offline. Preserve the interrupted pair. Verify merged main and CI before starting any new work. First proposed dependency for 111 is a recoverable credential transition on disposable pairs. Await a new mandate.

三规格共用同一组已测仿真制品。21 次冷启动和独立八小时 49 项任务的离线核对一致。保留中断卷。后续先核对合并主线及 CI。建议第 111 批先在一次性卷对验证可恢复的凭据切换，尚未授权启动。

## 2026-12-22 · [Independent verification / 独立验证](QA.md)

[#300](https://github.com/JayM0826/PAOS/issues/300) · Check the tested SHA and environment before reusing evidence. Keep 101–110 separate until revalidated. / 复用证据前核对提交与运行环境。第 101–110 批预研保持隔离，复验后集成。

## 2026-12-21 · v0.7 Alpha · 96–100 · Unified operation / 统一系统与持久运行

[96 · Unified builds / 统一构建](https://github.com/JayM0826/PAOS/issues/294) · [97 · Independent services / 系统服务](https://github.com/JayM0826/PAOS/issues/295) · [98 · Persistent identity and reports / 持久身份与报告](https://github.com/JayM0826/PAOS/issues/296) · [99 · Personal domain / 个人计算域](https://github.com/JayM0826/PAOS/issues/297) · [100 · Unified acceptance / 整机联验](https://github.com/JayM0826/PAOS/issues/298)

[Plan / 计划](INTEGRATION-96-100.md) · [Decision / 架构](../spec/adr/ADR-044-unified.md) · [Progress / 进度](../PROGRESS.md) · [Handover / 交接](HANDOVER.md)

21 cold launches on one pair, then a separate 49-task run spanning 28801.393 s on the same build. / 同一对卷完成 21 次启动，另用同组制品连续完成 49 项任务，首末间隔 28801.393 秒。

Full, Edge and Micro run in isolation from production networks. The pair requires short-lived pre-enrollment. Inspect slow-host startup failures, certificate renewal and interrupted storage before a longer trial. [#291](https://github.com/JayM0826/PAOS/issues/291) stays unscored. Separate authorization starts isolated 101–110 development. Revalidate against merged main before integration. No physical activation or real model retry.

三规格在隔离环境联验。设备对需要预先配发短期凭据。长测扩展前应复核慢主机助理启动失败、证书续期与持久写入中断。#291 保留未计分状态。另获授权，已独立启动第 101–110 批，集成前须基于已合并主线复核。不激活实机、不重试真实模型。

## 2026-12-20 · 91–95 · PC boot and recovery / 电脑启动与恢复

[91 · Independent PC boot / 电脑独立启动](https://github.com/JayM0826/PAOS/issues/288) · [92 · Persistent pair / 跨进程持久卷](https://github.com/JayM0826/PAOS/issues/289) · [93 · Storage health / 存储核验与故障阻断](https://github.com/JayM0826/PAOS/issues/290) · [94 · Codex development adapter / Codex 研发联验](https://github.com/JayM0826/PAOS/issues/291) · [95 · Hardware and systems acceptance / 硬件适配与整机验收](https://github.com/JayM0826/PAOS/issues/292)

[Plan / 计划](INTEGRATION-91-95.md) · [Decision / 架构](../spec/adr/ADR-043-independent-boot.md) · [Progress / 进度](../PROGRESS.md) · [Handover / 交接](HANDOVER.md)

Independent RAM desktop and cross-process recovery have separate acceptance evidence. Keep the private state and credentials out of the image. Board probes ran in emulation only. Stop at 95. Review only for 96.

独立内存桌面与跨进程恢复分别验收。私有状态与凭据不得进入镜像。板级探测仅经仿真。止于第 95 批，第 96 批仅供复核。

One authorized Codex CLI turn exited successfully but the first parser rejected the response. Its raw output was discarded. Scores, token usage and cost remain unknown. The revised parser has only offline evidence. Do not retry without new approval.

一次获准的 Codex CLI 调用正常退出，首版解析器未接受回执，原始输出已丢弃。得分、词元和费用均未知。修订后的解析器只通过离线验证，未经新授权不得重试。

## 2026-12-20 · 86–90 · Resident system prototype / 常驻系统原型

[86 · Resident boot / 常驻运行](https://github.com/JayM0826/PAOS/issues/282) · [87 · Reopen identity and Core / 身份与核心恢复](https://github.com/JayM0826/PAOS/issues/283) · [88 · Repeated trusted collaboration / 持续可信协同](https://github.com/JayM0826/PAOS/issues/284) · [89 · Bounded model service / 受控推理服务](https://github.com/JayM0826/PAOS/issues/285) · [90 · Interactive joint acceptance / 交互联验](https://github.com/JayM0826/PAOS/issues/286)

[Plan / 计划](INTEGRATION-86-90.md) · [Decision / 架构](../spec/adr/ADR-042-resident.md) · [Reproduce / 复验](../distribution/resident/README.md) · [Measured results / 实测](../PROGRESS.md) · [Review and main CI / 审核与主线](https://github.com/JayM0826/PAOS/issues/286) · [Handover / 交接](HANDOVER.md)

The desktop, headless Edge and Micro share one task from admission to verified feedback. Local state survives guest restarts during the run. Confirming it survives loss of the host and testing real boards remain separate work. Keep ambiguous operations blocked. An approved online model is the normal inference path. This exercise uses only an isolated fixture.

桌面、无屏 Edge 与 Micro 完成同一任务的准入、执行、反馈与核对。本机状态在同一轮内跨来宾重启保留。宿主退出后的持久化与真实板级验证仍待开展。未决操作保持阻断。常规推理使用获准的线上模型，本轮仅用隔离替身。

Stop at batch 90. Review-only handoff for 91. / 止于第 90 批，第 91 批交接仅供复核。

## 2026-12-20 · 81–85 · Board candidates and native networking / 板级候选与原生网络

[81 · Full](https://github.com/JayM0826/PAOS/issues/276) · [82 · Edge + Micro](https://github.com/JayM0826/PAOS/issues/277) · [83 · Identity / 身份](https://github.com/JayM0826/PAOS/issues/278) · [84 · Network / 网络](https://github.com/JayM0826/PAOS/issues/279) · [85 · Acceptance / 验收](https://github.com/JayM0826/PAOS/issues/280)

[Integration / 计划](INTEGRATION-81-85.md) · [Decision / 架构决策](../spec/adr/ADR-041-link.md) · [Bench / 台架](../hardware/bench/README.md) · [Exercise / 联验](../distribution/link/README.md) · [Main and review / 主线与审核](https://github.com/JayM0826/PAOS/issues/280) · [Handover / 交接](HANDOVER.md)

Stop at 85. The PC diagnostic, Pi boot volume and ESP firmware are private bench candidates. No physical activation. The isolated Full and Edge guests authenticate each other before a fixed Micro read. Separate host provisioning and private UART remain trusted. Reopening a local identity is different from hardware custody. Keep the prior signed delegation lab as an independent regression.

止于第 85 批。PC 诊断、树莓派启动卷和 ESP 固件均为私有台架候选，未激活实机。隔离环境中，Full 和 Edge 相互认证后向 Micro 发起固定读取。实验信任配发端和私有串口。可重开本地身份库，尚无硬件密钥托管。保留原签名委托独立回归。

## 2026-12-20 · 76–80 · Board probes and autonomy / 板级探测与自治

[76 · Full / 只读 PC 探测](https://github.com/JayM0826/PAOS/issues/270) · [77 · Edge and Micro / 板级启动](https://github.com/JayM0826/PAOS/issues/271) · [78 · Delegation / 可信委托](https://github.com/JayM0826/PAOS/issues/272) · [79 · Edge recovery / 持久自治](https://github.com/JayM0826/PAOS/issues/273) · [80 · Joint acceptance / 三规格联验](https://github.com/JayM0826/PAOS/issues/274)

[Development start / 研发起点](https://github.com/JayM0826/PAOS/commit/54d6787164e8aa9b7a89f5a3f2511d6059bac1bf) · [Checkpoint baseline / 交接基线](https://github.com/JayM0826/PAOS/commit/4da89c343ade984a90662cf7dbf520b3d928c5e1) · [Final review and CI / 最终评审与复验](https://github.com/JayM0826/PAOS/issues/274) · G1, partial G3/G4/G6 · Pre-alpha.

| Question / 问题 | Result and boundary / 结果与边界 |
|---|---|
| What can the user test? / 用户可验证什么 | Observe controller classes, restart an accepted task and withhold the acknowledgment to see an uncertain result blocked. / 观察控制器类别，重启已接受任务，扣留执行确认后核验未决任务被阻断。 |
| What runs inside each guest? / 进入了哪些来宾 | Full validates local authority and signs. Edge verifies, persists a phase and restricts replay. Micro supplies a simulated reading and acknowledgment. The board probes run independently. / Full 核对本地授权并签名。Edge 验签、保存阶段并限制重放。Micro 模拟采样和回执。板级探测分开运行。 |
| Physical passes / 实机通过数 | 0. Only the host inventory was observed on actual equipment. No PAOS boot on physical hardware. / 零。实际设备上只读预检宿主硬件类别，未实机启动 PAOS。 |

[Plan / 分工](INTEGRATION-76-80.md) · [Reproduce / 复现](../distribution/autonomy/README.md) · [ADR-040](../spec/adr/ADR-040-autonomy.md) · [Handover / 交接](HANDOVER.md)

Stop at 80. Next decisions involve physical bench selection and independent time and rollback protection. Never reuse an experiment's private images. / 止于第 80 批。后续需明确实机台架、独立时间与防回退保障。不得复用含私钥的临时镜像。

## 2026-12-20 · 71–75 · Independent boots / 三规格独立启动

[Product checkpoint / 产品交接基线](https://github.com/JayM0826/PAOS/commit/2030957b7d1328b0b3c86158496a06ca320d3d6a) · [Review / 评审](https://github.com/JayM0826/PAOS/pull/268) · [Seven boots / 七次启动](https://github.com/JayM0826/PAOS/actions/runs/50609934260)

Use the merged revision for the next-session check. The original development baseline below records the starting point of the work. / 下一会话用合并后的提交核验，以下原始研发基线记录本轮起点。

[71 · Build three profiles / 统一构建](https://github.com/JayM0826/PAOS/issues/263) · [72 · Board support / 板级适配](https://github.com/JayM0826/PAOS/issues/264) · [73 · Independent runtimes / 独立运行](https://github.com/JayM0826/PAOS/issues/265) · [74 · Offline delegation / 离线委托](https://github.com/JayM0826/PAOS/issues/266) · [75 · Boot and reconcile / 联合启动与回执](https://github.com/JayM0826/PAOS/issues/267)

[Baseline / 基线](https://github.com/JayM0826/PAOS/commit/76d0379b2d3474efcf2ffb7eb4cbb4d3d79724b6) · [Source builds and seven boots / 源码构建与七次启动](https://github.com/JayM0826/PAOS/actions/runs/50607738426) · [Dual RTOS / 双 RTOS](https://github.com/JayM0826/PAOS/actions/runs/50607738431) · G1, partial G3/G4 · Pre-alpha.

| Delivery question / 交付三问 | Evidence and boundary / 证据与边界 |
|---|---|
| What can the user do now? / 用户新增能力 | Build a selected profile or all three. Power down the delegator and retrieve the result on a fresh boot. / 单选或同时构建三种规格。委托端关机，在新一次启动中取回结果。 |
| What entered the images? / 哪些能力已入镜像 | Linux 6.12.122 from source, UEFI x86-64 Full with local Core, ARM64 Edge with a fixed controller and Cortex-M3 Micro firmware. One retained RAM receipt at Edge. / 源码编译两种 Linux 6.12.122，UEFI x86-64 Full 运行本地 Core，ARM64 Edge 运行专用控制器，Cortex-M3 Micro 独立固件提供模拟能力。Edge 在内存保留一条回执。 |
| Which physical devices passed? / 哪些实机通过 | Zero, `not_run`. UART relay in QEMU. ESP32-S3 backends tested separately in emulation. / 实机为零。QEMU 串口中继，ESP32-S3 两种后端单独仿真。 |

[Plan / 计划](INTEGRATION-71-75.md) · [Build and replay / 构建与复验](../distribution/triad/README.md) · [ADR-039](../spec/adr/ADR-039-triad.md) · [Results / 实测](../PROGRESS.md) · [Previous / 上轮](INTEGRATION-66-70.md)

Stop at 75. Keep [earlier recovery limits](../distribution/continuity/README.md). Physical deployment, authenticated delegation and Edge recovery across power loss remain open. / 止于第 75 批。保留[已有恢复约束](../distribution/continuity/README.md)。实机部署、认证委托和 Edge 掉电恢复仍待验证。

## 2026-12-20 · 66–70 · Durable identity and recovery / 持久身份与恢复

[66 · Identity / 身份](https://github.com/JayM0826/PAOS/issues/257) · [67 · Device trust / 设备信任](https://github.com/JayM0826/PAOS/issues/258) · [68 · Isolated worker / 隔离服务](https://github.com/JayM0826/PAOS/issues/259) · [69 · Storage / 存储](https://github.com/JayM0826/PAOS/issues/260) · [70 · Recovery and main CI / 恢复与主线](https://github.com/JayM0826/PAOS/issues/261)

[Baseline / 基线](https://github.com/JayM0826/PAOS/commit/a735bdfc8a6d31450e43dcbb9695d24df4144853) · [Reproduce / 复现](https://github.com/JayM0826/PAOS/blob/a735bdfc8a6d31450e43dcbb9695d24df4144853/distribution/continuity/README.md) · [ADR-038](../spec/adr/ADR-038-continuity.md) · G1, partial G3/G4/G6 · Pre-alpha.

Five coordinated packages cover local authority, a fixed Linux worker and two boot scenarios. Stop at 70. Do not resume dispatch until uncertain work is reconciled. Production user enrollment, key custody and active failover remain open.

五个工作包覆盖本地授权、固定 Linux 服务和两种启动场景。第 70 批结束后停止。未决任务须先对账再处理。生产用户登记、密钥保管和可写故障切换仍待推进。

| Delivery question / 交付三问 | Evidence and boundary / 证据与边界 |
|---|---|
| What can the user do now? / 用户新增能力 | Rotate a user or device credential, suspend and retire a device, supervise a restricted measurement and inspect a prior receipt without restoring execution rights. / 可轮换用户或设备凭证、暂停与退役设备、监管受限测量服务，恢复历史回执时不恢复旧执行权。 |
| What entered the image? / 哪些能力已入镜像 | The optional UEFI image boots Core v2. Desktop observes the authenticated peer certificates and checks the enrollment anchor and recorded identities offline. User certificate admission, the isolated worker and archive tooling are separate Linux tests. / 选配 UEFI 镜像启动 v2 核心。桌面记录经过认证的对端证书，离线核对登记锚点和身份记录。用户证书准入、隔离服务与归档工具在 Linux 单独验证。 |
| Which physical devices passed? / 哪些实机通过 | Zero nominated or exercised, `not_run`. Virtual USB, three x86 guests and emulated Micro only. / 指定及实测均为零。仅虚拟 U 盘、三台 x86 来宾与仿真 Micro。 |

## 2026-12-20 · 61–65 · General Core phase one / 通用 Core 第一阶段

[61 · API / 接口](https://github.com/JayM0826/PAOS/issues/251) · [62 · Registry / 登记](https://github.com/JayM0826/PAOS/issues/252) · [63 · Scheduling / 调度](https://github.com/JayM0826/PAOS/issues/253) · [64 · Recovery / 恢复](https://github.com/JayM0826/PAOS/issues/254) · [65 · Image and main CI / 镜像与主线](https://github.com/JayM0826/PAOS/issues/255)

[Baseline / 基线](https://github.com/JayM0826/PAOS/commit/3ee5443a18841dc48123441eaa33e1367078de6b) · [Guide / 接口](https://github.com/JayM0826/PAOS/blob/3ee5443a18841dc48123441eaa33e1367078de6b/docs/GENERAL-CORE.md) · [ADR-037](../spec/adr/ADR-037-general-core.md) · G1 with G2/G3/G6 · Pre-alpha.

All five work packages address the twelve checks in §22.1 within the trusted Linux and QEMU reference configurations. The roadmap still requires persistent identities, stronger isolation and hardware verification. Stop at 65.

五个工作包按架构 §22.1 十二项标准在受信 Linux 和 QEMU 参考配置内验收。长期身份、更强隔离与实机验证仍待推进。止于第 65 批。

| Delivery question / 交付三问 | Evidence and boundary / 证据与边界 |
|---|---|
| What can the user do now? / 用户新增能力 | Start an empty domain, authorize multiple services for a task, execute independent tasks concurrently, resume an event subscription and inspect retained holds without a display or model. / 可从空白域为一项任务授权多个服务、并行处理不同任务、续读事件并检查未结预留，无须屏幕或模型。 |
| What entered the image? / 哪些能力已入镜像 | The optional UEFI image runs the headless Rust CLI on Desktop, Server and Edge. The desktop commits a six-step task and recovers it through Core. Each peer checks its own grants. Micro runs a separate minimal ELF. PC Live stays offline. / 选配 UEFI 镜像的三个角色均运行无屏 Rust 程序，桌面通过 Core 提交并恢复六步任务，对端单独验权。Micro 使用独立精简固件。默认 PC Live 保持离线。 |
| Which physical devices passed? / 哪些实机通过 | None nominated, none tested. The USB and four devices are emulated. Hardware remains `not_run`. / 指定与实测均为零。U 盘和四台设备均为仿真，实机未运行。 |

## 2026-12-20 · 56–60 · One task across two boots / 一项任务，两次启动

[56 · Confirmation / 确认](https://github.com/JayM0826/PAOS/issues/245) · [57 · State / 状态](https://github.com/JayM0826/PAOS/issues/246) · [58 · Admission / 准入](https://github.com/JayM0826/PAOS/issues/247) · [59 · Comparison / 比较](https://github.com/JayM0826/PAOS/issues/248) · [60 · Recovery and main CI / 恢复与主线](https://github.com/JayM0826/PAOS/issues/249)

[Baseline / 基线](https://github.com/JayM0826/PAOS/commit/44a08ee5b8b191512ab2d4754dbb462db0704459) · [Reproduce / 复现](https://github.com/JayM0826/PAOS/blob/44a08ee5b8b191512ab2d4754dbb462db0704459/distribution/assistant/README.md) · ADR-036 · G1/G2/G3/G4/G6. Pre-alpha. Five of five scoped packages implemented and integrated in one optional x86_64 QEMU image. The default PC image remains offline. Stop at 60. Batches 61–65 are planning only.

五个限定工作包已实现并在同一选配 x86_64 仿真镜像集成，仍为 Pre-alpha。默认 PC 镜像保持离线。到第 60 批交接即停，61–65 仅作规划。

| Delivery question / 交付三问 | Evidence and boundary / 证据与边界 |
|---|---|
| What can the user do now? / 用户新增能力 | Earlier guest checks and host inference were separate. Now the automated console confirms a comparison, gets a recommendation and recovers the same committed receipt after a cold boot. A pending task cannot be replayed. / 过去来宾检查与宿主推理分开。现可在仿真控制台确认比较、查看推荐，并在冷启动后取回相同的已提交回执。未决任务不得重发。 |
| What entered the image? / 哪些能力已入镜像 | The USB boots all three roles and the offline reader. The guest owns evaluation, selection, peer calls and the ledger. The lab supplies temporary enrollment, input and an anonymous state disk. Micro uses separate firmware. / 三种角色和离线恢复共用启动盘。来宾负责评测、选择、对端调用和记账。实验提供临时登记、模拟输入和匿名状态盘，Micro 另用固件。 |
| Which physical devices passed? / 哪些实机通过 | 0 tested, 0 nominated, `not_run`. Only QEMU was authorized. No physical USB, host power loss, persistent pairing or external model trial. / 实测 0 台，指定 0 台。仅授权仿真，未操作实物 U 盘，未验收宿主掉电、长期配对或外部模型。 |

## 2026-12-20 · 51–55 · Approved online routing / 经授权的线上优先调度

[51 · HTTPS](https://github.com/JayM0826/PAOS/issues/239) · [52 · CPU](https://github.com/JayM0826/PAOS/issues/240) · [53 · Ratings / 评价](https://github.com/JayM0826/PAOS/issues/241) · [54 · Ledger / 预算](https://github.com/JayM0826/PAOS/issues/242) · [55 · Integration and CI / 联验与主线](https://github.com/JayM0826/PAOS/issues/243)

[Source / 源码](https://github.com/JayM0826/PAOS/commit/fae85885e8312d4ce4b2030545ee730b6b18d5f6) · [Runbook / 复现](https://github.com/JayM0826/PAOS/blob/fae85885e8312d4ce4b2030545ee730b6b18d5f6/distribution/inference/README.md) · G3 · WP-033A/B · ADR-035. The new operator pilot exercises five linked targets in isolated Linux. Choose `online-first` for approved services. Use local inference only after opt-in and measured hardware admission. Keep the PC and guest boot paths offline. External inference and formal CTS remain unverified. Stop after 55.

隔离 Linux 中完成五个工作包的联验。经特定目的地授权后，线上服务是常规推理路径。硬件满足要求并单独选择后才可本地执行。现有 PC 和来宾启动路径保持离线。真实外部推理与正式 CTS 未验收。止于第 55 批。

## Batch 50 · Integrated checkpoint / 第 50 批主线交接

[PR #237](https://github.com/JayM0826/PAOS/pull/237) · [Integrated source / 已集成源码](https://github.com/JayM0826/PAOS/commit/00fa786820049357caceb09cb824b72917858eff) · [Branch CI](https://github.com/JayM0826/PAOS/actions/runs/50571215702) · [PR CI](https://github.com/JayM0826/PAOS/actions/runs/50571220123) · [Main CI / 主线验证](https://github.com/JayM0826/PAOS/actions/runs/50571996522) · [Final status / 最终状态](https://github.com/JayM0826/PAOS/issues/236)

The tested branch `5ff5653`, PR merge candidate `22a8cd2` and squash commit `00fa786` share the same tree `f23439949966f64dbd1751496ea45ec6c3a12a3a`. The squash preserved files without retaining the individual branch commits as ancestors. The strict resume check rejected that earlier baseline. Use the integrated commit for the handover. This checkpoint changes records only.

受测分支、PR 待合并版本与主线压缩提交的文件树一致。压缩合并保留了文件，原分支提交未成为主线祖先。严格交接检查拒绝旧基线，因此交接改用已集成的主线提交。本次仅更新记录。

Both revised pre-merge workflows passed all six jobs, including the disrupted run with 25 checked events. Local Linux passed 89 module tests, 403 distribution regressions and 15 runner tests. Two fresh guest runs on the revised observer passed (normal 38.610 s, interrupted 30.574 s). Separately enrolling Server in another group stopped guest authentication before dispatch. The unpacked lab kit passed the link-loss check without an external network. Follow the links above for exact main outcomes. No hardware activation or formal CTS decision. Stop at 50.

修订后的两条合并前流水线各六项作业均通过，含断网场景 25 条事件。Linux 本地通过模块测试 89 项、发行回归 403 项和测试器 15 项。更新观察程序后两次完整冷启动均通过，正常 38.610 秒，断网重连 30.574 秒。将服务器登记到不同设备组后，来宾在派发前拒绝认证。解压交付包后在无外网环境再次跑通断网场景。各主线结论以上方链接为准。未激活硬件或变更正式 CTS 状态，止于第 50 批。

## 2026-12-20 · Batches 46–50 · Isolated UEFI network / 同一镜像与隔离网络联验

[46 · Runtime / 运行时](https://github.com/JayM0826/PAOS/issues/232) · [47 · Image / 镜像](https://github.com/JayM0826/PAOS/issues/233) · [48 · Discovery / 发现](https://github.com/JayM0826/PAOS/issues/234) · [49 · Admission / 准入](https://github.com/JayM0826/PAOS/issues/235) · [50 · Results and main CI / 联验及主线 CI](https://github.com/JayM0826/PAOS/issues/236)

[Plan / 路线](https://github.com/JayM0826/PAOS/blob/main/management/INTEGRATION-46-65.md) · [Reproduce / 复现](https://github.com/JayM0826/PAOS/blob/main/distribution/fabric/RUN.md) · ADR-034 · G1/G2/G3/G5/G6 · WP-011/013/021/033B/053/060/061 · implementation / 实现 `252a25cf85`.

Three x86_64 guests boot the same read-only USB disk. The operator approves one temporary group. Guest Ethernet carries discovery and authenticated service calls. Desktop requests one memory check, the CLI verifies the local route and Edge returns the indicator receipt. A new viewer renders the result. The normal and link-loss runs agreed across 23 and 25 application events respectively. The test also checks three UEFI starts, role addresses, clean exits and the pixels of both frames.

三台 x86_64 来宾从同一只读 U 盘镜像启动。操作者批准本轮临时设备组，来宾经以太网发现并认证调用。桌面发起一次内存检查，CLI 核验本地路由，Edge 返回指示器回执，新面板显示结果。正常和断网重连场景分别核对 23、25 条应用事件，另验三次 UEFI 启动、角色地址、正常退出及两帧面板像素。

No physical activation, persistent trust, real inference or interrupted-task recovery. All 118 system CTS cases and 10 language evaluations remain `not_run`. Planning ends at 65. Implementation stops at 50.

未激活实机，未验收持久信任、真实推理或执行中断恢复。118 项正式 CTS 及 10 项语言评估仍为 `not_run`。路线至第 65 批，实施止于第 50 批。

## 2026-12-19 · Batch 45 · Schedule across four emulated peers / 四机发现、信任与调度联验

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/226) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060 · REQ-004/006/009/017/024/097–098/102 · ADR-033 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/MESH-41-45.md)

Local WSL Linux built the roles with a locally compiled headless CLI. Four QEMU guests completed the gateway exchange. The final integration test selected B with 634192 versus 632932 available KiB, verified ACK 1 NORMAL and replayed all 26 events. All 403 distribution cases passed in 57.945 s. The 15 runner tests passed separately. / 本地 Linux 使用本机编译的无屏核心构建角色，四机完成网关协作。最终集成测试中 B 可用 634192 KiB，高于 A 的 632932 KiB，B 获选。确认回执 ACK 1 NORMAL，复核 26 条事件。403 项发行测试 57.945 秒通过。另有 15 项运行器测试通过。

Implementation / 实现 `ae9d475c11`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/226). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项 CTS 与 10 项语言评估未运行。

## 2026-12-19 · Batch 44 · Resource-aware one-shot placement / 智能资源选择与单次派发

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/225) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060 · REQ-006/017/018/024/097–098/102 · ADR-033 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/MESH-41-45.md)

Local Linux passed all 39 mesh tests including 17 scheduler cases. Paired C server fixtures and actual gateway TLS switched the winner after reversing available capacity. Intelligence scores are fixed lab fixtures. No paid service or network request. / 本地 Linux 通过全部 39 项测试，含 17 项调度用例。两个 C 服务进程配合真实网关 TLS，在反转可用容量样本后切换目标。智能评分采用固定实验样本，无付费服务或外部请求。

Implementation / 实现 `b38252f922`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/225). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项 CTS 与 10 项语言评估未运行。

## 2026-12-19 · Batch 43 · Mutual TLS between local gateways / 本地网关双向认证

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/224) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060 · REQ-004/009/022–024 · ADR-033 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/MESH-41-45.md)

Linux passed 22 discovery and gateway tests with warnings as errors. Windows passed 12 transport tests. The isolated builder now explicitly supplies OpenSSL. Both gateways verify identities using temporary credentials. Physical guests and their serial segments remain unauthenticated. / 本地 Linux 以警告作错误通过 22 项发现与网关测试，Windows 通过 12 项传输测试。构建器显式安装 OpenSSL，网关双向核对临时凭据。物理设备和串口段尚未认证。

Implementation / 实现 `3af7308a11`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/224). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项 CTS 与 10 项语言评估未运行。

## 2026-12-19 · Batch 42 · Discover live peers and server capacity / 自动发现与容量采集

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/223) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060 · REQ-004/009/022–024 · ADR-033 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/MESH-41-45.md)

Local Linux passed 10 discovery and 9 guest tests and rebuilt the roles. Two simultaneous QEMU servers reported 633408 and 633412 available KiB to a registry in reverse slot order and shut down idle. The original headless and Micro checks still pass. / 本地 Linux 通过 10 项发现及 9 项来宾测试并重建角色。并发启动两台 QEMU 服务器，按反向槽位次序登记，实测可用内存分别为 633408 和 633412 KiB，随后均空闲关机。原无屏及 Micro 验证仍通过。

Implementation / 实现 `6382a0f81c`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/223). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项 CTS 与 10 项语言评估未运行。

## 2026-12-19 · Batch 41 · Parallel Linux verification / 本地 Linux 并行验证

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/222) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060 · REQ-005/006/091–093 · ADR-033 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/MESH-41-45.md)

Debian 13 on local WSL 2 ran 331 tests in four workers in 59.624 s without skips. All 15 runner tests passed. Two lab runs built three Linux roles and a trimmed Cortex-M image using a verified batch 40 headless CLI. Edge and Server booted, and ARM confirmed both statuses. Final run took 17.944 s. / 本地 WSL 2 的 Debian 13 四路并行 59.624 秒通过 331 项，无跳过。15 项运行器测试通过。两次使用已核验的第 40 批无屏 CLI 构建三个 Linux 角色与精简 ARM 固件，Edge 和 Server 启动，ARM 确认两种状态，末次用时 17.944 秒。

Implementation / 实现 `93ad02622e`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/222). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项 CTS 与 10 项语言评估未运行。

## 2026-12-19 · Batch 40 · Cooperate across x86_64 and Cortex-M / 跨 x86_64 与 Cortex-M 协同演示

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/216) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060/062 · REQ-003/005/006/014/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PROFILES-36-40.md)

On Windows, four combined suites ran 331 cases with 32 platform skips. All other cases passed. Verify ARM boots and the four-guest result at the exact merge. The three Linux guests and one Cortex-M3 use a trusted local serial relay. / Windows 四组共 331 项，32 项因平台限制跳过，其余通过。ARM 启动和四机结果须以准确合并版本复验。三台 Linux 来宾与一块 Cortex-M3 通过受信本地串口中继协作。

Implementation / 实现 `65f865af78`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/216). 118 CTS + 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未执行。

## 2026-12-19 · Batch 39 · Offline cooperation policy and receipt / 离线协同策略与执行回执

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/215) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060/062 · REQ-003/005/006/014 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PROFILES-36-40.md)

Windows Python 3.11 passed 25 focused policy and relay tests. The synthetic decision at 20% emits SHOW 1 NORMAL, and a duplicate is denied. The forthcoming four-guest run must supply a real receipt. / Windows 通过 25 项策略和中继专项测试。合成样本在可用内存恰好 20% 时发出 SHOW 1 NORMAL，重复交付遭拒。真实回执由后续四机实验提供。

Implementation / 实现 `a4a5b9b7d7`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/215). 118 CTS + 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未执行。

## 2026-12-19 · Batch 38 · Unified build and artifact verification / 统一构建入口与产物核验

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/214) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060/062 · REQ-005/006/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PROFILES-36-40.md)

Windows Python 3.11 passed 31 of 33 Forge tests with two platform skips. CI builds five plans and the trimmed Micro variant, compares PC and Linux outputs against independent builds, and checks all six records before boot. / Windows 的 33 项构建测试中 31 项通过，2 项受平台限制跳过。CI 构建五种组合及 Micro 精简版，与独立构建核对 PC 和 Linux 产物，在协同实验前检查全部六份清单。

Implementation / 实现 `fa1ea7834b`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/214). 118 CTS + 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未执行。

## 2026-12-19 · Batch 37 · Boot a Cortex-M Micro image / 构建并启动 Cortex-M Micro 固件

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/213) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060/062 · REQ-005/006/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PROFILES-36-40.md)

[First Linux run](https://github.com/JayM0826/PAOS/actions/runs/50514781307) passed 26 tests but timed out on UART. Re-arm RX before READY and repeat the emulator run. / 首次 Linux 运行通过 26 项测试，随后串口超时。就绪前重新唤醒接收端并复测。

Windows host tests passed 25 of 26 with one POSIX skip. Local Clang and LLD produced repeatable ARM images with and without the diagnostic strings. Verify both boots and denial paths in Linux CI. / Windows 本地 26 项中 25 项通过，1 项限 POSIX。Clang 和 LLD 重复构建两版 ARM 固件，验证诊断字符串随裁剪移除。两版启动与拒绝路径由 Linux CI 另验。

Implementation / 实现 `cfaebd2073`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/213). 118 CTS + 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未执行。

## 2026-12-19 · Batch 36 · Profile and build selection / 分离运行规格、硬件和界面

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/212) · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060/062 · REQ-005/006/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PROFILES-36-40.md)

Windows Python 3.11 passed seven catalog tests including 72 selector combinations. Omitting Micro diagnostics retains the indicator. Removing mandatory authorization is rejected. / Windows Python 3.11 通过七项选择器测试，覆盖 72 种组合。移除 Micro 诊断保留指示器，移除必要授权校验遭拒。

Implementation / 实现 `a450add472`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/212). 118 CTS + 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未执行。

## 2026-12-19 · Batch 35 · Verify replacement, failure isolation and handover / 核验替换、故障隔离与交接

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/206) · G0/G1/G3/G4/G6 · WP-033B/053A/060/062 · REQ-003/014/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/UI-31-35.md)

[The Linux preview](https://github.com/JayM0826/PAOS/actions/runs/50503402118) passed 59 lab tests, the isolated build, role inventories and the two- and three-guest runs. One controller continued across panel failure and replacement in host tests. The QEMU walkthrough shut the panel down normally. The final build is tied to archived sources. Recheck merged evidence on [#206](https://github.com/JayM0826/PAOS/issues/206).

Linux 预检通过 59 项实验测试、隔离编译、镜像清单和双机、三机运行。宿主进程测试覆盖面板崩溃和替换，三机仿真覆盖面板正常关闭。最终构建统一采用归档源码。合并后实证见任务单。

Implementation / 实现 `92680c88e9`. [PR and main results / PR 与主线结果](https://github.com/JayM0826/PAOS/issues/206). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 34 · Finish a three-guest task with Desktop detached / 三台访客在桌面退出后完成任务

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/205) · G0/G1/G3/G4/G6 · WP-033B/053A/060/062 · REQ-003/014/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/UI-31-35.md)

[Preview 50501583899](https://github.com/JayM0826/PAOS/actions/runs/50501583899) showed the controller at PID 137 and a panel change from 138 to 139. The recorded result arrived on the same run between panel exit and restoration. All 12 archived files and four frames were checked independently. Recheck the integrated build. The lab uses an isolated relay. The demonstration deliberately withholds the sample until the panel has exited. The later batch also exercises delivery with the panel left open.

组合预检的控制器 PID 为 137，面板从 138 换到 139，面板退出后收到同一运行的结果。独立核验了 12 个归档文件与四帧画面。集成版本另验。隔离中继为演示刻意等面板退出再启动采样，下一批同时覆盖面板保持打开时交付。

Implementation / 实现 `e8aac85503`. [PR and main results / PR 与主线结果](https://github.com/JayM0826/PAOS/issues/205). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 33 · Boot two independent headless roles / 启动两个独立无屏节点

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/204) · G0/G1/G3/G4/G6 · WP-033B/053A/060/062 · REQ-003/014/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/UI-31-35.md)

Two RAM-only guests relay a live Edge sample to a bounded Server route. Review fixed abnormal node exit handling, the virtual memory bound and final serial frame ordering. A combined preview [50501583899](https://github.com/JayM0826/PAOS/actions/runs/50501583899) demonstrated cold boot. Recheck the exact integrated revision. This intermediate Server packages the regular CLI, including an unused HTML export. Batch 35 trims it.

两台内存访客转交 Edge 实时样本，由 Server 执行受限路由。评审修正了异常退出、内存上限与串口末帧时序。组合预检已演示冷启动，正式集成版本须复测。此中间版 Server 使用常规 CLI，含未调用的 HTML 导出，第 35 批裁剪。

Implementation / 实现 `3543e3a2c3`. [PR and main results / PR 与主线结果](https://github.com/JayM0826/PAOS/issues/204). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 32 · Separate the PC session from its front end / 拆分 PC 会话与前端

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/203) · G0/G1/G3/G4/G6 · WP-033B/053A/060/062 · REQ-003/014/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/UI-31-35.md)

A separate worker owns the boot allowance. Only a verified shutdown handshake ends the PC session. X replaces the front end. Review identified a renderer lifetime race and the child now checks its parent. Windows passed the focused lifecycle, display and probe tests where supported. Linux IPC and a fourth cold boot are required in CI. The separate session summary stays in the job log.

独立服务管理开机额度。仅关机握手结束 PC 会话。按 X 替换前端。评审发现渲染子进程可能残留，已增加父进程核验。本机通过适用的生命周期、画面和探针专项测试。Linux 进程通信及第四次冷启动由 CI 验证，会话摘要单列在作业日志。

Implementation / 实现 `9ad83633ef`. [PR and main results / PR 与主线结果](https://github.com/JayM0826/PAOS/issues/203). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 31 · Make the six UI independence rules testable / 确立六条界面解耦规范

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/202) · G0/G1/G3/G4/G6 · WP-033B/053A/060/062 · REQ-003/014/091–093 · ADR-032 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/UI-31-35.md)

The two architecture editions and ADR-032 now distinguish a renderer fallback, a closed desktop, a service restart and a headless image. The specification, layout, pilot, bilingual and handover checks passed on the architecture change. Runtime verification follows in 32–35.

两版规范和 ADR-032 分列渲染回退、桌面退出、服务重启与无屏镜像。架构改动已通过规范、布局、原型、双语和交接检查。运行验收分配给第 32–35 批。

Implementation / 实现 `a92e105b35`. [PR and main results / PR 与主线结果](https://github.com/JayM0826/PAOS/issues/202). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 30 · Verify the integrated USB candidate / 统一启动盘整包复验

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/196) · G1/G3/G5/G6 · WP-060/062/033B · REQ-089–105 · ADR-031 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PC-26-30.md)

Review the same USB image across the original boot, a separate serial-free boot and the bilingual System walkthrough. Verify recovery and isolated state separately. See [the final evidence](https://github.com/JayM0826/PAOS/issues/196) after merge. No hardware is activated.

核对同一 U 盘镜像在常规启动、无串口独立启动和双语系统页演示中的证据。恢复与独立状态实验分列。合并后最终结果见任务单。未操作实机。

The preflight [50493852146](https://github.com/JayM0826/PAOS/actions/runs/50493852146) supplied 75 hashed files and 34 frames. The final offline verifier rejected changed log order and replaced screenshots. All 15 local non-Rust command groups on the same implementation passed. The guest and image inputs are unchanged since the preflight.

组合预检提供 75 项文件摘要和 34 张截图。最终离线检查已拒绝篡改的日志顺序和替换画面。同一实现通过 15 组本机非 Rust 入口检查。预检后未更改来宾和镜像构建输入。

Implementation / 实现 `303cc85077`. Final PR and main evidence belongs on the tracking issue. Only emulation is in scope. All 118 CTS and 10 language evaluations remain `not_run`. / 正式 PR 及主线实测回填任务单。仅限仿真。118 项 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 29 · Prevent premature confirmation / 防止提前确认

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/195) · G3/G5 · WP-011/033B · REQ-089–105 · ADR-031 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PC-26-30.md)

Linux terminal checks discard input already queued at the end of prompt rendering. Cancellation and the normal confirmed read remain distinct. The PTY tests passed in the combined preflight [50493150578](https://github.com/JayM0826/PAOS/actions/runs/50493150578). Terminal bytes do not identify a physical key release.

Linux 终端在确认提示绘制完成时拒绝此前排队的输入。取消与确认读取相互独立。组合预检已运行伪终端测试。仅凭终端字节无法识别实体按键松开事件。

Implementation / 实现 `86f2f352d9`. Final PR and main evidence belongs on the tracking issue. Only emulation is in scope. All 118 CTS and 10 language evaluations remain `not_run`. / 正式 PR 及主线实测回填任务单。仅限仿真。118 项 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 28 · One image with a live System page / 一张镜像中的实时系统页

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/194) · G1/G6 · WP-053A/060 · REQ-089–105 · ADR-031 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PC-26-30.md)

Use 4 for a fresh Rust observation, R to repeat it, L / T to keep the values while changing language or output mode. The integration fixed a stale command badge and bound system screenshots to their page names. Source and display are local. Interface count does not imply network connectivity.

按 4 调用 Rust 获取系统实测，R 重新采样，L 和 T 在切换语言及输出方式时复用原值。修正了命令状态显示，按页绑定截图摘要。采集和显示均在本机完成，接口数量不代表联网状态。

Implementation / 实现 `5e521a0c60`. Final PR and main evidence belongs on the tracking issue. Only emulation is in scope. All 118 CTS and 10 language evaluations remain `not_run`. / 正式 PR 及主线实测回填任务单。仅限仿真。118 项 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 27 · Read-only Rust system status / Rust 只读系统状态

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/193) · G1/G3 · WP-001/060 · REQ-089–105 · ADR-031 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PC-26-30.md)

The network and storage readers return totals only. The CLI rejects partial or invalid results before opening the pilot database. Windows GNU passed 44 CLI tests and 11 negative process checks with synthetic input. The independent reviewer checked fixed data sources, bounds and redaction. The on-screen guest invocation belongs to batch 28.

网络与存储读取器仅返回汇总值。命令在打开试点数据库前拒绝不完整或异常结果。Windows GNU 通过 44 项 CLI 测试与 11 项进程拒绝验证，使用合成输入。独立审查已核对固定来源、读入上限和脱敏。屏幕调用在第二十八批验收。

Implementation / 实现 `e41428aa2b`. Final PR and main evidence belongs on the tracking issue. Only emulation is in scope. All 118 CTS and 10 language evaluations remain `not_run`. / 正式 PR 及主线实测回填任务单。仅限仿真。118 项 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Batch 26 · Boot without a serial port / 无串口启动

[Tracking / 任务](https://github.com/JayM0826/PAOS/issues/192) · G1/G6 · WP-060/062 · REQ-089–105 · ADR-031 · [Plan / 计划](https://github.com/JayM0826/PAOS/blob/main/management/PC-26-30.md)

The earlier stop at 25 was extended through 30. The original launch required a serial device. PID 1 and the guest now have a local fallback. The serial selection tests passed, including a failed first write. The new no-UART test must find the PAOS glyphs, a fresh sample and a guest shutdown. See #187 for the accepted previous build.

原有第 25 批停止点已延至 30。旧版依赖串口，本版为初始进程和来宾加入本地回退。串口选择测试通过，包括首次写入失败。无串口实验须验证 PAOS 字形、刷新采样及来宾关机。上轮验收见 #187。

Implementation / 实现 `6038960d5f`. Final PR and main evidence belongs on the tracking issue. Only emulation is in scope. All 118 CTS and 10 language evaluations remain `not_run`. / 正式 PR 及主线实测回填任务单。仅限仿真。118 项 CTS 和 10 项语言评估仍未运行。

## 2026-12-19 · Confirmed local query and Live candidate / 本机查询与 Live 候选

Batch 25 · Confirmed local query and Live candidate / 本机查询与 Live 候选 · #187 · v0.6 Alpha G1/G3/G5/G6 · WP-011/012/033A/033B/053A/062 · REQ-089–105 · ADR-021/028/029

The owner authorized 21–25 only. Direct coordination took over during 21. The eight specialist assignments reused seven early drafts. No continuous mode. The PC candidate uses a read-only USB image, a RAM session, a bilingual guest UI and one preset memory question. See [operation and verification](https://github.com/JayM0826/PAOS/blob/main/distribution/pc/LIVE.md).

所有者仅授权第二十一至二十五批。第二十一批中途由主进程接管，八名专项人员复用七份提前开发的草稿，未开启持续模式。PC 候选采用只读 U 盘镜像、内存会话、双语访客界面及一条预置内存问题。参见[操作与验收](https://github.com/JayM0826/PAOS/blob/main/distribution/pc/LIVE.md)。

Merged predecessors [#183](https://github.com/JayM0826/PAOS/pull/183), [#188](https://github.com/JayM0826/PAOS/pull/188), [#189](https://github.com/JayM0826/PAOS/pull/189) and [#190](https://github.com/JayM0826/PAOS/pull/190) through `92f234d`. [Preflight 50488254866](https://github.com/JayM0826/PAOS/actions/runs/50488254866) at `7e16c9c` passed 125 PC tests, two clean builds, UEFI USB boot, guest display checks, confirmation and manual snapshot agreement, internal disk monitoring, separate rescue, renderer failure recovery and two diagnostic boots with one disposable FAT32 state volume. A cancellation consumes one local model launch and authorizes no target read. The state fixture uses synthetic input. It neither stores the Live session nor establishes durability on hardware.

前四批已合并至 `92f234d`。预检 `7e16c9c` 通过 125 项 PC 测试、两次干净构建、UEFI 虚拟 U 盘启动、访客显示检查、确认与手动快照比对、内盘监控、独立救援、渲染故障恢复及共用一个临时 FAT32 卷的两次诊断启动。取消消耗一次本地模型调用，目标读取未获授权。状态盘实验使用合成输入，不保存 Live 会话，实机持久性未验证。

Require final PR and merged main checks including x86_64 and AArch64 labs. Verify the exact main archive against the PC job log and record the outcome on [#187](https://github.com/JayM0826/PAOS/issues/187). Physical boot, independent physical rescue, signed distribution, installation, general language understanding and production authorization remain unverified. All 118 CTS and 10 language evaluations remain not_run. Stop after 25.

须复验最终 PR、合并主线及双架构实验。按 PC 作业日志独立校验对应主线归档并在 #187 留存结果。实机启动与独立救援、签名发行、安装、通用自然语言理解及生产授权未验证。118 项系统 CTS 与 10 项语言评价仍未运行。第二十五批后停止。

### Earlier checkpoints / 历史交接

## 2026-12-19 · Native graphical home and service visibility / 原生图形主页与服务可见性

Batch 24 · Native graphical home and service visibility / 原生图形主页与服务可见性 · #186 · G1/G3/G5/G6 WP-053A/060 · REQ-031/089–093/098 · ADR-028/029

Render guest data in English and Chinese. Keep navigation, console access and caller-filtered discovery independent from model authority. / 在访客系统直接绘制中英文界面。导航、文本回退及按调用者过滤的服务发现均不依赖模型授权。

Batch 23 merged via #189 at `6b5bdeb`. The prior PC probe 50486156556 recorded zero internal writes and matching disk digests. Probe `b4aaed2` passed QMP screens and a separate renderer crash boot in 50486359599. / 第二十三批已合并，保护预检记录内盘零写入且摘要一致。图形预检通过 QMP 画面与独立渲染崩溃启动验证。

Retest the final tree in CI. Pointer input, physical display compatibility, production model authorization and CTS remain unverified. / 最终树仍须 CI 复验。指针输入、实体显示兼容性、生产模型授权和 CTS 未验证。

### Earlier checkpoints / 历史交接

## 2026-12-19 · Internal disk protection and rescue / 内盘保护和救援仿真

Batch 23 · Internal disk protection and rescue / 内盘保护和救援仿真 · #185 · G6 WP-062 · G3 WP-033A/B · REQ-089–093/094–105 · ADR-028/029

Monitor a writable disposable SATA disk until guest shutdown, require volatile reset and compare firmware entries. Test missing and damaged USB, a separate RAM rescue path and six-vector rating changes. / 监控可写虚拟 SATA 盘直至关机，检查易失复位及固件启动项。覆盖缺失和损坏介质、独立内存救援路径及六题评级变化。

Batch 22 merged via #188 at `02ab823`. Probe `32b6ef0` passed PC run 50486156556. The final checks strengthen marker ordering and refusal of inconsistent samples. Local PC suite ran 61 tests with six platform skips. / 第二十二批已合并，预检通过 PC 实验。最终检查加强了标记顺序与样本一致性核验，本地执行 61 项，6 项平台跳过。

Direct kernel rescue tests a separate virtual path only. Physical media, independent hardware recovery and CTS remain untested. Recheck final CI. / 内核直启救援仅验证独立虚拟路径。实物介质、独立硬件救援与 CTS 未测，仍须复验最终 CI。

### Earlier checkpoints / 历史交接

## 2026-12-19 · Virtual USB cold boot / 虚拟 U 盘冷启动

Batch 22 · Virtual USB cold boot / 虚拟 U 盘冷启动 · #184 · G6 WP-060/061 · G3/G5 WP-033B/053A · REQ-089–093/098/104 · ADR-028/029

UEFI x86_64 removable boot with read-only media, local display and keyboard. Add precise operation probes on both existing lab targets. / 从只读 UEFI x86_64 可移动介质启动，使用本地屏幕和键盘。两种实验架构均补充精确操作探针。

Batch 21 merged at `9e2120e` via #183 after two repairs and independent re-review. Probe `cb24dd5` passed two builds, USB cold boot and keyboard shutdown in run 50484461327. The final harness also requires the EFI, RAM and operator marker. / 第二十一批两轮修复后独立复审通过并合并。先导镜像通过双构建、USB 冷启动和键盘关机。最终验收增加固件、内存与用户标记校验。

Check final CI and reject missing probes or altered routes. Physical startup, secure boot and CTS remain untested. / 核验最终 CI，拒绝缺探针或篡改路由。实机启动、安全启动和 CTS 均未测。

### Earlier checkpoints / 历史交接

## 2026-12-19 · Batch 21 · PC Live / 第二十一批 · PC Live

Batch 21 · x86_64 UEFI PC Live · partial / 第二十一批 · 部分演示 · G6 · WP-060/061/062 · REQ-089–093 · ADR-021/028. Offline routing / 离线路由 · G3/G5/G6 · WP-033B/053A · REQ-098/104 · ADR-029.

Windows fixtures demonstrate volatile navigation and reject missing drivers, shared rescue dependencies and forged dispatch. See [evidence](../PROGRESS.md) and [proposed batch 22](HANDOVER.md). / Windows 夹具演示易失会话导航，拒绝缺驱动、救援依赖重叠和伪造派发。详见证据与第 22 批提案。

Second repair · At `7800c2f` the Windows pipe fixture stayed open after `ESC ]`, 500 ms idle and `2q` until a terminator and fresh keys arrived. At `0b9cd45040` Linux waits up to 150 ms between escape bytes. The new pseudo-terminal test expects tasks and controlled shutdown after 500 ms idle without EOF. Linux recovery remains unverified. / 第二次修复 · 旧版 Windows 管道夹具收到上述序列、空闲 500 毫秒再按 `2q` 后仍等待，补发终止符并重新按键后才退出。新版 Linux 转义字节间最多等待 150 毫秒。新增伪终端测试要求空闲 500 毫秒后无需关闭输入即可查看任务并正常关机，Linux 恢复效果待验证。

Windows fixture comparison with `ESC [ 17 ~` followed by `2q` showed one unintended device read at `dd9ef73` and zero at `f434f80a7a`. The bilingual guide now uses `route_audit.py` for both lab architectures and includes its tests. / Windows 夹具输入上述转义序列后按 `2q`，修复前误读设备一次，修复后为零。双语指南现对两种实验架构均使用路由审计工具并列出测试。

Coordinator review, pinned Linux build, both lab regressions, real archive replay, merge and main CI remain unverified. No emulator run here. USB assembly and boot follow in 22, disk protection and rescue in 23, graphics in 24 and confirmed query in 25. Physical boot and recovery remain blocked and untested. Gates unchanged, 118 CTS and 10 language evaluations remain not_run. / 协调方评审、锁定环境 Linux 构建、双架构回归、真实归档回放、合并及主线 CI 待核。本次未运行模拟器。第 22 批组装镜像并验证 USB 启动，第 23 批验证磁盘保护与救援，第 24 批图形界面，第 25 批确认查询。实机启动和恢复受阻未测。门禁不变，118 项 CTS 与 10 项语言评估仍未运行。

## 2026-12-19 · PC Live rollout / PC Live 研发启动

Batch 20 merged via [#180](https://github.com/JayM0826/PAOS/pull/180) at `3198de3`. Main CI runs [50462659156](https://github.com/JayM0826/PAOS/actions/runs/50462659156) and [50462659111](https://github.com/JayM0826/PAOS/actions/runs/50462659111) passed. / 第二十批已合并，主线两项工作流复验通过。

The owner authorized batches 21–25 under BatchRelay v0.6. Follow the [Live roadmap](../docs/PAOS-LIVE-ROADMAP.md) and [integration contract](../distribution/pc/CONTRACT.md). Develop independent modules across batches with up to eight agents. Check each candidate against its actual predecessor. Review, test and merge in order. Stop after 25. No continuous mode, physical operations or public release.

所有者已授权 BatchRelay v0.6 执行第二十一至二十五批，取代此前第二十批停止安排。遵循 [Live 路线](../docs/PAOS-LIVE-ROADMAP.md)和[集成约定](../distribution/pc/CONTRACT.md)，最多八个 Agent 跨批次分模块并行，逐批在实际前序主线上复验、审核与合并。第二十五批后停止。不开启持续模式，不操作实物设备，不公开发行。

21 · PC profile / PC 配置 → 22 · virtual USB cold boot / 虚拟 U 盘冷启动 → 23 · protection and rescue / 保护与救援 → 24 · guest graphics / 访客图形界面 → 25 · confirmed local query / 确认后本机查询。

### Earlier record / 前序记录

2026-12-19 · [Management / 研发管理 #145](https://github.com/JayM0826/PAOS/issues/145) · [Handover / 交接](HANDOVER.md) · [Evidence / 证据](../PROGRESS.md) · [Batch rules / 批次规则](BATCHES.md)

## v0.6 Alpha development plan / 研发计划

Batch 20 · G3/G5/G6 WP-033A/B, WP-053A, WP-060 · REQ-031/034/094–105 · ADR-021/028/029 · `2cb736c4` (#178 merged) → `a7fb1743`. Local routing demonstrated on Windows and both QEMU targets. Coverage remains partial. / 第十九批已合并。第二十批已在 Windows 和双架构虚拟机演示本地路由，仅覆盖部分需求。

An interrupted module resumed successfully from receipts after three failed automated restarts. / 一项模块任务中断，自动重启三次均失败，随后依据回执成功续接。

At `973a1918`, replay accepted 49/50 with context selected and a fixture used 90. Both `status-v1` scores now require exact integers in {0, 16, 33, 50, 66, 83, 100} from floor(100 × correct / 6). On both architectures and boots, tests coordinate selection, nested profile and scratch estimate. Context passes at 33/50 and fails at 49/50 or 33/90. Compact replies with 99 or a context score of 90 also fail. / 原回放误收 49/50 的 context 选择，夹具曾用 90。两项评分现仅接受六题正确率向下取整所得的上述整数。双架构首次和恢复启动测试同步修改选择、内层配置和暂存估算，接受 33/50，拒绝 49/50、33/90 及 compact 回执中两项分别伪造为 99 或 90 的情况。

VISION · §1 · contract · Local operator simulation only. Scores and predictions grant no authority. Independent boot, removable profiles, identity, grants, revocation, quotas, retry and recovery remain unchanged. No WP-033 certification or gate advancement. 118 CTS and 10 language evaluations remain `not_run`. / 对照愿景、架构第 1 章及契约，仅限本机操作者模拟。评分和预测不授权。独立启动、可裁剪配置、身份、授权、撤权、配额、重试与恢复语义不变。未获评分认证，不推进门禁，118 项系统验收和 10 项语言评估仍未运行。

Batch 20 pending · Coordinator checkpoint validation, final candidate tests, independent re-review, feature and PR CI, merge and exact main CI confirmation. Local BusyBox unavailable. Physical hardware untested. Defer authenticated registration, billing, external dispatch and durable audit replay. Stop after 20. Batch 21 requires new owner authorization. / 第二十批待协调方校验交接、测试最终候选、独立复审、分支与 PR 检查、合并及主线精确提交复验。本地缺少 BusyBox，实机未测。认证注册、计费、外部派发与持久审计回放另议。第二十批后停止，第二十一批须所有者重新授权。

### Earlier plan and batch 19 archive / 早期计划与第十九批归档

Batch 19 · G3/G6 WP-031/033A/060 · REQ-094–096 · ADR-021/028/029 · `deb85b29` (#176, batch 18 merged) → `f6cf5840`. Optional CPU classification demonstrated locally. Guest comparison resolved for two probes only. / 第十八批已合并。第十九批已演示可选本地 CPU 分类，已补齐两条探针的访客对比证据。

Corrections · Addressed Clippy findings. Replay now rejects successful replies with `elapsed_us >= 2000000` on either boot. The second repair changed replay validation, tests and measurement docs only. / 两次修复依次处理 Clippy 问题和两秒协作期限。两次启动回放均拒绝达到或超过期限的成功回执，第二次仅改回放校验、测试与测量文档。

Run `50452285556` · `context` · 12/12 labels matched. Fit and score times cover two CLI calls or first and resumed boots. Scratch is an admission estimate. RAM use and hardware speed remain unknown. / 标签全部符合预期。拟合与评分耗时依次对应两次命令行调用或首次与恢复启动。暂存估算仅用于准入，未测实际内存或硬件性能。

| Target / 目标 | show memory usage (µs) | 查看任务进度 (µs) | Configured budget / 配置预算 (KiB) | Estimated scratch / 暂存估算 (KiB) |
| --- | --- | --- | ---: | ---: |
| Windows x86_64 CLI | system 545 / 523 | task 468 / 512 | 8192 | 8192 |
| QEMU x86_64 | system 2054 / 2152 | task 367 / 392 | 8192 | 8192 |
| QEMU aarch64 | system 3850 / 3632 | task 705 / 1150 | 8192 | 8192 |

The owner authorized batches 18–20. [Batch 17](https://github.com/JayM0826/PAOS/pull/173) merged at `a03e204`, eight main jobs passed. The [new plan](HANDOVER.md) supersedes the earlier stop at 17. Inspect a guest system, run a trained CPU intent model, then select a rated local configuration for a declared operation. Keep scope local and record failures, model limitations and missing evidence. No changes to 118 system CTS or 10 language evaluations.

所有者批准第十八至二十批。第十七批已合并至 `a03e204`，主线八个作业通过。新计划取代此前止于第十七批的安排。依次实现访客系统查询、CPU 意图模型推理和依声明选择本地智能配置。保留本地边界，记录失败、模型局限和证据缺口。118 项系统验收及 10 项语言评估状态不变。

BatchRelay v0.5 uses dynamic scheduling, shared contracts and bounded recovery. Only trusted local commits may use the compiler cache. Compare batches 15–17 with the same development overlap, full wall time, checks and host load definitions. / BatchRelay v0.5 开启动态调度、共享契约与有界恢复。编译缓存只用于受信本地提交。沿用第十五至十七批的开发重叠、全程耗时、检查及整机负载口径对照。

## Earlier checkpoints / 历史交接

[PR #143](https://github.com/JayM0826/PAOS/pull/143) integrated batches 1–5. [PR #144](https://github.com/JayM0826/PAOS/pull/144) integrated #108 and #122 at `a6952e8`. The prior checkpoint reports 11 passing jobs for that revision only. The partial runner covers parts of 12 definitions. All 118 system CTS and 10 language evaluations remain `not_run`. / 前五批已通过 #143 集成，#144 后续纳入 #108 与 #122。旧记录仅报告该提交的 11 个作业通过。局部检查涉及 12 项定义的部分行为，118 项系统验收和 10 项语言评估仍未运行。

Batch 17 · `relay/batch-17-cbb3f61f96` · `cbb3f61f` → `51351859` · G3/G6 WP-030/060 · REQ-010/014/034/038 · ADR-021/028. Partial Windows host simulation. Step 2 lacked permission. After two cancellations the reboot fixture added the missing grant. Due selection stayed empty, manual resume returned `CONFLICT`, and one confirmed step and one charged call remained. / 第十七批 Windows 主机局部模拟。第二步缺少授权，两次取消后模拟重启并补齐授权。到期选择为空，手动恢复返回冲突，仍只确认一步、扣次一次。

Correction 1 · At `00718b1b`, a hard link to any of `cancel.db`, `cancel.db-wal` or `cancel.db-shm` allowed seven mock CLI calls per resume. The guest now requires each existing file to be regular with one link. All three cases stopped before any CLI call, with no reply and unchanged targets. / 首次修复。原版恢复时数据库、预写日志或共享内存文件任一存在硬链接仍会调用模拟命令七次。现要求已有文件为单链接普通文件。三种情况均在调用前停止，无回复，目标内容未变。

18 focused tests passed including second-charge rejection. Windows skipped one symlink test for lack of privilege. Independent re-review, merge, main CI and x86_64/aarch64 QEMU pending. Hardware untested. Stop after 17 pending new owner authorization. / 专项测试通过 18 项，含拒绝重复扣次。Windows 权限不足跳过一项符号链接测试。独立复审、合并、主线 CI 与双架构虚拟机验证待办。实机未测。第十七批后停止，等待所有者重新授权。

Batch 16 · `relay/batch-16-8ecea0a004` · `8ecea0a0` → `d4d18dc1` · G3/G6 WP-030/060 · REQ-010/014/034/038 · ADR-021/028. Partial Windows host demo. Boot one staged two plans. Boot two dispatched only the overdue plan once, returned an empty retry and denied the future plan with `UNAVAILABLE`. / 第十六批 Windows 主机局部演示。首次启动暂存两个计划，第二次仅派发到期计划一次，重试为空，未来计划仍被拒绝。

Correction 1 · The malformed store fixture exposed stderr at `ec5c4535`. The corrected guest stops on CLI diagnostics or wrong exit without serial diagnostics, reply or later commands. Silent exit 1 still returns the expected future denial JSON. / 首次修复。损坏存储模拟曾泄露标准错误。修复后遇命令诊断或退出码异常即停止，串口无诊断、无回复、不再执行后续命令。正常拒绝仍以退出码 1 返回未来计划的 JSON。

81 offline tests passed, 3 Windows symlink tests skipped. Independent re-review, merge, main CI and x86_64/aarch64 QEMU pending. No physical tests. / 离线通过 81 项，Windows 跳过 3 项符号链接测试。独立复审、合并、主线 CI 和双架构虚拟机验证待办，实机未测。

Batch 15 · `relay/batch-15-7176cdced5` · `7176cdce` → `6c558e8f` · G4/G6 WP-042/060 · REQ-018/034/045 · ADR-021/028. Partial Windows host demo. Resume preserved occupied `complete.sqlite` and stopped before export. / 第十五批 Windows 主机局部演示。恢复时保留已占用的完成快照，导出前停止。

17 offline tests discovered once each, 15 passed. Windows lacked permission for relative and dangling symlinks, so both skipped. Independent review, merge, main CI and x86_64/aarch64 QEMU checks pending. No physical run. / 离线发现 17 项各一次，通过 15 项。Windows 权限不足，跳过相对及悬空符号链接两项。独立评审、合并、主线 CI 和双架构虚拟机验证待办，实机未测。

Owner mandate under [#145](https://github.com/JayM0826/PAOS/issues/145) covers batches 15–17 only. Fresh integration per batch, versioned shared contracts, up to eight simultaneous specialists, independent review, up to two corrections. Check the 180-minute and 18-call budget at intake, midpoint and delivery including main CI. Continuous mode off. Stop after 17. Only the external instruction and approved plan govern execution. / 所有者仅授权第十五至十七批。每批独立集成，共享版本化契约，最多八名专项人员并行，独立评审，最多两轮修复。每批含主线复验限 180 分钟、18 次调用，立项、中途和交付时核对。持续模式关闭，第十七批后停止。以外部指令和核准计划为准。

| Batch / 批次 | Demonstration and rejection / 演示与拒绝条件 |
|---|---|
| 15 · G4/G6 WP-042/060 | On resume preserve an occupied completion snapshot byte-for-byte. Reject before export without a success reply. / 恢复时保留既有完成快照的每个字节，导出前拒绝且不返回成功帧。 |
| 16 · G3/G6 WP-030/060 | On reboot dispatch only the overdue local task once. Retry is empty and a future task stays blocked. / 再次启动后只执行一次已到期的本地任务，重试为空，未到期任务仍受阻。 |
| 17 · G3/G6 WP-030/060 | Keep a partly completed plan canceled across boots. Supplying the missing grant cannot restart it or consume another call. / 跨启动保留部分完成计划的取消状态，补齐授权仍无法重启计划或再次扣次。 |

[Batch 14 / 第十四批 #166](https://github.com/JayM0826/PAOS/pull/166) merged at `40c7af45`. Main passed [six CI jobs](https://github.com/JayM0826/PAOS/actions/runs/50276338350) and [both QEMU targets](https://github.com/JayM0826/PAOS/actions/runs/50276338107). / 第十四批合并后的主线通过六项常规作业与两项虚拟机启动作业。

[CI inputs / 构建输入](../docs/CI-INPUT-CACHE.md) · `19e39bca` · G4/G6 WP-042/060 · REQ-018/034/045 · ADR-021/028. Verify public Cargo archives against the lock before use. Save only from main. Keep two independent builds and boot both target architectures. Compare verified cache hits separately from wall time and whole-host CPU. / 使用前按锁文件校验公开依赖包，仅主线写入缓存。保留独立双构建和双架构启动。分别统计核验命中、交付耗时与整机 CPU。

**Historical / 历史** · Batch 14 · `relay/batch-14-89c5d59c97` · `89c5d59c` → `39f546bf` · G4/G6 WP-042/060 · REQ-018/034/045 · ADR-021/028. Partial Windows host demonstration of snapshot continuity across two console boots. / 第十四批在 Windows 主机模拟跨两次控制台启动的快照连续性，局部完成。

**Historical / 历史** · Batch 13 · `relay/batch-13-fbafff793a` · `fbafff79` → `59badf45` · G3/G6 WP-030/060 · REQ-010/014/034/038 · ADR-021/028. Partial Windows host demo of fixed plan recovery across two console boots on one ext4 disk. / 第十三批在 Windows 主机模拟同一 ext4 磁盘跨两次控制台启动恢复固定计划，局部完成。

Correction 1 · At `98c16e10`, six audit records still allowed grant:second and resume-plan in the guest fixture. Resume now requires one run and five audit records before granting. Extra audits, runs, charges or revocations stop after plan-status and status. / 第一次修复前，模拟访客在六条审计记录下仍补授权并续跑。现补授权前须有一次运行和五条审计记录。审计、运行、扣次或撤权计数异常时仅读取两项状态即停止。

The base allowlist rejected `plan`. Synthetic x86_64 and aarch64 logs now show step 2 stopped with PERMISSION_DENIED. Only grant:second is added on resume. Step 1 replays its receipt and step 2 completes. Confirmed steps go 0→1→2, plan.db calls and completed invocations 1→2, pilot calls stay at 1. / 基线拒绝 plan。双架构模拟日志显示第二步缺授权而停止。恢复时仅补第二步授权，第一步重放原回执，第二步完成。确认步数 0→1→2，独立计划库调用消耗和完成数均为 1→2，原型库消耗保持 1。

**Historical / 历史** · Batch 12 · `relay/batch-12-12b987aa27` · `fe4dd06c` → `c35ca8db` · G3 WP-033B · REQ-097/099/103–105 · ADR-027/029. Partial Windows host demonstration of restricted offline editor patch history. / 第十二批在 Windows 主机局部演示离线编辑器补丁的受限结算历史。

Windows Python 3.11.7 · `python -B -m unittest discover -s tools/placement` passed 30 and `python -B -m unittest discover -s tools/service_directory` passed 64, including 19 new regressions overall. Retry preserved the first record and handle. Reads exposed no receipt and moved no funds. Another client, ledger, invocation, forged handle and changed binding were rejected. Withdrawal preserved review but denied reuse. / 两套测试分别通过 30 和 64 项，共含新增回归 19 项。重试保留首条记录和句柄，读取不显示回执、不改变余额。拒绝其他客户端、账本、调用、伪造句柄及绑定替换。撤回后可复核但不可复用。

**Historical / 历史** · Batch 11 · `relay/batch-11-b5161d0bfc` · `b5161d0b` → `70bee688` · G3 WP-033B · REQ-097/099/102–104 · ADR-027 and ADR-029 §6. Partial Windows host demo of synthetic editor patch consent and budget holds. / 第十一批在 Windows 主机局部演示编辑器补丁的模拟同意与额度预留。

Fresh directory and placement checks rejected the old cloud approval after peer reselection. Fresh approval failed at 8999 and held 9000 at 9000. Expiry and withdrawal left zero held. Invocation stayed denied. Zero sends or real charges. / 重新查询目录与调度后，改选个人域使原云端批准失效。重新批准后额度 8999 不足，9000 可足额预留。到期或撤回均无预留，调用仍被拒，零发送、零实际扣费。

The owner renewed the mandate for batches 12–14 only. Each batch requires its own fresh intake, independent review, exact merge and main CI. Stop after 14. The local plan and owner instruction govern execution. This record grants no rights. / 项目所有者本次仅授权第十二至十四批。每批重新接收任务、独立评审并核验合并结果和主线 CI，第十四批结束后停止。执行依据为本地计划和所有者指令，本文不授予权限。

Batch 11 · [PR #158](https://github.com/JayM0826/PAOS/pull/158) merged after independent AI review. [Main CI](https://github.com/JayM0826/PAOS/actions/runs/50248718860) passed six jobs at `d7889f8`. No new boot or board result. All 118 CTS and 10 language evaluations remain not_run. / 第十一批经独立 AI 评审后合并，主线该提交六项作业通过。未新增启动或实机结论，118 项系统验收与 10 项语言评估仍未运行。

**Historical / 历史** · Batch 10 · `relay/batch-10-fd34c8e84b` · `fd34c8e8` → `ca40486f` · G3/G5 WP-033B/053A · REQ-101–105 · ADR-027/029. Partial Windows host demo of restricted editor patch history. / 第十批在 Windows 主机局部演示编辑器补丁决策历史的受限复核。

Correction 1 after `380c376c` · Separate reads could hide missing or corrupt evidence for an unselected candidate. Capture and replay now validate the planner's single registry read per operation. Sequential changes to local-v1 reject bad capture or yield UNVERIFIABLE on replay. The temporary loader replacement is limited to this synchronous simulation. / 第一次修复前，分次读取可能漏检未选候选的缺失或损坏证据。现记录和复核均校验规划器当次唯一读取的数据。连续变更 local-v1 时，异常数据导致拒绝记录或复核无法验证。临时替换加载函数仅用于同步模拟。

Both clients selected cloud a-v1-fast (ceiling 6000), then personal domain a-v1-high (9000) when cloud egress closed. After withdrawal all four replays returned MATCH. Current lookup stayed denied before and after replay. Cross-client viewing failed. Changed egress or missing fixture returned UNVERIFIABLE. Zero sends. / 两个客户端均先选云端（上限 6000），禁云端外发后改选个人域（9000）。撤回后四次复核均匹配，复核前后当前查询均被拒，跨客户端不可见。外发限制变化或样本缺失均无法验证，零发送。

**Historical / 历史** · Batch 9 · `relay/batch-9-3cddaccebd` · `3cddacce` → `f8585f69` · G3/G5 WP-053A/033B · REQ-009/033/034/101/102 · ADR-027 SD-01/06, ADR-029. Partial Windows host demo of rating expiry and publisher withdrawal. / 第九批在 Windows 主机局部演示评级到期与发布者撤回。

Both clients shared one review. At +59 both paths returned SELECTED. At +60 required selection returned NO_MATCH and optional comparison returned NO_MODEL while the editor remained visible. Withdrawal that same second denied old cursors, both rechecks, description, invocation checks and mapping. Only the reader remained. Zero sends. / 双客户端共用一次评审，第 59 秒两路均选中，第 60 秒必选无匹配、可选无模型，编辑器仍可见。同秒撤回后旧游标、两路复核、详情、调用检查与映射均被拒，仅阅读器可见，零发送。

**Historical / 历史** · Batch 8 candidate from `75d4a43` · G3/G5 WP-053A/033B · REQ-009/033/034/101/102 · ADR-027 SD-01/06 and ADR-029. Partial offline demonstration only. / 第八批候选，仅离线演示部分行为。

Correction to `e6efe17` · The zero-cost standalone suggestion started local. Run `python -B -m tools.service_directory` for the new `synthetic_directory_suggest` comparison. Both clients move from cloud to this device when egress closes and lose access after withdrawal. Patch still goes cloud → personal domain → NO_MATCH at coding floor 100. / 修正原独立建议因零成本直接选本机而缺少重选的问题。运行上述命令，新增的目录建议对比中双方禁外发后均从云端转到本机，撤回后均被拒。补丁编码门槛仍为 100，依次选择云端、个人域、无匹配。

Windows rerun of checks 7–11 · All exited 0. Directory 25, placement 19, app identity 25, synthetic QEMU log tests 34. Linux CI pending. / Windows 复跑第 7 至 11 项均返回 0，目录 25、调度 19、应用身份 25、模拟日志 34 项通过，Linux CI 待验。

Independent review and exact main CI pending. Linux/Rust, QEMU and physical hardware not run here. 118 CTS and 10 evaluations remain not_run. / 独立评审与主线精确版本 CI 待办，未运行 Linux、Rust、模拟器或实机。118 项系统验收与 10 项评估仍未运行。

**Historical / 历史** · **Batch 7 candidate / 第七批候选** · From `b8bafc8`, [account boot](../distribution/README.md) has synthetic coverage only. Independent review, Linux, both QEMU targets and exact main CI remain pending. [Batch 8](HANDOVER.md) proposes offline withdrawal and pre-send checks. / 基于上述版本，分账户启动仅有合成测试，待独立评审、Linux、双架构模拟和主线精确版本 CI。第八批提议离线撤下服务并在发送前复核。

Correction from `9757955` · Connect and EOF share one second. Ordered negative tests verify the exact failure. Windows passed 34 offline tests and eight syntax checks. Six Rust tests and both QEMU boots pending. / 连接与 EOF 共用一秒，负例保持记录顺序并核对具体错误。Windows 通过 34 项离线测试及八项语法检查，六项 Rust 测试与双架构模拟待验。

Batch 6 / 第六批 · Review correction · CR and LF framing are separate. Both denial records reject extra fields. 29 offline tests passed. GitHub QEMU CI awaits review. / 评审修正已分离回车与换行分帧，两次拒绝均禁止额外字段。29 项离线测试通过，双架构模拟 CI 待评审后运行。

| Priority / 优先级 | Next action / 下一步 |
|---|---|
| P0 · G0/G1 | Recheck [independent proposals](INTEGRATION-REVIEW.md) against the latest main. #108 and #122 are integrated. Align WP-002 retries with WP-012 recovery before any external dispatch. / 按最新主线重新核对独立提案，#108 和 #122 已纳入。外部派发前先统一 WP-002 重试规则与 WP-012 恢复语义。 |
| P0 · WP-002/011 | Review [ADR-030](../spec/adr/ADR-030-application-identity.md). Identify trustworthy per-message sender evidence and process lifetime guarantees. The [offline sessions](../tools/app_identity/) show expected rejection behavior. Linux still verifies only the connecting account. / 评审逐消息发送者证据与进程存续保证。离线会话仅演示预期拒绝行为，Linux 仍只核验连接账户。 |
| P1 · WP-012/030/042 | Review prior authorization, route binding, migration with writers stopped and [recovery diagnostics](../docs/WP-042-LOCAL-SNAPSHOT.md). Measure snapshot cost on larger independent histories. Keep [#126](https://github.com/JayM0826/PAOS/pull/126) separate pending decisions on unknown outcomes, quota and retention. / 核对前序授权、入口绑定、停写迁移和恢复诊断，继续测量更大规模多运行快照。结果不明、配额和留存方案决策前单独评审 #126。 |
| P1 · WP-060/062 | Use the [PC review](../hardware/ports/README.md) to collect a real board revision, firmware policy, driver and independent recovery evidence. The worksheet is blocked. Review the ARM64 board separately. [Images](../distribution/README.md) remain QEMU-only. / 补齐真实板卡修订、固件策略、驱动与独立恢复证据。PC 样表仍阻塞，ARM64 板卡另行评审，镜像仅限 QEMU。 |
| P2 · WP-033A/B, WP-053A | Review authenticated evaluators, trusted time, publication withdrawal and a final sender-side authorization check. The [combined exercise](../tools/service_directory/selection.py) uses fictional inputs and cannot dispatch. / 评审评价方认证、可信时钟、发布撤销与发送端最后一次授权核验。联合实验使用虚构输入，不能派发。 |

See the [module map / 模块导航](MODULES.md) and [review procedure / 评审流程](README.md).
