# WP-003 language evaluation preregistration | 语言评估预注册

**Draft for maintainer approval.** B01–B10 all remain `not_run`. This plan concerns bounded module comparisons under REQ-076–078 and identifies evidence relevant to CTS-086–089. The machine-readable task list, candidate sets and statuses remain in the shared catalog. [English architecture §§22, 25, 27, 35](../spec/en/PAOS-Architecture-v0.3-en.md#s35) · [Evaluation catalog](../spec/language-evaluation.json) · [ADR-022](../spec/adr/ADR-022-language-strategy.md)

## Scope and sequence

1. After the WP-001 baseline and the applicable WP-002 contract review, start with B01 and B02 on x86_64 Linux. Freeze the projected fixture and expected results with an independent reviewer. Use the pilot vectors only where they cover the intended behavior.
2. Expand to B03, B04, B06 and B07 when their queue, journal, data and component behaviors can be fixed across candidates. Use fictional fixtures, disposable state and mock effects. Schedule B05 only after the authenticated local IPC foundation has been implemented and reviewed.
3. Use representative ARM64 Essential and Standard boards for applicable runtime tests. For B08, require the same supported physical board and RTOS for both candidates. For B09, use the same transaction flow, input trace, device and render conditions. For B10, use the same model, tools and task inputs, first with fixed replay for deterministic checks. An approved live model run reports network time and cost separately.

| Task | Candidate set | Shared input and evidence to freeze |
| --- | --- | --- |
| B01 | Rust, Go, Python, TypeScript | Allow/deny vectors covering default deny, wrong domain, expiry and replay. Compare decisions and documented state changes. |
| B02 | Rust, Go, Python, TypeScript | State and cancellation traces with allowed and invalid transitions. Compare terminal transitions and error mappings only. Treat terminal run history as fixture-local logical state; freeze journal durability, restart history and commit/recovery evidence in B04. |
| B03 | Rust, Go, TypeScript, Python | Identical request schedule, concurrency and capacity, with a burst and deadlines. Compare queue bounds, backpressure, timeout and completion order where specified. |
| B04 | Rust, Go, Python, TypeScript | Same SQLite version and settings, seeded database, concurrent writers and controlled interruptions at declared transaction points. Compare reopened state and audit outcomes. |
| B05 | Rust, Go, TypeScript | Approved local-only identity and framing contract, fixed peer policy, size limits and reconnect sequence. Compare admission, denials, bounded traffic and recovery results in isolation. |
| B06 | Python, TypeScript, Rust | Shared fictional spreadsheet/CSV, agreed cell types and output format, and expected output from an independent oracle. Record errors and resource use on the same inputs. |
| B07 | Rust, Go | Identical mock dependency graph and fixture-owned state. Compare drain, uninstall, rollback and retained assets after an interrupted operation. |
| B08 | C, Rust when target supported | Same physical board, RTOS, clock and firmware configuration. Compare parser and timer outputs, elapsed time, RAM and image size against common vectors. |
| B09 | TypeScript/WebView, native candidate | Identical transaction and input trace on the same display. Record cold startup, input latency, memory, and the correctness of the completed flow. |
| B10 | Python, TypeScript, Rust | Fixed model snapshot, tool definitions, replay transcript, deterministic tests and task-quality rubric. Record quality, intervention, latency, resource and cost data under matched conditions. |

## Task-specific semantic fixtures to freeze

- **B01:** Freeze the actor, domain, task, run and invocation IDs, grant, audience, capability instance and version, resources, trusted time, idempotency-key scope, and canonical argument digest used by each authorization vector. Define `replay` as a duplicate `capability.invoke`: the same authenticated scope, key and complete binding return the recorded prior state without a second effect, but only after current actor/membership, grant status/scope/audience/expiry, capability instance/version and policy epoch/term are revalidated. If current authorization fails, deny before disclosing the stored receipt; do not create another invocation, repeat an effect, or charge quota. Include sequential vectors that first commit a successful invocation, then revoke or expire its grant (and, separately, advance its policy epoch), and resend the exact same key and binding; each must be denied without returning the old receipt. Also add negative vectors that reuse the key under the same scope while changing task, run/invocation ID, grant, capability instance, version or canonical arguments; none may return the old receipt. REQ-014 explicitly rejects changed arguments under the same key; the exact error and cross-domain key-scope behavior remain governed by the WP-002 contract review. If B01 measures policy code alone, keep persistence, quota and audit in a language-neutral fixture harness and report that boundary. A candidate policy implementation cannot provide its own clock, authority or expected result. Map the replay vectors to REQ-009/014 and CTS-009/012/014; keep any full-system CTS status unchanged.
- **B02:** Keep run state separate from invocation state. Freeze traces for cancellation before dispatch, during execution, and after dispatch when the receipt is lost and the client reconnects. Cancellation is a request, not proof of rollback; an unresolved effect remains `outcome_unknown` until queried or reconciled. Terminal state/history here is logical fixture state only; journal durability, restart history and commit/recovery evidence belong to B04. Map the vectors to architecture §10, REQ-014/016, and CTS-013/041 without treating this language comparison as completion of those system CTS.
- **B07:** Include the CTS-056 case: two domains reference one shared runtime dependency; removing the first deployment preserves the other domain's reference; removing the last mandatory provider is blocked unless a compliant replacement or valid Profile downgrade is selected. A code-free mock can compare planned state transitions, but cannot prove real process draining/termination or filesystem reclamation. Record those as unmeasured until a real isolated process and its artifacts are exercised. Keep CTS-054/056 `not_run` unless their full acceptance conditions are actually met.

## Freeze before execution

For each task/profile, record the eligible candidates and any exclusions, source revision, requirements and interface version, fixture digest, independent oracle and hidden-test digests, toolchain and dependency locks, build mode, and exact build/test/measurement commands. Record the OS or firmware, board revision, clocks, storage, network policy and permitted tools. Use identical predeclared budgets for time, tools, tokens, cost and human intervention within a comparison. Freeze the model snapshot, prompt, harness version/configuration and coding-agent strata. Record the reviewer, planned sample count, randomization seed, caps, and task-specific thresholds before collecting results.

For development-effort comparisons, freeze a behavior-neutral starter workspace and its digest for every candidate: the same language-neutral contract, task context, available fixtures, starter tests, tool permissions and budgets, with only the build scaffolding varying by language. Do not let one candidate inherit a working PAOS implementation while another starts without one. If a task is explicitly a port, preregister that mode and provide equivalent language-neutral source material to every candidate. Give each trial a fresh starter copy and withhold hidden test contents from implementation agents. Runtime measurements use separately versioned, frozen artifacts; rerunning one artifact is not another independent implementation trial.

Run with bounded CPU, memory, time, processes, disk and network. Use isolated writable output and fictional inputs. Keep network access disabled for deterministic and no-effect cases. Keep security-sensitive authorization in the reviewed trusted path. A live model run requires explicit approval of destination, data and cost bounds. Before a task starts, also name the hard-stop conditions for unexpected side effects and environment drift.

Freeze the applicable prototype thresholds from §22, such as Full local dispatch p95 below 50 ms or additional Micro runtime RAM at most 128 KiB excluding the platform network stack. Apply each threshold only to a matching workload and measurement boundary. Use §25 PTB transaction workloads and §27 constrained-job budgets only where applicable. Set any unspecified task/profile ceiling before the run and record its scope. Simulator observations may help develop tests. Target measurements come from physical boards.

## Execute paired trials and retain evidence

- Use each trial block to run every eligible candidate on the same fixture, target and budget. Randomize candidate order within each block, restore fresh candidate starting state, and use independent sessions. Run at least five paired trials per candidate, preferably ten or more. Keep separate blocks for different coding agents and cold versus warm dependency caches.
- Count a development pair only when it contains independent implementation attempts from the preregistered fresh starter for every candidate. Count repeated executions of a frozen build as runtime measurement samples, not as new development trials. Preserve all attempts and repairs within the original budget; do not transfer implementation artifacts between trial workspaces.
- Save the initial attempt before any human intervention. Record every attempt, including tool unavailability, infrastructure failure, refusal, timeout, test failure and repair. Record each intervention and retry against the original budget. Report infrastructure failures separately and explain any missing pairs. Report planned, started and scored denominators for first-pass and final-pass rates. Give paired estimates with sample counts and uncertainty or state the sample limitations.
- Run the independent correctness, negative authorization and recovery checks before comparing performance. Use identical release settings and predeclared load, warm-up and sampling windows for eligible runtime comparisons. Record startup, peak RSS, binary/image and dependency footprint, P50/P95/P99 with latency sample counts, throughput and CPU time. For applicable hardware, document instrument and sampling method, idle power, joules per task, and thermal or background-load conditions. Record model and network wait separately from local execution.
- Keep an immutable record per trial with task/profile, candidate, block and order, versions and digests, command exit statuses, independent test and recovery results, resource metrics, input/output tokens, actual API charges, compile/test cycles, wall time, human repair minutes, reviewer notes and artifact locations. Distinguish `not_run`, unavailable infrastructure, failed test and measured pass. Record inapplicable metrics with a reason.

## Approve the comparison and interpret it

The project owner approves the frozen task/profile manifest and the permitted environment before execution. The reviewer checks functionality, negative authorization, recovery, absence of unapproved effects, open compatibility and target resource limits before comparing maintenance cost, developer effort or user experience. Compare viable candidates within the same module. A proposed baseline change needs an ADR with equivalent compatibility, migration, rollback and review evidence.

CTS-086 calls for the paired trial records and uncertainty. CTS-087 calls for actual target-device distributions and budget results. CTS-088 calls for separate replacement, migration and rollback evidence if a change is proposed. CTS-089 checks synchronization of the roadmap, tests and actual evidence. Retain G0–G7 and V0–V4. Record results only after the corresponding execution and review.

---

# WP-003 语言评估预注册

**待维护者批准的草案。** B01–B10 均为 `not_run`。本方案按 REQ-076–078 设计范围有限的模块对照，并列出与 CTS-086–089 相关的证据。任务、候选项和状态以共享机器目录为准。[英文架构第 22、25、27、35 章](../spec/en/PAOS-Architecture-v0.3-en.md#s35) · [评估目录](../spec/language-evaluation.json) · [ADR-022](../spec/adr/ADR-022-language-strategy.md)

## 范围与顺序

1. 完成 WP-001 基线和适用的 WP-002 契约评审后，从 x86_64 Linux 上的 B01、B02 开始，由独立评审者核定固定样例与预期结果。仅在覆盖预期语义时复用原型向量。
2. 队列、日志、数据与组件行为可在候选项间固定后，再扩展到 B03、B04、B06、B07。使用虚构样例、可丢弃的状态和模拟副作用。B05 需等本地认证 IPC 已实现并通过评审。
3. 适用的运行时测试使用有代表性的 ARM64 Essential 和 Standard 板卡。B08 的候选项必须使用同一受支持的实体板卡和 RTOS。B09 使用相同事务流程、输入轨迹、设备和渲染条件。B10 使用相同模型、工具和任务输入，先对固定轨迹做确定性重放。获准的在线模型测试单独报告网络时间和费用。

| 任务 | 候选项 | 需要固定的共享输入与证据 |
| --- | --- | --- |
| B01 | Rust、Go、Python、TypeScript | 覆盖默认拒绝、错误域、过期与重放的允许/拒绝向量。核对决策和应发生的状态变化。 |
| B02 | Rust、Go、Python、TypeScript | 包含允许转换、非法转换和取消的状态轨迹。仅核对终态转换和错误映射。终态历史只是样例内逻辑状态；journal 持久性、重启历史及提交/恢复证据统一放入 B04。 |
| B03 | Rust、Go、TypeScript、Python | 相同请求时序、并发度和容量，包含突发负载与期限。核对队列上界、背压、超时及已约定的完成顺序。 |
| B04 | Rust、Go、Python、TypeScript | 相同 SQLite 版本及设置、初始库、并发写入，以及声明的事务时点中断。核对重开后的状态与审计结果。 |
| B05 | Rust、Go、TypeScript | 经评审的仅本地身份和分帧契约、固定对端策略、大小限制与重连序列。在隔离环境核对准入、拒绝、流量上界和恢复。 |
| B06 | Python、TypeScript、Rust | 共享虚构电子表格/CSV，约定单元格类型和输出格式，由独立 oracle 产生预期结果。记录同一输入下的错误和资源消耗。 |
| B07 | Rust、Go | 相同模拟依赖图与样例状态。核对排空、卸载、回滚及中断后保留的资产。 |
| B08 | C、Rust（目标支持时） | 相同实体板卡、RTOS、时钟和固件配置。用共享向量核对解析和定时输出，并测量耗时、RAM 和镜像大小。 |
| B09 | TypeScript/WebView、原生候选项 | 同一显示设备上的相同事务及输入轨迹。记录冷启动、输入延迟、内存与完整流程的正确性。 |
| B10 | Python、TypeScript、Rust | 固定模型快照、工具定义、重放记录、确定性测试和任务评分标准。在匹配条件下记录质量、干预、延迟、资源和成本。 |

## 各任务语义样例冻结要求

- **B01：** 冻结每个授权向量中的 actor、domain、task、run/invocation ID、grant、audience、capability instance/version、resource、可信时间、幂等键作用域及规范化参数摘要。将 `replay` 明确定义为重复的 `capability.invoke`：相同认证作用域、密钥及完整绑定只有在重新核验当前 actor/membership、grant 状态/范围/audience/有效期、capability instance/version 和 policy epoch/term 后，才可返回已记录状态，且不得产生第二次效果。若当前授权检查失败，须先拒绝且不得披露旧回执；不得创建新调用、重复效果或扣配额。加入顺序向量：先提交一次成功调用，再撤销或让该 grant 过期（另用一个向量推进 policy epoch），随后使用完全相同的密钥及绑定重放；每种情况都必须拒绝且不返回旧回执。另增加负向向量：在相同作用域复用密钥，分别更改 task、run/invocation ID、grant、capability instance、version 或规范化参数；任何情况都不得返回旧回执。REQ-014 明确要求同一密钥改参时拒绝；具体错误码及跨域密钥作用域行为仍由 WP-002 契约评审决定。如果 B01 只测策略代码，持久化、配额和审计应由语言中立的 fixture harness 提供，并报告这条边界。候选策略实现不得自行提供时钟、权威来源或预期结果。重放向量关联 REQ-009/014 和 CTS-009/012/014；不得因此改变完整系统 CTS 的状态。
- **B02：** 分开记录 run 状态和 invocation 状态。冻结派发前取消、执行中取消、以及已派发但回执丢失后客户端重连的轨迹。取消是请求，不代表回滚成功；效果未明时保持 `outcome_unknown`，直至查询或对账。此处终态及历史仅指样例内逻辑状态；journal 持久性、重启历史和提交/恢复证据归入 B04。将向量关联架构第 10 章、REQ-014/016 和 CTS-013/041；不得把语言对照说成这些系统 CTS 已完成。
- **B07：** 纳入 CTS-056 场景：两个 domain 引用同一共享运行时依赖；移除第一个 deployment 后，另一 domain 的引用仍保留；移除最后一个必需提供者时必须阻止操作，除非已选择合规替代实现或合法 Profile 降级。无代码模拟只能比较计划状态转换，无法证明真实进程排空/终止或文件系统回收；只有实际运行隔离进程并检查其产物后，才能记录这些证据。在完整验收条件满足前，CTS-054/056 保持 `not_run`。

## 执行前冻结

逐项记录任务与规格、符合条件的候选项和排除理由、源码提交、需求及接口版本、样例摘要、独立 oracle 与隐藏测试摘要、工具链及依赖锁、构建模式和准确的构建、测试、测量命令。记录操作系统或固件、板卡版本、时钟、存储、网络策略和允许工具。同一对照采用相同的预定时间、工具、token、成本及人工干预预算。固定模型快照、提示、Harness 版本和设置，以及编码代理分层。采集前记录评审人、计划样本量、随机种子、资源上限和任务阈值。

评估研发投入时，为每个候选项冻结行为中立的起始工作区及其摘要：相同的语言中立契约、任务上下文、可用样例、起始测试、工具权限和预算，只允许语言构建脚手架不同。不得让某个候选项继承已有 PAOS 实现，而其他候选项从空白开始。若任务明确比较移植，应提前登记为移植模式，并向所有候选项提供等价的语言中立参考材料。每个试验都从新副本开始；实现代理不得看到隐藏测试内容。运行时测量使用单独标记版本的冻结产物；重复运行同一产物不算独立实现试验。

限制 CPU、内存、时长、进程数、磁盘与网络。使用隔离的可写输出和虚构输入。确定性测试和无副作用测试关闭网络。安全关键授权由可信路径处理。在线模型试验需明确批准目的地、数据和成本上限。每项试验还需预先声明意外副作用和环境漂移的停止条件。

采用适用的第 22 章原型指标，如 Full 本地能力派发 p95 小于 50 ms，或不含平台网络栈的 Micro 额外运行时 RAM 至多 128 KiB。按匹配的负载和度量边界应用指标。按场景选用第 25 章 PTB 事务及第 27 章受限作业预算。未给定上限的任务和规格在运行前补齐并记录适用范围。模拟器观测可用于完善测试，目标数据来自实体板卡。

## 配对执行和留存证据

- 每个配对组让所有符合条件的候选项在同一样例、目标和预算下运行。组内随机安排候选顺序，从干净的起始状态和独立会话开始。每个候选至少五次配对试验，建议十次或更多。不同编码代理，以及冷、热依赖缓存，分别成组。
- 只有每个候选项都从预注册的新起始副本独立完成一次实现，才计为一组研发配对试验。冻结构建的重复运行只计为运行时测量样本，不计为新的研发试验。保留原预算内的全部尝试和修复；不同试验工作区之间不得转移实现产物。
- 在人工介入前留存首次尝试。记录所有尝试，包括工具不可用、基础设施失败、拒绝、超时、测试失败及修复。干预和重试计入初始预算。单列基础设施失败，说明缺失的配对。对首次和最终通过率记录计划、启动和纳入评分的样本数。报告配对估计、样本量和不确定性，或明确样本限制。
- 先运行独立正确性、负向授权和恢复检查，再比较性能。符合条件的运行时对照使用相同的发布构建、预定负载、预热及取样窗口。记录启动、峰值 RSS、二进制或镜像及依赖体积、P50/P95/P99 和延迟样本量、吞吐及 CPU 时间。适用的硬件测试记录仪器、采样方法、待机功率、单任务焦耳数、温度和后台负载。模型与网络等待单列。
- 每次试验保存可追溯的原始记录，包括任务及规格、候选、配对组和顺序、版本和摘要、命令退出状态、独立测试及恢复结果、资源指标、输入输出 token、实际 API 费用、编译测试轮数、墙钟时间、人工修复分钟、评审意见及产物位置。区分 `not_run`、基础设施不可用、测试失败和有实测的通过。不适用指标注明原因。

## 批准评估与判读结果

运行前由项目所有者批准冻结的任务清单和允许使用的环境。评审先核对功能、负向授权、恢复、无未经授权的副作用、开放兼容性和目标资源限制，再比较维护成本、研发投入或用户体验。比较范围限定在同一模块可行的候选项。变更现有基线需提交 ADR，并提供等效兼容、迁移、回滚与评审证据。

CTS-086 需要配对试验和不确定性记录。CTS-087 需要实体目标的分布和预算实测。提议替换实现时，CTS-088 还需要单独的替换、迁移与回滚证据。CTS-089 核对路线图、测试及实证的一致性。沿用 G0–G7 和 V0–V4，按实际执行与评审记录结果。
