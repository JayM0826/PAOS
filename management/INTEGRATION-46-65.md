# PAOS v0.6 Alpha · Integration plan, batches 46–65 / 第 46–65 批集成计划

[Vision / 愿景](../VISION.md) · [Roadmap / 路线](../ROADMAP.md) · [Delivery rules / 交付规则](BATCHES.md) · [Results / 实测记录](../PROGRESS.md) · [Handover / 交接](HANDOVER.md)

**Implement 51–55, plan 56–65.** [Batch 50](https://github.com/JayM0826/PAOS/issues/236) moved the memory check from a host coordinator into independently booted PAOS guests. Start the inference pilot from the [verified checkpoint](https://github.com/JayM0826/PAOS/commit/62e1d71cf66864672842245b3bc01dd1cd0bc9ea). The tables define acceptance targets. Consult the linked issues for results. Keep G0–G7 and V0–V4 unchanged.

**实施第 51–55 批，第 56–65 批仅规划。** [第 50 批](https://github.com/JayM0826/PAOS/issues/236)已将原由宿主协调的内存检查移入独立启动的 PAOS 来宾。推理试验从已核验的主线 `62e1d71` 出发。下表列出验收目标，实测结论见各批任务。沿用 G0–G7 和 V0–V4。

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

## 56–65 · Planning only / 仅规划

Each stage depends on review of the previous demonstration. Independent components may proceed concurrently within an approved stage. A batch number alone grants no permission to implement, activate devices or publish a release.

各阶段依赖上一阶段的演示复核。获准实施的阶段内，独立组件可并行推进。批次编号不授予实施、实机激活或对外发行权限。

| Batch / 批次 | Deliverable / 成果 | Acceptance target / 验收目标 |
| --- | --- | --- |
| 56 | Personal domain / 个人计算域 | Enroll and remove a device. Keep user identity separate from device keys. / 登记并移除设备，区分用户身份与设备密钥。 |
| 57 | Persistent state / 持久状态 | Recover configuration, grants, task history and receipts after restart. Deny stale grants. / 重启后恢复配置、授权、任务历史及回执，拒绝过期授权。 |
| 58 | Synchronization / 状态同步 | Resolve conflicting updates after a partition. Apply revocations before resuming work. / 网络分区后解决更新冲突，先处理撤权再恢复工作。 |
| 59 | Recovery / 故障恢复 | Reconcile an interrupted operation and reject a former owner's stale lease. / 核对中断操作结果，拒绝原执行者的过期租约。 |
| **60** | **Domain demonstration / 计算域联验** | Repeat one authorized task across disconnection and restart. Verify ownership, preserved results and absence of duplicate effects. / 让同一授权任务经历断网和重启，核对归属、留存结果及无重复副作用。 |
| 61 | Interaction framework / 交互框架 | Replace the UI during a running task and check that pending approvals expire. / 在任务执行中更换界面并验证待审批请求失效。 |
| 62 | System management / 系统管理 | Inspect devices, resources, grants and models under separate permissions. / 按各自权限查看设备、资源、授权与模型。 |
| 63 | Task center / 任务中心 | Trace a natural-language request from proposal through explicit approval to receipt. / 从自然语言请求追踪到候选方案、显式批准和回执。 |
| 64 | Reliability / 可靠性 | Exercise startup, interrupted updates, rollback and load in a disposable environment. Report failure and recovery times. / 在一次性环境演练启动、更新中断、回退及负载，报告故障及恢复耗时。 |
| **65** | **Alpha review / Alpha 评审** | Rebuild the image and rerun the full demonstration. Review compatibility, CTS gaps and unresolved blockers before deciding readiness. / 重建镜像并复跑完整演示，审查兼容性、CTS 缺口和遗留阻塞，再判定是否就绪。 |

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

## 51–55 · Integration and budget / 集成与预算

One lead manages five packages through batch 55, with at most eight concurrent specialists including reviewers. Reassign available specialists to independent work during tests and review. Use one writer per file. Recheck changed dependencies, review at intake, integration and merge, then verify the exact main commit and CI. Retain failed runs, assignment intervals, build and test timings, cache statistics and measured CPU and memory use. Pause dependent merges on regression and fix or revert through review.

主进程直管至第 55 批共五个工作包，含评审在内最多八个子 Agent 并行。测试与审核期间把空闲人员调往独立任务。每个文件只设一名写入人。依赖变化须复验，立项、集成及合并时各复核一次，再核对主线精确提交与 CI。保留失败记录、派工区间、构建与测试耗时、缓存统计和处理器、内存实测。回归失败时暂停依赖合并，审核后修复或回退。

No implicit spending, BatchRelay dispatch, continuous mode, public listener, hardware activation, signing or release. Report unavailable token and cost data as unknown. Stop after the batch 55 handover.

不隐含支出授权，不启用 BatchRelay 派发、持续模式、公开监听、实机激活、签名或发行。无法获取的令牌和费用数据标为未知。第 55 批交接后停止。
