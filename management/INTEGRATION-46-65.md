# PAOS v0.6 Alpha · Integration plan, batches 46–65 / 第 46–65 批集成计划

[Vision / 愿景](../VISION.md) · [Roadmap / 路线](../ROADMAP.md) · [Delivery rules / 交付规则](BATCHES.md) · [Results / 实测记录](../PROGRESS.md) · [Handover / 交接](HANDOVER.md)

**Batches 61–65 focus on a general Core.** Build on [the batch 60 main revision](https://github.com/JayM0826/PAOS/commit/fedb7ed1f95933347eb359dcbd6f67f421a04c60). Keep the existing gates G0–G7 and V0–V4. Earlier sections record the scope of each preceding group.

**第 61–65 批优先建设通用 Core。** 以[第 60 批主线](https://github.com/JayM0826/PAOS/commit/fedb7ed1f95933347eb359dcbd6f67f421a04c60)为起点，沿用 G0–G7 和 V0–V4。前序章节保留各阶段的原始范围。

## 46–50 · One system across four emulated devices / 四台仿真设备协作

| Batch / 批次 | Depends on / 依赖 | Acceptance target / 验收目标 |
| --- | --- | --- |
| [46](https://github.com/JayM0826/PAOS/issues/232) · Runtime / 运行环境 | 45 · G1 · WP-011/013 | Start Desktop, Server and Edge through one unprivileged entry point. Bound the service lifetime and reject unknown roles. / 桌面、服务器和边缘节点共用降权入口，限制服务寿命并拒绝未知角色。 |
| [47](https://github.com/JayM0826/PAOS/issues/233) · Image / 镜像 | 46 · G6 · WP-060/061 | Boot the same read-only x86_64 UEFI USB image three times with different roles. Check the build digest, RAM state and driver prerequisites. Build separate Cortex-M3 firmware. / 同一份只读 x86_64 UEFI 虚拟启动盘按三种角色分别启动，核验构建摘要、内存状态及驱动前提。Cortex-M3 固件独立构建。 |
| [48](https://github.com/JayM0826/PAOS/issues/234) · Discovery / 发现 | 46–47 · G2/G5 · WP-021/053 | Use guest Ethernet and UDP on a private subnet. Recognize advertised services, drop malformed announcements, expire missing peers and rediscover them after reconnect. / 在隔离子网用来宾网卡和 UDP 识别服务声明，丢弃畸形通告，移除超时节点并在重连后重新发现。 |
| [49](https://github.com/JayM0826/PAOS/issues/235) · Trust / 信任 | 47–48 · G2/G4 · WP-021/040 | Require explicit lab enrollment. Mutually authenticate guest endpoints with TLS 1.3. Check permission per action. Reject unpaired, mismatched and revoked peers, including after reconnection. / 实验登记须显式批准。来宾端点以 TLS 1.3 双向认证，逐次核对操作权限。拒绝未配对、身份不符或已撤权的节点，重连也须拒绝。 |
| [50](https://github.com/JayM0826/PAOS/issues/236) · Integration / 联调 | 46–49 · G1/G2/G3/G6 · WP-033B/060 | Run once normally and again with a Server link interruption before dispatch. Replace the panel, compare the task, result and Micro receipt across logs, and reject contradictory evidence. / 分别跑通正常流程和派发前服务器断链恢复流程。替换面板，跨日志核对任务、结果与 Micro 回执，拒绝矛盾证据。 |

**Demonstration.** Boot all nodes in isolated QEMU. Close the first Desktop panel. Edge samples its own memory. Server checks the fixed intent with the PAOS CLI and classifies the sample as `LOW` below 20% available and `NORMAL` otherwise. Edge forwards only the task number and classification over a dedicated UART to Micro. A new panel shows the acknowledged result of task 1. Missing confirmation leaves the outcome uncertain. Never resend an uncertain effect blindly.

**演示。** 各节点在隔离的 QEMU 中启动。首个桌面面板退出后，Edge 采集自身内存。服务器用 PAOS CLI 核验固定意图，按可用比例分级，低于 20% 为 `LOW`，其余为 `NORMAL`。Edge 仅通过专用串口向 Micro 发送任务号和分级。新面板展示任务 1 的已确认结果。缺少确认时结果仍未知，禁止盲目重发。

**Limits.** A trusted operator provisions short-lived identities for this run. Discovery yields candidates only. Micro relies on Edge for the network boundary. No physical pairing, persistent trust, general RPC, model inference or multi-server competition is claimed here. The virtual Ethernet switch carries frames only. PAOS owns the application decisions.

**边界。** 受信操作者为本轮配置短期身份。发现只产生候选。Micro 的网络边界由 Edge 负责。本轮不验收实体配对、跨重启信任、通用远程调用、模型推理或多服务器竞选。虚拟以太网交换机只转发帧，应用决策由 PAOS 负责。

## 51–55 · Inference under explicit policy / 按明确策略调度推理

[ADR-035](../spec/adr/ADR-035-online-inference.md) · G3 · WP-031/033A/033B · REQ-031/094–099/102–105

The trusted host pilot compares two ways to classify the same status query. An explicit `online-first` policy can prefer an eligible service. No endpoint is enabled by default. The previous image remains a separate offline regression. Rollback stops new invocations and retains the ledger for reconciliation.

在可信宿主试验中比较同一状态查询的两种分类路径。显式选择 `online-first` 策略后才优先考虑合格线上服务。默认不启用任何端点。原有镜像保留离线回归。回退时停止新调用并保留账本供对账。

| Batch / 批次 | Deliverable / 成果 | Acceptance target / 验收目标 |
| --- | --- | --- |
| [51](https://github.com/JayM0826/PAOS/issues/239) | Online adapter / 线上接口 | Accept a configured OpenAI-compatible HTTPS endpoint. Check label and usage, reject redirects and malformed responses. / 接入已配置的兼容 OpenAI 的 HTTPS 端点。核对标签和用量，拒绝重定向与畸形回复。 |
| [52](https://github.com/JayM0826/PAOS/issues/240) | Optional local CPU / 可选本机 CPU | Require opt-in and measured CPU and RAM capacity. Recheck before invoking Rust `intent-hex`. Verify denial when capacity falls. / 主动选择后核验处理器与内存实测值。调用 Rust `intent-hex` 前复查，容量不足时拒绝。 |
| [53](https://github.com/JayM0826/PAOS/issues/241) | Ratings / 智能评级 | Recompute English, Chinese and overall accuracy from six public `status-v1` examples. Reject stale, altered or mismatched reports. / 用六个公开样例复算中英文及整体准确率，拒绝过期、被改动或配置不符的报告。 |
| [54](https://github.com/JayM0826/PAOS/issues/242) | Cost ledger / 费用账本 | Reserve the ceiling atomically. Race duplicate attempts, reopen the ledger and verify a single settlement or a retained hold. / 原子预留费用上限。并发提交相同调用，重开账本，核验至多结算一次，结果未知时保留预留额。 |
| [55](https://github.com/JayM0826/PAOS/issues/243) | Integrated dispatch / 调度联验 | Combine 51–54. Dispatch one eligible request. Revoke transfer before dispatch and verify zero sends. Interrupt after start and verify no automatic retry. / 集成 51–54，派发一次合格请求。发送前撤权应为零发送，启动后中断应禁止自动重发。 |

**Evidence.** Separate the deterministic loopback HTTPS test, the measured local CLI run and any authorized external service run. The first exercises protocol handling and the second measures a CPU classifier. A live result requires its own observed response. Keep private provider configuration and credentials outside the repository. Report untested paths explicitly.

**证据。** 固定回复的回环 HTTPS 测试、本机 CLI 实测和获准的外部服务调用分开记录。前两者分别验证协议处理和 CPU 分类器。真实线上结果须有单独观测到的回复。私有服务配置及凭据不得入库。未测路径单独标注。

**CTS preparation.** Ratings relate to CTS-104–107, dispatch and cost to CTS-108–111, and transfer policy to CTS-115/118. Independent evaluation, the full set of model dependency modes, provider reconciliation and personal-domain execution remain open. No formal verdict follows from the pilot.

**CTS 准备。** 评级关联 CTS-104–107，派发与费用关联 CTS-108–111，传输策略关联 CTS-115/118。独立评价、完整的模型依赖模式、服务商对账与个人域内跨机执行仍待完成。试验不产生正式验收结论。

## 56–60 · One confirmed task across two boots / 一次确认，两次启动

[ADR-036](../spec/adr/ADR-036-boot-task.md) · G1/G2/G3/G4/G6 · WP-011/012/021/031/033B/042/060/061

| Batch / 批次 | Deliverable / 成果 | Acceptance target / 验收目标 |
| --- | --- | --- |
| [56](https://github.com/JayM0826/PAOS/issues/245) | Task identity / 任务身份 | Bind a single task to the current enrollment. Accept one of two questions on the emulated USB keyboard. Reject buffered approval. / 单次任务绑定本轮登记。仿真 USB 键盘仅接受两条预设问题，拒绝预先输入的确认。 |
| [57](https://github.com/JayM0826/PAOS/issues/246) | State and grants / 状态与授权 | Persist ownership, task state and a final receipt on a dedicated virtual volume. Reject a foreign owner and refuse to resume a pending operation. / 专用虚拟状态卷保存归属、任务状态与最终回执。拒绝归属不符的读取，不续跑未决操作。 |
| [58](https://github.com/JayM0826/PAOS/issues/247) | Guest inference / 来宾内推理 | Run the batch 55 evaluator, selector and ledger against a loopback HTTPS fixture inside Desktop. Check six ratings samples and one classification. No memory samples go to the classifier. / 在桌面来宾中使用第 55 批评测器、选择器、账本和回环 HTTPS 测试服务。核对六条评级样本和一次分类，不向分类器发送内存读数。 |
| [59](https://github.com/JayM0826/PAOS/issues/248) | Declared operation / 操作声明 | Require approval, a qualified classification and budget. Compare available KiB across three peers. Verify the Edge classification and Micro receipt. Check simulated cost 350 and balance 650 in micro-USD. / 核验批准、分类资格和预算，比较三台设备可用 KiB，核对 Edge 分级与 Micro 回执。模拟费用 350 微美元，余额 650 微美元。 |
| [60](https://github.com/JayM0826/PAOS/issues/249) | Image and recovery / 镜像与恢复 | Boot three roles from one UEFI image. Test normal shutdown and a forced Desktop stop after commit. Cold boot Desktop alone and verify the same result offline, with no second dispatch or restored execution grant. / 三种角色共用 UEFI 镜像。分别验证正常关机和提交后强停桌面。桌面单独冷启离线取回原结果，既不重复派发，也不恢复执行权。 |

**User task.** Enter `compare device memory` or `show memory usage`, press Enter, then press `y` on the confirmation screen. Check the recommendation and recover the recorded result after reboot. Distinguish QEMU key injection from hands-on use.

**用户任务。** 输入 `compare device memory` 或 `show memory usage` 后按回车，在确认画面按 `y`。查看推荐结果并在重启后取回原记录。分别标明 QEMU 注入按键与真人实际操作。

**Image boundary.** Input, consent, the fixed-label test service, selection, comparison and recovery run inside the Linux guests. The host sets up the lab and checks evidence. Micro runs separate firmware. The trusted session covers one device group and one task. Keep the default offline build, the earlier guest experiment and host tests available independently.

**镜像边界。** 输入、确认、固定标签测试服务、选路、比较与恢复在 Linux 来宾内运行。宿主准备环境并检查证据。Micro 单独运行固件。受信会话仅覆盖一个设备组和一项任务。默认离线构建、原有来宾实验和宿主测试均可独立复验。

**Physical evidence.** No approved PC or board is under test. Record `not_run` for physical boot and recovery. Do not infer hardware compatibility from virtual USB, simulated power cuts or the development host.

**实机证据。** 本轮未指定获准实测的电脑或板卡，实体启动与恢复记为 `not_run`。虚拟 U 盘、仿真中止及开发宿主均不能证明硬件兼容性。

**Partial evidence.** Relate consent to CTS-030, receipt recovery to CTS-019/038/049 and operation admission to CTS-111/112/115. Verify authority, interrupted work, real storage failures and provider reconciliation independently before any formal result.

**局部证据。** 确认交互关联 CTS-030，回执恢复关联 CTS-019/038/049，操作准入关联 CTS-111/112/115。正式验收前，须独立核验授权、中断任务、真实存储故障及服务商对账。

## 61–65 · General Core phase one / 通用 Core 第一阶段

[Architecture §22.1](../spec/en/PAOS-Architecture-v0.5-en.md#s22-core-phase-one) · [架构规范第 22.1 节](../spec/zh/PAOS-Architecture-v0.5-zh.md#s22-core-phase-one) · [ADR-037](../spec/adr/ADR-037-general-core.md) · G1 with G2/G3/G6 evidence / G1 及 G2、G3、G6 相关证据

The first ten criteria apply to the local Core. The last two require an actual booted assistant and profile evidence. Preserve the working [batch 60 task](https://github.com/JayM0826/PAOS/issues/249) as the comparison point. The table defines targets. Record actual coverage, missing checks and failed trials in [PROGRESS](../PROGRESS.md).

前十项标准针对本地 Core，后两项还须提供实际启动的助理及分规格证据。保留[第 60 批任务](https://github.com/JayM0826/PAOS/issues/249)作为对照。下表列出目标，实际覆盖、缺口和失败试验记录在[研发进度](../PROGRESS.md)。

| Batch / 批次 | Deliverable / 成果 | §22.1 | Demonstration and refusal / 演示与拒绝路径 |
|---|---|---|---|
| [61](https://github.com/JayM0826/PAOS/issues/251) | General API / 通用接口 | 1, 10 | Create an empty store. Reopen it without demo data. Exercise a deterministic task in a headless build with no network or model. Reject replacement of an existing store. / 创建并重新打开无演示数据的空库。无屏构建在无网络和模型时执行确定性任务。拒绝覆盖已有存储。 |
| [62](https://github.com/JayM0826/PAOS/issues/252) | Registry and grants / 登记与授权 | 2, 5 | Register users, devices, services and capability identifiers. Admit one task, deny a different actor or deployment, then revoke and check the next dispatch. / 登记用户、设备、服务与能力标识。准入一项任务，拒绝错误主体或部署，撤权后检查下次派发。 |
| [63](https://github.com/JayM0826/PAOS/issues/253) | Tasks, scheduling and events / 任务、调度与事件 | 3, 4, 7 | Execute independent tasks concurrently and multiple services in order within a task. Race two workers for a step. Reopen a subscription and recover unacknowledged events. / 在任务间并发，在一个任务内按序调用多个服务。两个执行者竞争同一步骤。重开订阅并取回未确认事件。 |
| [64](https://github.com/JayM0826/PAOS/issues/254) | Lifecycle, budget and recovery / 生命周期、预算与恢复 | 6, 8, 9 | Fail, recover and remove a service without restoring its old grants. Race reservations, reopen a committed receipt and retain an uncertain charge. / 验证服务故障、恢复与卸载，旧授权保持无效。并发预留额度，重启后读取已提交回执，保留未决预留。 |
| [65](https://github.com/JayM0826/PAOS/issues/255) | Boot integration / 启动集成 | 11, 12 | Send the same approved comparison through Core. Verify normal and interrupted boots, replay denial, Full coordination, Edge calls and bounded Micro acknowledgment. / 通过 Core 提交同一获准比较，验证正常与中断启动、重放拒绝、Full 协调、Edge 调用和 Micro 有界回执。 |

### Evidence and gaps / 证据与缺口

Run the [CLI checks](../distribution/corelab/check.py) on a clean store. Run worker and storage tests separately. Combine the [guest recordings](../distribution/assistant/EVIDENCE.md) with [profile checks](../distribution/corelab/profiles.py). Distinguish a service registry transition from supervision of a running process. The guest uses temporary enrollment and loopback HTTPS with simulated costs. Only use a live online destination after approval. Local inference requires opt-in and measured hardware eligibility.

在空库运行[命令行核查](../distribution/corelab/check.py)，另行执行工作线程及存储测试。结合[来宾记录](../distribution/assistant/EVIDENCE.md)与[分规格核查](../distribution/corelab/profiles.py)验收。区分服务注册状态转换与实际进程监管。来宾使用临时登记、回环 HTTPS 和模拟额度。实际线上目的地须先获批准。本机推理须主动选用且硬件实测合格。

Relate the above evidence to CTS-001/009/014/017/019/034/037/038/045/049/051/054/055/111/115 only where the prerequisites, action and observation match. Full authentication, scheduling across partitions, package rollback, physical recovery, provider reconciliation and cross-kernel Micro verification remain separate. Keep the 118 CTS and 10 language evaluations at `not_run`.

仅在前提、动作与观察结果相符时，将上述证据关联 CTS-001/009/014/017/019/034/037/038/045/049/051/054/055/111/115。完整身份认证、跨分区调度、软件包回滚、实物恢复、供应商对账和跨内核 Micro 验证单列。118 项正式 CTS 和 10 项语言评估保持 `not_run`。

### Parallel work and limits / 并行研发与边界

One lead coordinates five linked packages and at most eight simultaneous specialists, including independent reviewers. Reassign idle specialists to unblocked modules and negative tests. Keep one writer per file. Run the optional UEFI build, firmware, keyboard and display checks alongside headless Core, policy, accounting and adapter work. Recheck changed dependencies before integration. Review scope at intake, midway and before merge. Record assignment overlap, time, cache, CPU, memory and unavailable metrics. Verify the exact main commit, CI and handover.

主进程直管五个关联工作包，同时最多八个子 Agent，含独立评审。空闲人员补入无依赖阻塞的模块与负向测试。每个文件仅一名写入者。选配 UEFI 构建、固件、键盘和显示验证与无屏 Core、策略、记账和适配并行。依赖变化后先复验再集成。立项、中期与合并前复核范围，记录派工重叠、耗时、缓存、处理器、内存及不可取得的指标。复验准确的主线提交、CI 与交接。

Keep the default offline image intact. Long-lived enrollment, distributed synchronization, broader natural-language interaction, named PC recovery and the Alpha decision remain on the roadmap. No live provider use, spending, physical activation, signing, release, BatchRelay or continuous mode. Stop after the batch 65 handover.

保留默认离线镜像。长期登记、分布式同步、更广泛的自然语言交互、具名电脑恢复和 Alpha 评审继续列入路线。本轮不调用真实模型服务，不产生实际费用，不启动实机，不签名、不发行，不启用 BatchRelay 或持续模式。第 65 批交接后停止。

## 46–50 · Eight workstreams and reuse / 八条研发线与复用

| Owner / 负责线 | Integration boundary / 集成边界 |
| --- | --- |
| Core / 系统核心 | Keep [the existing core](../crates/paos-core/) and CLI. Bound guest startup, service lifetime and shutdown. / 复用核心与 CLI，约束来宾启动、服务寿命和关机。 |
| Distribution / 系统发行 | Extend [PC Live](../distribution/pc/build.sh) by opt-in. Keep the default offline image and recovery checks. / 按需扩展 PC Live，保留默认断网镜像及恢复检查。 |
| Hardware / 硬件适配 | Verify virtual USB and NIC drivers, UART and the existing [Micro firmware](../distribution/indicator/). Keep [profile builds](../distribution/forge/) as separate checks. / 验证虚拟 USB、网卡驱动、串口及已有 Micro 固件，保留运行规格裁剪的独立检查。 |
| Graphics / 图形交互 | Follow [ADR-032](../spec/adr/ADR-032-ui-independence.md). The removable panel renders read-only state. / 按 ADR-032 设计可替换面板，仅展示状态。 |
| Intelligence / 智能核心 | Retain the [two-server scheduler](../distribution/mesh/schedule.py) regression. Check the single-server guest route independently. / 保留双服务器调度回归，单独核验来宾单服务器路径。 |
| Distributed systems / 分布式系统 | Replace the host relay in the new scenario with guest discovery and connections. Retain [serial fixtures](../distribution/constellation/) for regression. / 新场景改由来宾发现并连接，旧串口实验保留回归。 |
| Security and data / 安全与数据 | Review endpoint identity, permissions and volatile state separately from the [older gateway trust model](../spec/adr/ADR-033-lab-gateways.md). / 将端点身份、授权及易失状态与旧网关信任模型分开审核。 |
| Quality / 测试与质量 | Independently compare observations, failures and artifacts. Reviewers recheck fixes by another author. / 独立比对观测、故障与产物，由其他人员复核修复。 |

## 46–50 · Verification / 验证

Run `python3 -B -m unittest discover -s distribution/fabric -v` from the repository root on Linux. Run [the QEMU scenario](../distribution/fabric/run.py) separately. These checks address parts of the [formal cases](../spec/tests/acceptance.json). Keep [partial evidence](../cts/README.md) separate. All 118 system cases and 10 language evaluations remain `not_run`.

在 Linux 仓库根目录执行上方单元测试命令，另跑 [QEMU 联验](../distribution/fabric/run.py)。按[正式定义](../spec/tests/acceptance.json)逐项核对下表，[局部证据](../cts/README.md)单列。118 项系统用例与 10 项语言评估均保持 `not_run`。

| Case and requirements / 用例与需求 | Runnable check / 可执行检查 | Remaining acceptance work / 正式验收缺口 |
| --- | --- | --- |
| CTS-038 · REQ-038, REQ-039 | [run.py](../distribution/fabric/run.py) · Boot one image in three roles / 同一镜像启动三种角色 | Core health and capability workflow with durable state / 核心健康与能力流程、跨重启持久状态 |
| CTS-009 · REQ-009, REQ-013, REQ-036 | [test_jobs.py](../distribution/fabric/test_jobs.py) · Reject malformed samples before execution / 执行前拒绝畸形样本 | Registered temperature service, version and feature errors with correlation IDs / 注册温度服务、版本及特性错误与关联标识 |
| CTS-114 · REQ-101, REQ-102 | [test_discovery.py](../distribution/fabric/test_discovery.py) and [test_trust.py](../distribution/fabric/test_trust.py) · Filter announcements and deny unpaired peers / 过滤通告并拒绝未配对节点 | Reject legacy listings without declarations and invocation with discovery rights alone / 拒绝缺少声明的旧条目及仅凭发现权发起的调用 |
| CTS-012 · REQ-012, REQ-023, REQ-024 | [test_trust.py](../distribution/fabric/test_trust.py) · Local revocation blocks reconnect / 本轮本地撤权后拒绝重连 | Unreachable authority, stale policy, remote revocation, R3 and expired grants / 权威端失联、旧策略、远端撤权、R3 与过期授权 |
| CTS-024 · REQ-024, REQ-025 | [run.py](../distribution/fabric/run.py) `--disrupt` · Drop and restore one link / 单链路中断恢复 | Two replicas, revocation-first sync and single authority under partition / 双副本、撤权优先同步与分区期间唯一授权方 |
| CTS-041 · REQ-014, REQ-018, REQ-032, REQ-037 | [test_jobs.py](../distribution/fabric/test_jobs.py) · No retry after a wrong UART receipt / 串口回执不符时不重试 | Provider disconnect after send, retained unknown outcome, cancellation and user alert / 发出后外部服务断链、保留结果未知状态、取消与用户告警 |

## 56–60 · Previous integration budget / 上一阶段集成预算

One lead manages five packages through batch 60, with at most eight concurrent specialists including reviewers. Work in parallel on image assembly, emulation, display, keyboard, storage, inference, evidence and architecture. Reassign available specialists to independent work during tests and review. Use one writer per file. Recheck changed dependencies, review at intake, integration and merge, then verify the exact main commit and CI. Retain failed runs, assignment intervals, build and test timings, cache statistics and measured CPU and memory use. Pause dependent merges on regression and fix or revert through review.

主进程直管至第 60 批共五个工作包，含评审在内最多八个子 Agent，并行推进镜像、仿真、显示、键盘、存储、推理、证据与架构。测试与审核期间把空闲人员调往独立任务。每个文件只设一名写入人。依赖变化须复验，立项、集成及合并时各复核一次，再核对主线精确提交与 CI。保留失败记录、派工区间、构建与测试耗时、缓存统计和处理器、内存实测。回归失败时暂停依赖合并，审核后修复或回退。

No external provider, real spending, BatchRelay dispatch, continuous mode, public listener, hardware activation, signing or release. Report unavailable token and cost data as unknown. That authorization ended at the batch 60 handover.

不调用外部服务，不产生实际费用，不启用 BatchRelay 派发、持续模式、公开监听、实机激活、签名或发行。无法获取的令牌和费用数据标为未知。该阶段授权已于第 60 批交接后结束。
