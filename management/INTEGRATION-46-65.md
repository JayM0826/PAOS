# PAOS v0.6 Alpha · Integration plan, batches 46–65 / 第 46–65 批集成计划

[Vision / 愿景](../VISION.md) · [Roadmap / 路线](../ROADMAP.md) · [Delivery rules / 交付规则](BATCHES.md) · [Results / 实测记录](../PROGRESS.md) · [Handover / 交接](HANDOVER.md)

**Implement 46–50 only.** Start from [batch 45](https://github.com/JayM0826/PAOS/issues/226) at [e1d5f55](https://github.com/JayM0826/PAOS/commit/e1d5f55c2697d85548ac7c69f45e0895e60e8d90). Move the memory check from a host coordinator into independently booted PAOS guests. The tables define acceptance targets. Consult the linked issues for results. Batches 51–65 require a new mandate. Keep G0–G7 and V0–V4 unchanged.

**仅实施第 46–50 批。** 从[第 45 批](https://github.com/JayM0826/PAOS/issues/226)主线 `e1d5f55` 出发，将由宿主协调的内存检查移入独立启动的 PAOS 来宾。下表列出验收目标，实测结论见各批任务。第 51–65 批须另获授权。沿用 G0–G7 和 V0–V4。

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

## 51–65 · Planning only / 仅规划

Each stage depends on review of the previous demonstration. Independent components may proceed concurrently within an approved stage. A batch number alone grants no permission to implement, activate devices or publish a release.

各阶段依赖上一阶段的演示复核。获准实施的阶段内，独立组件可并行推进。批次编号不授予实施、实机激活或对外发行权限。

| Batch / 批次 | Deliverable / 成果 | Acceptance target / 验收目标 |
| --- | --- | --- |
| 51 | AI runtime / AI 运行时 | Replace the inference backend without changing the caller. Contain a backend crash. / 调用方不变即可更换推理后端，隔离后端崩溃。 |
| 52 | Local models / 本地模型 | Load a reviewed model, run offline inference, unload and verify resource release. / 加载经审核模型，离线推理，卸载后核查资源释放。 |
| 53 | Ratings / 智能评级 | Recompute dimension scores from measured trials. Reject stale or incompatible evidence. / 按实测复算各维评分，拒绝失效或不兼容证据。 |
| 54 | Budgets / 资源预算 | Measure CPU and memory use. Reject reservations over quota and reconcile usage. / 实测处理器与内存用量，拒绝超额预留并核对用量。 |
| **55** | **AI dispatch / 智能调度** | Route a real task by declared requirements, scores and budget. Revoke transfer permission and verify no data leaves. / 按需求声明、评分和预算派发真实推理任务，撤销传输权限后验证数据未外发。 |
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

## Eight workstreams and reuse / 八条研发线与复用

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

## Verification and budget / 验证与预算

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

One lead manages five packages through batch 50, with at most eight concurrent specialists including reviewers. Reassign available specialists to independent work during tests and review. Use one writer per file. Recheck changed dependencies, review at intake, integration and merge, then verify the exact main commit and CI. Retain failed runs, assignment intervals, build and test timings, cache statistics and measured CPU and memory use. Pause dependent merges on regression and fix or revert through review.

主进程直管至第 50 批共五个工作包，含评审在内最多八个子 Agent 并行。测试与审核期间把空闲人员调往独立任务。每个文件只设一名写入人。依赖变化须复验，立项、集成及合并时各复核一次，再核对主线精确提交与 CI。保留失败记录、派工区间、构建与测试耗时、缓存统计和处理器、内存实测。回归失败时暂停依赖合并，审核后修复或回退。

No additional spending, BatchRelay dispatch, continuous mode, public service, hardware activation, signing or release. Report unavailable token and cost data as unknown. Stop after the batch 50 handover.

不增加支出，不启用 BatchRelay 派发、持续模式、公开服务、实机激活、签名或发行。无法获取的令牌和费用数据标为未知。第 50 批交接后停止。
