# Batch delivery and sessions / 批次交付与会话管理

## Moving between machines / 跨机器接管

Apply the [takeover procedure](TAKEOVER.md) on a new host, after a move or when local context conflicts with repository records. The coordinator checks a clean checkout, the handover baseline, public main and its latest push CI at the exact revision, open PRs and outstanding work. Track each host's setup and evidence separately. Record missing capabilities, changed dependencies and the independent review. Keep the old coordinator paused before transferring write ownership. No scheduler, credential migration or automatic batch transition.

新机器、迁移环境或上下文冲突时执行[接管流程](TAKEOVER.md)。主进程核对干净的检出、交接基线、公开主线、精确提交最近一次推送 CI、未合并 PR 和待办。各机环境及证据分列，记录能力缺口、依赖变化和独立审核。先确认原协调者已停止写入，再移交写权限。不启动调度器，不迁移凭据，不自动进入下一批。

## Independent verification / 独立验证

Apply the [QA procedure](QA.md) at each candidate. The main coordinator assigns Dot independent review and light tests, Codex Cloud bounded checks and the Linux lab full runtime and endurance tests. Record the exact SHA, required coverage and omissions before merge. No implicit long runs or autonomous merges.

每个候选均执行[研发验证流程](QA.md)。主进程统一派单，Dot 独立审核和轻测，Codex Cloud 执行有界检查，Linux 台架负责完整运行时及长测。合并前记录精确提交、必测范围和缺口，不默认发起长测或自主合并。

The [eight engineering lines](PC-26-30.md) share one coordinator, one agent limit and ordered integration. See [the assignments for 46–65](INTEGRATION-46-65.md). Each line owns a capability and can draw on available specialists. / [八条研发线](PC-26-30.md)共享唯一主协调、同一并发上限和顺序集成。参见[第 46–65 批分工](INTEGRATION-46-65.md)。各线负责一类能力，可按需调配专项人员。

[Engineering memory / 研发记忆](README.md) · [Vision / 愿景](../VISION.md) · [Roadmap / 路线](../ROADMAP.md) · [Task record / 任务记录](TEMPLATE.md)

## From batch 351 · AI responsibilities and autonomy / 第 351 批起的 AI 职责与自主能力

[Architecture §1](../spec/en/PAOS-Architecture-v0.5-en.md#ai-roles) · [架构第 1 章](../spec/zh/PAOS-Architecture-v0.5-zh.md#ai-roles) · [ADR-064](../spec/adr/ADR-064-resident-goals.md)

At intake and every five batches identify which of the six roles changed and which remain untested. Name the delegator and revocation path for the digital representative, the equivalent Core operation for unified interaction, the measured effect and override for resource management, the eligibility and budget decision for intelligence scheduling, each device's authority and recovery for coordination, and an independent caller for shared application intelligence. Record the scope and reason for any omission.

立项及每五批复核时，标明六项角色中哪些有变化、哪些未验。数字代理人列明委托人与撤权方式；统一交互入口列明等价 Core 操作；系统资源管理者记录实测效果与接管方式；智能调度中心记录资格和预算决策；跨设备协调者逐设备记录权限与恢复；第三方公共智能服务提供独立调用方证据。缺项列明范围和原因。

| Cumulative level / 累积等级 | Minimum review evidence / 最低评审证据 |
|---|---|
| A0 | Response without effects / 对话无系统操作 |
| A1 | Intent, proposed action and unsupported request rejection / 意图、拟执行操作与不支持请求的拒绝 |
| A2 | Scoped execution, denial after revocation and durable recovery / 授权执行、撤权拒绝、持久回执恢复 |
| A3 | Derived plan, changed dependency, safe replanning, verified result and no duplicate on resume / 目标推导计划、依赖变化、安全重规划、结果核验、恢复不重复 |
| A4 | Timed observation, measured policy adjustment, user stop and restoration / 定时观测、策略调整实测、用户中止与恢复 |
| A5 | Long-term cross-profile delegation, partition and reconciliation without duplicate effects / 跨规格长期委托、网络分区及恢复核对，无重复效果 |

For each scenario publish the revision, image, profile, entry point, actor, grants, model or deterministic path, operator help, redacted observations, failure cases and first missing proof. An independent reviewer checks the same build against the architecture. Claim only consecutive demonstrated levels on that path. Missing prerequisites leave the level unverified. Record partial higher behaviors separately. Repeat after relevant changes. Keep A0–A5 separate from L0–L5, model ratings, five product metrics, G/V, CTS and release decisions. No score confers authority.

逐场景公布提交、镜像、规格、入口、主体、授权、模型或确定性路径、人工协助、脱敏观测、失败场景和首个证据缺口。独立评审人按架构复核同一构建。只认定同一路径连续验证的等级，缺少前置证据则保持未验证，较高等级的局部行为单列。相关改动后重验。A0–A5 与 L0–L5、模型评级、五项产品指标、G/V、CTS 和版本发布分别裁定。评分不产生授权。

## From batch 291 · What changed for users? / 第 291 批起的用户可见增益

**What can an ordinary user do in PAOS today that they could not do in the previous version?**

**今天的 PAOS，普通用户能够比上一版本多做什么事情？**

At intake name a prior build, a user, a goal and a measurable change. At each five-batch review compare the same operation on the named profile, beginning from normal boot. Report the exact entry point, required help, visible outcome, failures and what remains after restart. For example, compare one task on a special volume with multiple tasks on the same normal desktop. Count completed tasks, volumes, manual interventions and restarts. Keep RAM and durable runs separate. Link a public reproduction and the [actual evidence](../PROGRESS.md).

立项时列出上一版构建、目标用户、具体目的和可衡量的变化。每五批从正常启动开始，在具名规格上对照同一操作。列出实际入口、所需协助、可见结果、失败及重启后保留的内容。例如，对照专用卷上的一次任务与同一正常桌面上的多次任务，统计完成任务数、使用卷数、人工介入和重启次数。内存运行与持久化运行分列。关联公开复验方法及[实测证据](../PROGRESS.md)。

Record infrastructure work without a user demonstration as enabling work. Name the missing integration check and next demonstration. Distinguish an operator-assisted lab result from normal use. An untested gain stays open. Preserve all five measures below, profile-specific maturity levels, architecture review and existing G/V and CTS decisions. Code volume, test counts and batch completion alone do not establish a user benefit or version promotion. See [the first window](PLAN-291-320.md).

缺少用户演示的基础设施改动记为支撑工作，列出缺失的集成验证与下一次演示。操作者辅助的台架结果与正常使用分列。未验证的增益保持待验。保留下方五项指标、分规格成熟度、架构评审及原有 G/V 与 CTS 裁决。不能仅凭代码量、测试数量或批次完成判定用户受益或版本晋级。参见[首个执行阶段](PLAN-291-320.md)。

## From batch 241 · Five product metrics / 第 241 批起的五项产品指标

For each five-batch review, use the same candidate and report each profile separately. Define the operations and scenarios before testing. Link observations, failures and untested cases to the [results](../PROGRESS.md). Count each scoped item once and keep untested items in the denominator. Mark an empty scope as inapplicable with a reason. Keep these measures separate from L0–L5 and formal acceptance.

每五批复核同一候选，按规格分列。测试前列定操作和场景，把观察、失败和未测项关联到[实测记录](../PROGRESS.md)。范围内每项只计一次，未测项保留在分母中。范围为空时注明不适用及原因。五项指标、L0–L5 和正式验收分别报告。

| Metric / 指标 | What to record / 记录口径 |
|---|---|
| System integration / 系统集成度 | Of operations requiring Core, how many used the unified Core? Trace the actual grant, task and receipt. Flag bypasses, substitutes and local checks. / 需经 Core 的操作中有多少实际走统一 Core？追踪授权、任务和回执，标明旁路、替身和本地检查。 |
| User usability / 用户可用性 | List the steps users can complete independently from the product UI and count them against planned steps. Identify any operator or host intervention. / 列出用户从产品界面独立完成的操作及其占计划操作的数量，标明需要管理员或宿主介入的步骤。 |
| Persistence and reliability / 持久可靠性 | Report correct recoveries over planned cases separately for ordinary restarts and abnormal interruptions. Check retained data, revocation and replay. / 正常重启与异常中断分别报告正确恢复数及计划数，核对数据保留、撤权和重放。 |
| Independent reproducibility / 独立复现性 | Count scenarios an independent tester reproduced from public materials over those planned. Identify versions, missing inputs and any private assistance. / 记录独立测试者仅按公开材料复验的场景数与计划数，列明版本、缺失输入及额外私下协助。 |
| Operational independence / 独立运行程度 | For setup, use and recovery, list required host capabilities, who performs each action and what fails without each dependency. / 分准备、使用、恢复列出依赖宿主的能力、每步执行方及移除依赖的影响。 |

See the [241–260 plan](PLAN-241-260.md) for the first application. / 首个应用场景见[第 241–260 批计划](PLAN-241-260.md)。

## From batch 201 · Evidence maturity L0–L5 / 第 201 批起的证据成熟度 L0–L5

Set a target level for each capability and profile at intake. At delivery, report the highest level supported by evidence for that exact scope. Record the next missing check. These labels describe evidence. The original G0–G7 gates, V0–V4 verification stages and canonical CTS decisions remain in force. No level grants authority to run a trial, activate hardware, spend money or release a build.

立项时按能力和运行规格分别设定目标等级。交付时只报该范围内证据支持的最高等级，并写明下一项缺失验证。分级用于描述证据成熟度。原有 G0–G7、V0–V4 与正式 CTS 裁决机制继续有效。任何等级均不授予试验、实机激活、支出或发布权限。

| Level / 等级 | What the evidence establishes / 证据能证明什么 |
|---|---|
| L0 · Architecture design / 架构设计 | Link the design, system boundary, owner, interfaces, failure behavior and acceptance scenario. / 关联设计、系统边界、负责人、接口、失败行为与验收场景。 |
| L1 · Code implementation / 代码实现 | Identify the commit, entry point and code path implementing the design. Mark unexecuted paths. / 指明实现设计的提交、入口与代码路径，标明尚未执行的部分。 |
| L2 · Module tests / 模块测试 | Run reproducible checks of expected behavior and rejection cases. Identify mocks and host dependencies. / 执行可复现的正常与拒绝用例，列明替身和宿主依赖。 |
| L3 · Actual PAOS boot environment / 实际 PAOS 启动环境 | Boot the named PAOS image or firmware and exercise the capability inside it. Link the artifact digest, environment, input and observed result. Label emulation explicitly. / 启动指定 PAOS 镜像或固件，在其中实际使用该能力。关联制品摘要、环境、输入及实测结果，明确标注仿真。 |
| L4 · Independent application, fault and stress tests / 独立应用、异常及压力测试 | Exercise the capability through an independent application. Verify failure and recovery behavior and measure a defined stress workload against stated limits. Record all three results. / 由独立应用调用该能力，验证异常与恢复，并按声明的负载和限值实测压力表现。三项结果逐一记录。 |
| L5 · Formal compatibility acceptance and target hardware verification / 正式兼容性验收和目标硬件验证 | Link the authorized formal compatibility decision and passing results on the named target hardware and firmware revision for the same capability. Both are required. / 同一能力须同时关联获正式授权的兼容性验收结论与具名目标硬件及对应固件版本的通过证据。 |

Use the [QA procedure](QA.md) to check each level. A missing prerequisite limits the reported level. Preserve any later observations separately. Do not average levels or transfer a Full result to Edge or Micro. At the five-batch checkpoint show the count meeting the target over the scoped total for each profile. Explain omissions, failed attempts and unknowns.

按[研发验证流程](QA.md)逐级核实。前置证据缺失时限制可报等级，另存更高阶段已获得的观察结果。不得平均等级，也不得把 Full 结果沿用到 Edge 或 Micro。每五批按规格列出达到目标的数量和范围内总数，解释裁剪、失败与未知项。

## From batch 96 · Integrated delivery / 第 96 批起的集成交付规则

Apply the following five rules to every new capability. [Initial plan / 首轮计划](INTEGRATION-96-100.md).

以下五项适用于后续功能开发，沿用已有架构、评审与验收门槛。

1. **Integrate into the system.** Name the target artifact and owner. Show that a user can reach the service in that build. An isolated experiment must have an integration milestone and a regression or retirement plan.
   **接入系统。** 写明目标制品和负责人，演示用户如何在该构建中使用服务。独立实验须指定集成节点与回归或退出方案。
2. **Check all three profiles.** In each batch record what Full, Edge and Micro actually run, what is deliberately omitted, the interfaces they share and what still lacks evidence. A virtual run cannot qualify physical hardware.
   **三规格同步验收。** 每批分别记录 Full、Edge、Micro 实际运行的能力、主动裁剪、共用接口与证据缺口。仿真不能替代实机认证。
3. **Make compatibility checks executable.** Start with identity, authorization, services, persistence, recovery and communication. Map prerequisites, actions and observable outcomes to the canonical CTS IDs. Publish scoped results, negative cases and missing evidence. Keep the formal verdict separate until the complete case receives independent review and the required decision.
   **推进 CTS 实测。** 优先身份、权限、服务、持久化、恢复及通信。前置条件、步骤与可观察结果须对应规范用例，记录局部证据、反例与缺口。完整用例通过独立评审和规定决策后才能改变正式状态。
4. **Measure actual work.** Record UTC assignment starts, handoffs, waits and reassignment, name the files and reviewer. Calculate time with two or more active assignments, peak and average concurrency from recorded intervals. Separate assignment time from model compute, CI jobs and host CPU. Record memory, build cache hits and attempts, failed tests, rework and the longest CI jobs. Mark missing data unknown and state the denominator and time window.
   **记录实际效能。** 记录 UTC 派工、交接、等待和补派时间、文件及审核人。按已记录区间计算至少两项同时工作的时长、峰值及平均并发。派工时长、模型计算、CI 作业和宿主 CPU 分开统计。报告内存、缓存命中与尝试、失败、返工及最长 CI 作业。缺失值记为未知，说明分母和时间窗口。
5. **Separate live model use.** Offline CI is the default. Each real call needs a named provider, reviewed outbound fields, approval and quota limits. Record only sanitized usage and validated outcomes. Unknown outcomes stay unscored and cannot trigger retries. The product prefers authorized online inference. Local requires adequate hardware and explicit opt-in.
   **隔离真实模型联验。** CI 默认离线。每次真实调用都须明确服务、外发字段、授权和额度。仅记录脱敏用量与核验结果，未知结果不计分、不触发重试。产品常规推理使用获准的线上服务，本地推理须硬件满足并显式选择。

## Resident system delivery from batch 86 / 第 86 批起的常驻系统交付原则

Apply these four rules alongside the existing CTS and review gates. The [first five-batch plan](INTEGRATION-86-90.md) records the target and scope. / 以下四条原则与已有 CTS 和审核要求同时执行。[首轮五批计划](INTEGRATION-86-90.md)记录目标与边界。

1. **Identify the actual deliverable.** Name the image or firmware, boot role and invocation path. A stand-alone experiment needs an integration owner, target batch and a test that will demonstrate it there.
   **明确产物归属。** 每项功能写明进入哪个系统镜像或固件、由哪个角色启动、如何调用。独立实验须注明集成人、目标批次和接入后的验证方法。
2. **Share system authority.** Reuse existing identity, task, permission and service interfaces. Document any temporary divergence, migration and retirement criteria. Avoid parallel sources of authority.
   **统一系统能力。** 优先复用已有代码，统一身份、任务、权限和服务接口。临时分支须记录差异、迁移方式与淘汰条件，避免多套授权依据。
3. **Show a user-visible change every batch.** Give the action, observable outcome and failure behavior. Record implementation, integration in the named artifact and test results separately, with links to evidence.
   **每批都能演示。** 写明用户操作、可观察变化和失败表现。分别记录已实现、已接入目标产物、已通过测试三种状态及对应证据。
4. **Accept the whole system every five batches.** Exercise the same candidate set across profiles from boot through real interaction, interruption, recovery and shutdown. Rerun historical regressions. Mark missing targets, partial evidence and untested hardware explicitly.
   **每五批开展整机联验。** 用同组候选产物贯通各规格的启动、实际交互、中断、恢复与关机，复跑历史回归。明确标记缺失目标、局部证据及未测实机。

## Three session roles / 三层会话分工

| Role / 层级 | Responsibility and handoff / 职责与交接 |
|---|---|
| 1 · Project management / 长期管理 | Set direction, sequence milestones, allocate budgets and resolve architecture trade-offs. Keep durable decisions in the roadmap, issues and ADRs. A management chat may be replaced from these sources. / 确定方向、里程碑顺序、预算与架构取舍。将长期决策写入路线、任务和 ADR，管理会话可据此重建。 |
| 2 · Batch integration / 批次集成 | Use a fresh session for each batch, with one integrator and one tracking issue. Own the demonstration, task allocation, reviews, tests, merge and main verification. Only the integrator edits shared checkpoints. / 每批新开独立会话，指定一名集成人和一份跟踪任务。负责演示、分工、审核、测试、合并及主线复验。共享交接记录只由集成人更新。 |
| 3 · Specialist work / 专项执行 | Give each contributor a bounded task, file ownership, interfaces, non-goals, tests and a stop condition. Return a concise result with changed paths, evidence and risks. Use another reviewer for consequential changes. / 每个子任务明确范围、文件归属、接口、非目标、验证和停止条件。只交回改动路径、证据及风险摘要。重要变更安排其他评审人复核。 |

Use the fewest agents that can work independently. Keep all simultaneous subagents, including reviewers and nested work, within the smaller of the approved limit and eight. Assign disjoint writes or sequence overlapping work. Do not duplicate the integrator or use parallel chats to exceed the limit. Continuous mode stays off.

按可独立并行的任务数量安排子 Agent。将审核与嵌套任务计入总并发，取批准上限与八者中的较小值。写入范围分离，重叠工作串行。禁止多会话重复集成或绕过并发上限。默认关闭持续模式。

## Four delivery principles from batch 46 / 第 46 批起执行的四条交付原则

1. **Name the integration path.** Each feature issue names the owning core service, optional component, image or firmware, its interface, target and acceptance test. For an experiment, specify how to integrate or retire it. Keep the gap visible until the target runs it.

   **明确系统集成路径。** 每个功能任务写明归属的核心服务、可选组件、镜像或固件，以及接口、目标环境和验收测试。实验须说明如何接入或退出。目标环境实际运行前，保留集成缺口。
2. **Review existing implementations first.** Inventory reusable code, competing paths and temporary fixtures. Document the choice, migration and rollback. Keep old behavior under regression tests until the replacement meets its acceptance criteria.

   **优先复用和整合历史代码。** 先盘点可复用代码、重复路径和临时实现，记录取舍、迁移与回退方案。替代方案通过验收前，持续回归原有行为。
3. **Deliver a runnable result every five batches.** Link the exact build, artifact digest, automated demonstration, reproduction steps, observed and expected results, performance and known failures. Supply an image or firmware for boot work. Label missing evidence as partial or blocked.

   **每五批交付可运行成果。** 关联构建版本、产物摘要、自动演示、复现步骤、预期与实测结果、性能和已知故障。启动工作须附镜像或固件。缺少证据时标明部分完成或阻塞。
4. **Make system acceptance executable.** Map the change to [requirements and CTS cases](../spec/tests/acceptance.json). Record which prerequisites, actions and expected outcomes a test exercises, plus uncovered conditions. Use [partial reports](../cts/README.md) until the complete case runs on the required target and receives independent review. Only a separately authorized acceptance decision can change formal status.

   **推进系统级 CTS 可执行验收。** 变更关联[需求与 CTS 用例](../spec/tests/acceptance.json)，列明测试覆盖的前提、操作、预期结果和缺口。在规定目标上执行完整用例并经独立复核前，采用[局部证据报告](../cts/README.md)。正式状态变更须另行授权验收。

At each checkpoint report implemented and integrated outcomes against the scoped targets, CTS verdicts against the catalog, and physical passes against named devices. Show counts and denominators. Record test scope, defects found and retested, elapsed build time, cache hits and attempts, and concurrent assignments. Report unavailable measurements as unknown.

每个检查点以约定目标为分母分别报告实现数和集成数，以验收目录和指定设备清单为基准分别报告 CTS 结论和实机通过数。列出分子和分母，记录测试覆盖范围、缺陷及复验、构建耗时、缓存命中与请求次数和并行派工情况。无测量数据时标为未知。

## 1. Product milestone / 产品里程碑

At intake, describe one change a user can observe. Record the starting behavior, target device or emulator, shortest demonstration, expected result, negative case, linked Gate, WP and requirements, and explicit exclusions. A prerequisite needs a named dependency it unblocks and a way to verify that dependency. Keep unrelated improvements in separate issues.

立项时确定一项用户可观察的变化。记录当前行为、目标设备或仿真器、最短演示、预期结果、反例、对应 Gate、WP 和需求，以及明确排除的范围。基础工作需说明解除哪项依赖以及如何验证。无关改进另立任务。

At delivery, compare before and after using the same scenario. Record **demonstrated**, **partial** or **blocked** with a tested commit and evidence. Distinguish host, offline, emulator and physical results. Preserve G0–G7, V0–V4 and the canonical CTS statuses. A passing pipeline alone cannot advance a product gate.

交付时用同一场景对比前后，标明**已演示、部分完成或阻塞**，附受测提交及证据。区分宿主、离线、仿真和实机结果。保留 G0–G7、V0–V4 与正式 CTS 状态，流水线通过不能单独推动产品阶段升级。

### Three delivery questions from batch 56 / 第 56 批起的三个交付问题

Answer each question in the batch issue and summarize at the five-batch checkpoint. Link the tested revision and evidence. If a batch only prepares a dependency, name the remaining step instead of claiming a new user capability.

每批在跟踪任务中逐项回答，每五批汇总一次，附受测提交与证据。若本批只完成前置依赖，写明还缺哪一步，保留用户能力的验收缺口。

| Question / 问题 | Evidence to record / 必记证据 |
| --- | --- |
| What can the user do now that they could not do before? / 用户现在能完成哪件过去做不到的事？ | Compare the same task before and after, including one denial or failure. Distinguish automated input from a person operating a device. / 对同一任务做前后对比，含一次拒绝或故障，区分自动输入与真人操作。 |
| What now runs inside the unified boot image? / 哪些功能已在统一启动镜像内运行？ | Name the build, role, executable path and observed result. Identify host setup, external services, simulated providers and separate firmware. / 写明构建、角色、执行路径和实测结果，列出宿主准备、外部服务、模拟提供方和独立固件。 |
| What passed on which physical devices? / 哪些具名实机通过了哪些验证？ | Identify the approved hardware model, revision, firmware, tests and recovery result without personal identifiers. If none ran, record `not_run` and why. Report emulator results separately. / 记录获准设备型号、硬件修订版、固件、测试和恢复结果，排除个人标识。未做实测时写明 `not_run` 和原因，仿真结果单列。 |

## 2. Batch budget / 研发批次预算

Set a measurable scope and resource limit before assigning work. Record the maximum parallel agents, work packages, investigation attempts or elapsed time, review checkpoints and any authorized cost ceiling. Reserve time for independent review, corrections and main CI. Record actual counts or elapsed time. Mark unavailable token and cost data unknown.

分工前给出可核对的范围与资源上限，记录并发、工作包、排查轮数或时间、检查点和已授权费用上限。为独立审核、修复及主线 CI 留出资源。记录实际数量或耗时，无法取得的额度与费用标为未知。

Check the budget at intake, midway and before merge. If a limit is reached, stop adding scope and record the evidence. Reallocate within authorization or split off a follow-up. Keep safety and regression checks intact. Hold an unsafe change and finish other independent work. A larger budget is never implicit.

立项、中途与合并前各核对一次预算。触顶时冻结新增范围，记录证据，在授权内调整资源或拆出后续任务。保留安全与回归检查。风险未消除的变更暂缓合并，继续其他独立工作。不得默认扩大预算。

## 3. Architecture review / 架构一致性审核

From batch 201, assign an independent architecture reviewer who did not design or implement the change. Include the reviewer in the existing agent and time budgets. Record the architecture decision separately from code review, test results and the coordinator’s merge decision. Follow the [independent review procedure](QA.md) at intake and before merge.

第 201 批起，由未参与该变更设计或实现的人员独立开展架构评审。评审计入既有并发与时间预算。架构结论与代码审核、测试结果、主协调者的合并决定分别记录。立项和合并前均执行[独立评审流程](QA.md)。

Before implementation and again on the final diff, compare with the [vision](../VISION.md), architecture §1, contracts and relevant ADRs. Review these questions for each affected component.

实施前及最终差异评审时，对照[愿景](../VISION.md)、架构第 1 章、契约与相关 ADR，逐项核对受影响组件。

- Can PAOS build, boot and manage the target independently? Keep development hosts, simulators and production requirements distinct. / PAOS 能否独立构建、启动并管理目标设备？区分研发宿主、模拟器与产品要求。
- Which behavior belongs in the common core, a removable module or a hardware profile? Check shared protocol semantics and compatibility. / 行为应归入统一核心、可移除模块还是硬件配置？核对共享协议语义与兼容性。
- Who authenticates the caller, can revoke access and controls data? Check quotas, retry, recovery, migration and rollback. Keep AI selection separate from authority to act. / 谁认证调用者、撤销授权并控制数据？检查配额、重试、恢复、迁移和回退。AI 选择不能授予执行权限。

Record the reviewer role, evidence and result per affected boundary in the PR. Explain inapplicable checks. Block unresolved conflicts and record alternatives and migration in an ADR. Follow the [merge procedure](README.md) including the actual main checks.

在 PR 按受影响的边界记录评审角色、证据和结论。不适用项说明原因。冲突未解决时阻止合并，通过 ADR 记录备选方案及迁移。遵循[合并流程](README.md)，包括真实主线复验。

## 4. Automatic handover brief / 自动交接摘要

The integrator updates [CURRENT](CURRENT.md), [HANDOVER](HANDOVER.md) and [PROGRESS](../PROGRESS.md) together. Commit implementation and other guides first. Use that commit as the baseline. Only these three records may differ from it at the next start. Keep the recorded branch as historical context. Save final merge and CI results on the PR and issue to avoid a self-referential commit.

集成人统一更新上述三份记录。先提交实现和其他指南，取该提交作为交接基线。下次启动时相对基线只允许这三份记录有差异。记录的分支是历史信息。真实合并提交和 CI 结果写回 PR 与任务，避免提交引用自身。

Keep one `## Next batch / 下一批` section in HANDOVER. Follow its nine labeled lines exactly. The two limits are positive integers. Each text value uses English, ` / ` and Chinese on one line, at most 480 characters in total. Include a concrete blocker or explicitly state none. Redact credentials, private paths and personal data before committing. The generator copies only selected fields. Review the text for accuracy, translation and disclosure.

HANDOVER 只保留一个下一批章节，照用九行字段名。批次与并发填正整数。每项文字在同一行先写英文，以 ` / ` 分隔后写中文，合计不超过 480 字符。明确阻塞事项，无则注明。提交前移除凭据、私有路径与个人数据。生成器只提取指定字段，内容真实性、双语一致性及脱敏仍需复核。

```sh
python -B tools/verify_handover.py
python -B tools/batch_brief.py
python -B tools/batch_brief.py --json --check-main
```

CI prints an offline preview on each push and PR. For a new batch add `--batch N` with the requested number. The live check requires a clean local main matching the remote main, a reachable baseline and a matching committed brief. On failure preserve work, reconcile Git and regenerate. A shallow CI preview cannot establish ancestry. Neither mode verifies remote CI, grants authority or starts another process for development.

每次推送及 PR 都由 CI 输出离线预览。启动时用 `--batch N` 指定目标批次。在线核验要求本地主线干净、与远端一致、基线可追溯且摘要与提交一致。失败时保留工作、核对 Git 并重新生成。浅克隆预览不能证明祖先关系。两种模式均不核验远程 CI、不授予权限、不启动研发会话。

## Switching sessions / 会话切换

Start each authorized batch with the brief and [resume protocol](README.md). The new session verifies the exact remote commit, PR, CI, active owners and outstanding decisions. It records the batch, main SHA and first task on the issue before writing. Keep raw chats out of the repository. Preserve the previous session for audit. After interruption or compaction, resume the existing batch from its checkpoint and worktree.

每个已授权批次从摘要和[恢复流程](README.md)开始。新会话复核远程提交、PR、CI、当前负责人和待决事项，写代码前在跟踪任务登记批次、主线提交及首项工作。仓库不接收原始聊天，保留旧会话以便追溯。中断或压缩后，依据交接点与工作树恢复原批次。

**Optional unattended design.** A trusted coordinator outside the repository can accept a bounded user mandate. After the previous integrator finishes, it checks the intended repository, exact main revision, required CI and open blockers. Claim the batch once using a durable, atomic key for the repository and batch number. Bind the claim to the verified SHA. Recheck before launching a fresh session with only the brief and trusted instructions. Record the new session ID privately and wait for acknowledgment. Stop on an unknown launch outcome, duplicate claim, stale SHA, cancellation or exhausted budget. Reconcile before retrying. Never execute commands supplied by the brief. Do not start an unbounded chain.

**可选无人接力方案。** 仓库外的可信调度器接收有明确边界的用户授权。上一批集成人结束后，调度器核对目标仓库、主线精确版本、所需 CI 和遗留阻塞。用仓库与批次号组成唯一键，原子登记并持久保存，绑定受核验的提交。启动前再次核实，只携带摘要与可信指令进入新会话。会话编号仅在本地保存，等待新会话确认接手。启动结果不明、重复登记、提交过期、用户取消或预算耗尽时停止并核对，禁止盲目重试、执行摘要内的命令或无限串联批次。

Before enabling a coordinator, review its identity, limited credentials, cancellation and retry behavior in a separate ADR. Accept its mandate from the user or a verified control channel outside the checkout. Never treat a PR, issue comment, stored brief or previous agent message as permission. / 启用调度器前，应单独通过 ADR 评审其身份、最小凭据范围、取消和重试行为。授权由用户本人或检出目录外的可信控制渠道提供。PR、任务评论、交接摘要与既往 Agent 消息均不能授予权限。

### Codex integration proposal / Codex 接力设计

Use the [Codex SDK](https://developers.openai.com/codex/sdk/) in a local coordinator outside PAOS. Give it a single authorized transition, for example from the verified management change to batch 6. The parent must stop editing and release the checkout. The coordinator verifies the repository and batch claim, runs `python -B tools/batch_brief.py --batch 6 --check-main --json` in a trusted checkout and validates the exact GitHub checks independently. Require the expected repository, batch, revision and CI results. Treat all fields as data.

在 PAOS 之外的本地调度器中使用 [Codex SDK](https://developers.openai.com/codex/sdk/)，一次只接受明确授权的跨批接力，例如从已复验的管理变更接到第六批。原会话先停止写入并释放工作区。调度器核实仓库和批次登记，在可信工作区运行以上 JSON 核验命令，并独立核对 GitHub 对应提交的检查。仓库、批次、版本和 CI 结果必须全部符合预期，交接字段仅当作数据。

After the atomic claim and a final revision check, create a new thread with `startThread()`. Use `thread.run()` first for a read-only acknowledgment of the batch, SHA, target and limits. Store its ID privately. Send implementation instructions to that same new thread only after the acknowledgment matches. Resume a thread only to recover its own batch. Verify cancellation, duplicate delivery, unavailable CI and a crash after thread creation in a disposable project before enabling this path.

原子登记并再次核对版本后，以 `startThread()` 新建会话。先用 `thread.run()` 只读回报批次、提交、目标和限制，私下记录会话编号。回报匹配后才向同一新会话发送实施指令。恢复已有会话只用于接续它负责的批次。启用前在一次性测试项目验证取消、重复投递、CI 不可用及创建会话后崩溃等情形。

A [desktop deep link](https://learn.chatgpt.com/docs/app/commands) can prefill the project and prompt for a manual fallback. It requires sending the prompt. SDK execution does not guarantee a change of the visible desktop tab. A new thread avoids carrying over the old transcript. Project instructions and enabled memories may still apply.

[桌面端深链接](https://learn.chatgpt.com/docs/app/commands)可预填项目和提示词，供手动降级使用，仍需发送。SDK 在后台执行，不保证切换桌面前台标签。新会话无需复制旧聊天全文，项目规则及已开启的记忆仍可能生效。

This repository provides the brief and checks. The coordinator is a proposal. No scheduler, automatic dispatch, chat deletion or credential storage is installed. / 仓库提供摘要与检查工具。调度器仍为提案，本次不安装定时器、启用自动派发、删除聊天或保存凭据。

[Continuing workstreams and handoff / 长期研发线与交接](WORKSTREAMS.md)
