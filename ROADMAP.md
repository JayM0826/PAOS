# PAOS engineering roadmap

## Product gates / 产品里程碑

| Stage / 阶段 | Proposed batches / 规划批次 | Exit evidence / 晋级证据 |
|---|---|---|
| [v0.7 Beta](management/PLAN-151-170.md) | 151–170 | Save, reboot and analyze in Full without host file processing / Full 内保存、重启、分析，无宿主文件处理 |
| [v0.8 Alpha](management/PLAN-171-200.md) | 171–200 | Validate restricted guest forwarding, a scoped model task and a built-in app process / 验证来宾受限转发、限定范围的模型任务与内置应用独立进程 |
| [Core · Packages / 外部包](management/PLAN-201-250.md) | 201–210 | Exercise the shared Core grant and receipt path from Linux using pinned declarations / 在 Linux 上用固定摘要清单验证统一 Core 授权及回执 |
| Core · Guest runtime / 来宾运行时 | 211–220 | Run two examples in Full, verify bounded IPC, cleanup, denial and endurance evidence / 在 Full 运行双样例，核验有界 IPC、清理、拒绝与长测证据 |
| [Core · Recovery journal / 恢复日志](management/PLAN-221-240.md) | 221–230 | Inject faults into a two-slot journal and verify five categories in one generation / 双槽日志注入故障，同代校验五类状态 |
| Core · Recovery in Full / Full 恢复 | 231–240 | Prevent replay, cut power in QEMU on either side of revocation publication and verify both restarts / 防止重放，在撤权发布前后分别强断 QEMU 并复验两次重启 |
| [Full · Meter](management/PLAN-241-260.md) | 241–245 | Use F9 to install, grant, run via Core and revoke. Reboot, verify denial and remove. / F9 安装、授权、经 Core 运行并撤权，重启验证拒绝后移除 |
| [Full · Shared volume / 共享卷](management/PLAN-246-250.md) | 246–250 | Recover an interrupted F8 edit with the F9 grant intact. Verify file retention after removal. / F8 编辑中断后恢复文件及 F9 授权，核验移除应用后文件仍保留 |
| [Document approval / 文档授权](management/PLAN-251-260.md) | 251–255 | Bind a single classification to one public sample and a token limit. Test denials offline. / 将一次分类限定于公开样本与令牌上限，离线验证拒绝路径 |
| [Full · Document task / 文档任务](management/PLAN-251-260.md) | 256–260 | With an operator between boots, classify the request, read available memory via Core and recover the result. Separate online evidence from offline reproduction. / 启动间由操作员协助分类，经 Core 读取可用内存并恢复结果。线上证据与离线复现分列 |
| [Full · Resident service / 常驻服务](management/PLAN-261-270.md) | 261–265 | Keep classification in a guest worker and test denials, TLS and recovery. / 来宾常驻线程发起分类，验证拒绝、TLS 和恢复路径 |
| [Full · One session / 同次启动](management/PLAN-261-270.md) | 266–270 | Classify and execute in one boot. Restart without forwarders and verify the saved reading. / 同次启动内完成分类与执行，关闭转发后重启核验读数 |
| [Full · Classifier process / 分类进程](management/PLAN-271-280.md) | 271–275 | Bind a local memory action to a limited phrase, supervise the classifier and check credential expiry and failures. / 用限定短语绑定本地内存操作，监管分类进程并验证凭据过期与故障。 |
| [Full · Asynchronous desktop / 异步桌面](management/PLAN-271-280.md) | 276–280 | Leave and reopen the task while pending. Inspect the classification, confirm the local action and check recovery without replay. / 等待时离开并重开任务，查看分类、确认本地操作并验证恢复时拒绝重放。 |
| [Full · Service identity / 服务身份](management/PLAN-281-290.md) | 281–285 | Separate desktop and classifier identities, bind credential release to the service process and keep simple counts local. / 分离桌面与分类器身份，凭据供应绑定服务进程，简单计数留在本地。 |
| [Full · Desktop events / 桌面事件](management/PLAN-281-290.md) | 286–290 | Deliver a classification notice without polling. Require confirmation and verify recovery without replay. / 无需手动刷新即可接收分类通知，确认后才执行，恢复时拒绝重放。 |
| [v0.8 Beta · Home](management/PLAN-291-320.md) | 291–320 | Open Full normally. Keep documents, Meter and multiple tasks on one optional volume. Inspect history after restart and run a new task. / 正常启动 Full，在同一可选数据卷上保留文档、Meter 和多个任务。重启后回看历史并执行新任务。 |
| [v0.8 Beta · Delegation / 委托](management/PLAN-321-380.md) | 321–330 | Run two scoped reads offline through a resident Core. Verify receipts and revocation after restart. / 经常驻 Core 离线执行两种受限读取，重启核对回执与撤权。 |
| [v0.8 Beta review / 复核](management/PLAN-331-340.md) | 331–340 | Migrate Home safely. Verify authenticated local clients, concurrent tasks and service recovery. / 安全迁移 Home，验证本地客户端认证、并发任务与服务恢复。 |
| External development / 开放开发 | 341–350 | Package outside the checkout and run two independent applications under isolation. / 仓库外打包，隔离运行两个独立应用。 |
| [Resident goals / 常驻目标执行](management/PLAN-351-400.md) | 351–360 | Preview a plan offline, run only its authorized steps in Full and recover without replay. / 离线预览计划，在 Full 逐步核权执行，恢复时避免重放。 |
| [Resource discovery and boot / 资源发现与启动](management/PLAN-361-450.md) | 361–370 | Inspect a selected file under a revocable grant, recover the receipt, reproduce from outside the repository and boot each profile separately. / 可撤权地检查选定文件，恢复回执，仓外复现，三规格独立启动。 |
| [Model and tools / 模型与工具](management/PLAN-371-380.md) | 371–380 | Review a model proposal, authorize one live resource operation and verify A2 through revocation and recovery. Deny process, network and device actions. / 审核模型建议，授权一次实时资源操作，通过撤权与恢复联验 A2。拒绝进程、网络与设备操作。 |
| [Replanning and SDK / 重规划与 SDK](management/PLAN-381-390.md) | 381–390 | Check A3 on a changed document across restart. Verify independent SDK use and package upgrade separately. / 文档变化后跨重启核验 A3，另验独立 SDK 和应用包升级。 |
| [Memory and events / 记忆与事件](management/PLAN-391-400.md) | 391–400 | Remember one document rule, trigger a bounded step and review a changed dependency. Check cross-device recovery separately. / 记住一条文档规则，触发受限步骤，复核依赖变化。另验跨设备恢复。 |
| [Observation / 观测](management/PLAN-401-410.md) | 401–410 | Bounded watches and stop recovery / 有界观测和中止恢复 |
| [Full developer preview / 开发者预览](management/PLAN-411-420.md) | 411–420 | Run two third-party applications, revoke and recover in one VM / 在同一虚拟机运行两个外部应用，验证撤权和恢复 |
| Distributed operation / 分布式运行 | 421–450 | Test A5 across hardware profiles, partitions and repeated failures. / 跨硬件规格验证 A5，覆盖网络分区及反复故障。 |
| v1.0 | Open / 待定 | Require formal CTS verdicts, target hardware qualification, security review, long-run evidence and a declared support lifecycle. / 要求正式 CTS 裁决、目标硬件验证、安全评审、长期运行证据及明确的支持周期。 |

## [361–450 · One resource from discovery to receipt / 从发现资源到核验回执](management/PLAN-361-450.md)

The 361–370 baseline lets a Full operator discover a version, issue a limited grant and verify the receipt after restart. Keep PC emulation and independent Edge and Micro boot evidence separate from AI ratings.

第 361–370 批基线允许 Full 操作员发现版本、限权授权并在重启后核验回执。PC 仿真和 Edge、Micro 独立启动证据与 AI 评级分列。

### [371–380 · Review a proposed tool / 审核拟用工具](management/PLAN-371-380.md)

Given a question about a document, can the operator review a suggested operation, check the target and grant exactly that access? Compare the operator-assisted online trial with isolated reproduction under the [A0–A5 rules](management/BATCHES.md). Apply [ADR-066](spec/adr/ADR-066-plan-review.md).

用户提出关于文档的问题后，操作员能否审核建议操作、核对目标并只授权该项访问？依照 [A0–A5 规则](management/BATCHES.md)分别评估操作员协助的线上试验与隔离复现，遵循 [ADR-066](spec/adr/ADR-066-plan-review.md)。

### [381–390 · Recover after a dependency changes / 依赖变化后的恢复](management/PLAN-381-390.md)

Which completed steps can Full keep after a document changes? Apply [ADR-067](spec/adr/ADR-067-goal-replanning.md) to preserve the goal-wide memory sample, repeat inspection under fresh authority and verify protection after restart. Record operator decisions. Limit new system queries to read-only counts.

文档变化后，Full 可以保留哪些已完成步骤？按 [ADR-067](spec/adr/ADR-067-goal-replanning.md) 保留目标级内存采样，重新授权检查，重启后验证保护效果。记录操作员决策。新增系统查询仅限只读计数。

### [391–400 · Remember a preference across boots / 跨重启保留偏好](management/PLAN-391-400.md)

Can Full remember how to respond to a document edit without retaining permission to act on the next boot? Under [ADR-068](spec/adr/ADR-068-event-memory.md), test preview, a single authorized observation, pause, deletion and review after a second edit. Keep model provenance and cross-device reconnection evidence separate. Stop at 400. Batches 401–450 remain proposals.

Full 能否记住文档修改时的处理偏好，又避免将自动执行许可带入下次启动？依据 [ADR-068](spec/adr/ADR-068-event-memory.md)，验证预览、一次授权观测、暂停、删除及再次修改后的复核。模型来源与跨设备重连分别取证。止于 400，401–450 仍为规划。

## [351–400 · AI roles and authorized work / AI 角色与授权执行](management/PLAN-351-400.md)

The previous window covered 351–360. A Full operator names a goal and a document. The resident service derives the required steps and requests each operation through Core under the selected agent's grants. Compare the result and recovery with manually submitted tasks at 350. Use the [A0–A5 criteria](management/BATCHES.md) for each demonstrated ability. Keep independent hardware and model trials separate.

上一阶段范围为 351–360。Full 操作员指定目标和文档，常驻服务推导所需步骤，按指定智能体的授权逐步经 Core 请求执行。与第 350 批手动逐项提交比较结果与恢复情况。逐项应用 [A0–A5 标准](management/BATCHES.md)，独立硬件和模型试验分列。

## [341–350 · Independent packages / 独立应用包](management/PLAN-341-350.md)

The [SDK](sdk/apps/README.md) targets a small offline ABI. Two independent programs share one Full image and use different Core grants. [ADR-063](spec/adr/ADR-063-app-sdk.md) limits inputs, execution and upgrades. General runtimes, publisher trust and cross-device distribution remain open.

[SDK](sdk/apps/README.md) 面向离线小型应用。两个独立程序共用 Full 镜像，分别通过 Core 授权。[ADR-063](spec/adr/ADR-063-app-sdk.md) 限定输入、执行和升级范围。通用运行时、发布者认证及跨设备分发仍待推进。

## [331–340 · Persistent local delegation / 持久本地委托](management/PLAN-331-340.md)

In Full, verify a read-only import, bounded grants across two boots, worker identity and competing requests. [ADR-062](spec/adr/ADR-062-local-domain.md) separates the active file projection from the historical archive. Keep the preview label until independent application identities, full Home continuity and broader hardware recovery are demonstrated.

Full 验证只读导入、两次启动之间的有限授权、工作进程身份和并发请求。可操作的文件与历史归档分开。独立应用身份、完整 Home 状态连续性和更广泛硬件恢复仍待实证，维持开发预览。

## [321–330 · Delegated tasks / 委托任务](management/PLAN-321-380.md)

Start with a trusted local serial console in Full. Use an independent volume to select a file version, grant a single inspection or memory reading, run it once and recover the receipt. A second unused approval can be revoked. The optional task panel shares this state and leaves Home intact. The [six AI-native principles](management/PLAN-321-380.md) guide future public interfaces, durable and cross-device delegation. SDK portability and Edge/Micro resource checks have separate evidence.

先在 Full 可信本机串口上使用独立卷，选择文件版本，单次授权文件检查或内存指标读取，执行后恢复回执。另一份未用授权可撤销。可选任务面板共享状态，保留 Home。后续开放接口、长期与跨设备委托遵循[六项 AI 原生原则](management/PLAN-321-380.md)。SDK 可移植性及 Edge、Micro 资源检查分别取证。

## [291–320 · Home](management/PLAN-291-320.md)

**What can an ordinary user do in PAOS today that they could not do in the previous version?** The [290 experiment](distribution/unified/EVENT-290.md) demonstrated a single classified task in a special configuration. The Home target is a normal Full desktop where a user can save files, explicitly schedule more than one task and inspect results after restarting with the same data volume. Check RAM-only use separately. Keep online transport opt-in and attribute each result to its tested path.

**今天的 PAOS，普通用户能够比上一版本多做什么事情？** [第 290 批实验](distribution/unified/EVENT-290.md)在专用配置下演示了单次分类任务。Home 的目标是让用户在正常启动的 Full 桌面上保存文件、显式安排多个任务，使用同一数据卷重启后查看结果。纯内存体验另测。线上传输仍需显式选择，分别注明每项结果的实际验证路径。

These are evidence targets. A batch number cannot promote a version or set a release date. Work beyond 330 remains proposed. A passing Full emulator run cannot establish real-device support or LAN interoperability.

以上为验证目标，批次编号不决定版本晋级或发布日期。第 330 批以后的工作仅作规划。Full 仿真通过不能证明实机支持或真实局域网互操作。

## [201–250 · PAOS Core](management/PLAN-201-250.md)

Start with one observable task. A trusted Linux operator installs a reviewed external declaration for available or total memory, checks the selected value and removes the package. Repeat inside an offline Full USB guest. Test a mismatched digest and worker failure. The fixed interpreter accepts data only. Process and resource limits do not establish a sandbox for arbitrary third-party executables.

先验收一个可观察任务。可信 Linux 操作员安装经审查的外部声明式包，读取可用内存或总内存，核对所选数值后移除包。再在离线 Full USB 来宾内复验，并测试摘要不匹配和进程故障。固定解释进程只接收数据。进程与资源限制不能证明任意第三方可执行文件已获沙箱隔离。

[Batches 221–240](management/PLAN-221-240.md) target a dedicated 1 MiB synthetic disk. Recover identity, application, permission, task and result, and files together. Verify the old or new generation after each cut and test completion on a separate disk. Whole-system and physical power-loss recovery remain open. Continue existing offline intelligence and distributed regressions. Defer new request policies and cross-device protocols for later planning. The [241–260 plan](management/PLAN-241-260.md) starts with one optional Full QEMU app. Batches 251–260 extend that journal to an optional document task on a fresh volume. [Batches 261–270](management/PLAN-261-270.md) move classification into the running guest while retaining a restricted transport relay. [Batches 271–280](management/PLAN-271-280.md) move inference into a supervised child process. [Batches 281–290](management/PLAN-281-290.md) separate service identity and add desktop notifications. [Batches 291–320](management/PLAN-291-320.md) target repeated use on the normal desktop. Track [five product metrics](management/BATCHES.md) at each checkpoint.

[第 221–240 批](management/PLAN-221-240.md)针对独立 1 MiB 合成盘，联合恢复身份、应用、权限、任务及结果、文件五类状态。逐次强断后验明旧代或新代，另盘验证任务完成。整机及实机断电恢复仍待验证。智能与分布式继续既有离线回归，新增请求策略与跨设备协议后移，待另行规划。[第 241–260 批计划](management/PLAN-241-260.md)从 Full QEMU 显式启用的单个应用开始，第 251–260 批在新卷上扩展共享日志，按需启用文档任务。[第 261–270 批](management/PLAN-261-270.md)将分类请求移入运行中的来宾，保留受限网络转发。[第 271–280 批](management/PLAN-271-280.md)将推理请求移入受监管的子进程。[第 281–290 批](management/PLAN-281-290.md)分离服务身份并增加桌面通知。[第 291–320 批](management/PLAN-291-320.md)聚焦正常桌面的重复使用。每个检查点跟踪[五项产品指标](management/BATCHES.md)。

The [eight-line plan](management/PLAN-201-250.md) retains five-batch system checks and specifies a demonstration every ten batches. Carry hardware and UI checks throughout. Report CLI, serial, graphical and physical evidence separately for Full, Edge and Micro. Use [L0–L5](management/BATCHES.md) and [independent architecture review](management/QA.md) alongside the original gates. Usable desktop, supported reference hardware and isolation remain open product goals for v0.8 Beta and v0.9. Batch numbers alone cannot establish release readiness.

[八线计划](management/PLAN-201-250.md)保留每五批整机检查，每十批设置一项可复现的演示。硬件与界面验证贯穿各阶段，按 Full、Edge、Micro 分列命令行、串口、图形及实机证据。在原有门槛下使用 [L0–L5](management/BATCHES.md) 和[独立架构评审](management/QA.md)。可用桌面、参考硬件支持和应用隔离仍是 v0.8 Beta 与 v0.9 的待验产品目标，不能仅按批次号判定可发布。

## v0.8 Alpha · [Virtual validation / 虚拟验收](distribution/unified/ALPHA.md)

One live guest request passed. [Results](PROGRESS.md) / 一次来宾真实请求通过。[实测](PROGRESS.md)

The [QEMU trial](distribution/standalone/alpha_vm.py) uses restricted transparent TCP forwarding and a separate control channel. The guest has no default gateway or general Internet access. Verify the fixed storage query with a [TLS test double](distribution/standalone/alpha_fixture.py). Record any separately approved live guest call independently from the [earlier host result](distribution/inference/TUNNEL_TRIAL.md).

[QEMU 联验](distribution/standalone/alpha_vm.py)使用受限透明 TCP 转发和单独的控制通道。来宾没有默认网关，仍不支持通用联网。先用 [TLS 测试替身](distribution/standalone/alpha_fixture.py)验证固定存储查询。若另获授权进行来宾真实调用，证据须与[此前的宿主结果](distribution/inference/TUNNEL_TRIAL.md)分开记录。

Separately verify that the [built-in statistics process](distribution/unified/app_process.py) can fail without changing a saved document. Later ranges are estimates. Third-party app isolation, independent installation, general storage and physical recovery still need evidence.

另行验证[内置统计进程](distribution/unified/app_process.py)失败时已保存的文档保持不变。后续区间为估计，第三方应用隔离、独立安装、通用存储及实机救援仍须验证。

## v0.7 Alpha · [141–150 · Standalone virtual storage / 独立虚拟存储](management/PLAN-141-150.md)

Verify a read-only boot image and separate document disk, test scoped apps and keep uncertain provider outcomes blocked. Physical installation, recovery and general guest files remain open.

验证只读启动镜像与独立文档盘，测试受限应用，阻止重放未决推理。实机安装、恢复与来宾通用文件系统仍待建设。

## v0.7 Alpha · [131–140 · Documents and built-in apps / 文档与内置应用](distribution/unified/EXPERIENCE.md)

[#335](https://github.com/JayM0826/PAOS/issues/335) covers the enrolled Full workspace. Save a document with F8 and F6, disable and restore access through F9, then verify its contents after restart. Check that session removal keeps user data. Review the [USB candidate file](distribution/unified/USB_CANDIDATE.md) separately. A USB-only virtual boot without a state controller opens the RAM dashboard with F1 workspace access.

在已登记的 Full 工作区按 F8 打开文档，用 F6 保存，经 F9 停用并恢复访问，再核对重启后的正文。验证会话内移除应用后仍保留用户数据。单独核对 [USB 候选镜像文件](distribution/unified/USB_CANDIDATE.md)。仅从虚拟 U 盘启动且无状态卷控制器时，系统显示独立的内存仪表盘，按 F1 可进入易失工作区。

Keep the optional [host report CLI](distribution/inference/REPORT_SERVICE.md) and [offline cooperation demo](distribution/unified/ADVICE.md) separate from guest acceptance. Preview only a normalized memory flag and check simulated advice, independent approval and revocation. Real transfers, billing and hardware operation remain outside this scope.

可选的[宿主机报告命令行工具](distribution/inference/REPORT_SERVICE.md)和[离线协作演示](distribution/unified/ADVICE.md)与来宾验收分开记录。预览仅使用归一化的内存标志，核对模拟建议、独立批准和撤销。本轮不含真实外发、计费和硬件操作。

## v0.7 Alpha · [121–130 · Persistent notes and pair renewal / 便签保存与配对续期](distribution/unified/PERSISTENCE.md)

[#324](https://github.com/JayM0826/PAOS/issues/324) adds explicit saves to Full and an offline renewal path for disposable Full and Edge volumes. Check saved text after reboot, retained data on write failure, refusal to launch during incomplete replacement and fresh peer authentication. Keep automated virtual runs separate from physical evidence and longer trials.

第 121–130 批为 Full 增加主动保存，并为可丢弃的 Full 与 Edge 实验卷提供离线续期流程。复验重启后的便签、写入失败后的数据保留、替换未完成时的启动阻断和对端重新认证。自动仿真、实机证据与长测分别记录。

The optional [host trial](distribution/inference/TRIAL_SERVICE.md) previews one fixed public request offline. The guest stays offline.

可选的[宿主机试用入口](distribution/inference/TRIAL_SERVICE.md)可离线预览一次固定公开请求。来宾保持离线。

## v0.7 Alpha · [111–120 · Interactive desktop / 交互桌面](distribution/unified/INTERACTIVE.md)

**Virtual lab.** Boot the unified Full guest in QEMU, edit a RAM note, inspect saved memory trends and device observations, browse recent reports, then return to the same cursor. Check that app input cannot approve a task and that browsing leaves the task count unchanged. After closing Home, recheck the authorized comparison with Edge and Micro. Record automated input and human use separately.

**仿真台架** · 在 QEMU 启动统一系统的 Full 来宾，编辑内存便签，查看已存内存趋势和设备观测，翻阅近期报告，再回到原光标位置。验证应用按键无法批准任务、浏览期间任务数不变。关闭主页后，复验涉及 Edge 与 Micro 的已授权比较流程。自动输入与人工操作分别记录。

[Milestones / 里程碑](management/ROAD-111-150.md) · [Workstreams / 研发分工](management/WORKSTREAMS.md) · [Evidence / 验证记录](PROGRESS.md)

## v0.7 Alpha · [101–110 · Continuity and recovery / 连续运行与恢复](management/INTEGRATION-101-110.md)

Browse saved comparisons locally, diagnose interrupted boots, reauthenticate Edge and rebind Micro without repeating uncertain actions. Compare independent cold-start and real-duration trials against one build. The eight-hour test requires a sufficient certificate window. Credential rotation, automatic repair, longer trials and physical activation remain separate work.

在本机翻阅已保存的报告、诊断启动中断、让 Edge 重新认证、让 Micro 重新握手，禁止重复执行结果未明的动作。使用同一组制品比对独立的冷启动和真实时长试验。八小时试验须有充足的证书有效期，凭据轮换、自动修复、更长试验及实机激活单独推进。

## v0.7 Alpha · [96–100 · Unified operation / 统一系统与持久运行](management/INTEGRATION-96-100.md)

Bring desktop, persistent Core and device coordination into one build. Use the same candidate across RAM fallback, persistent reports, revocation, reconnect, 20 cold restarts and eight hours of real elapsed operation. Review credential renewal, recovery after interrupted writes and physical bench evidence before extending the trial.

将桌面、持久核心和跨设备协作纳入同一构建。用同组制品验证内存启动、报告保留、撤权、重连、20 次冷重启与 8 小时连续运行。扩大试验前复核凭据续期、中断恢复及实机台架证据。

## v0.6 Alpha · [91–95 · Independent boot and persistent identities / 独立启动与持久身份](management/INTEGRATION-91-95.md)

Separate local boot from paired recovery and development model evaluation. Verify each boundary before combining them. Keep physical activation, power failure and credential provisioning as separate acceptance steps.

分别验证本机启动、双端持久恢复和开发机模型联验，再评估合入同一系统。实机激活、真实掉电和设备凭据配置分别验收。

## v0.6 Alpha · [86–90 · A resident three-profile prototype / 常驻三规格原型](management/INTEGRATION-86-90.md)

Move from a single approved operation to a reusable session. Boot a shared system image, retain identities and receipts, reconnect a trusted peer and restart the assistant and display independently. [Joint acceptance](distribution/resident/RUN.md) includes real elapsed time, ten cold restarts and explicit denial. [ADR-042](spec/adr/ADR-042-resident.md) separates PC-class role tests from board support.

从一次授权操作推进到可重复使用的系统会话。统一镜像启动，保留身份与回执，重连可信对端，分别重启助理和显示进程。联验要求真实运行时长、十次冷重启与明确拒绝。PC 级来宾的角色验证与板级适配分别记录。

## v0.6 Alpha · [81–85 · Board candidates and authenticated reads / 硬件候选与认证读取](management/INTEGRATION-81-85.md)

Keep three milestones distinct. Prepare [per-board boot candidates](hardware/bench/README.md), persist separate lab credentials and [authenticate a sensor read](distribution/link/README.md) across two guest kernels. Track physical boot, hardware custody and authenticated Micro transport separately. [ADR-041](spec/adr/ADR-041-link.md).

本轮分别验收板级启动候选、可重开的设备凭据及双来宾内核间的认证读取。实体启动、硬件密钥托管与 Micro 链路认证单独跟踪。

## v0.6 Alpha · [76–80 · Hardware and recovery / 硬件适配与恢复](management/INTEGRATION-76-80.md)

Prove a new board port with its own boot evidence. Prove a recovery rule with an interruption at the relevant state transition. [ADR-040](spec/adr/ADR-040-autonomy.md) defines the scope for one signed delegation. Physical activation, production credentials and independent rollback protection remain open.

每个板级目标单独记录启动证据。每条恢复规则在对应状态转换处注入中断。[ADR-040](spec/adr/ADR-040-autonomy.md) 定义单项签名委托范围。实机激活、生产凭证与独立防回退机制待验证。

## v0.6 Alpha · [71–75 · Full, Edge, Micro / 三规格并进](management/INTEGRATION-71-75.md)

Build independent targets from shared sources and prove that Edge can complete a bounded delegation while Full is off. Keep the same Micro command handler across Cortex-M3, FreeRTOS and Zephyr. Require separate evidence for serial simulation, authenticated connectivity, durable recovery and physical boards. [Design](spec/adr/ADR-039-triad.md) · [Run](distribution/triad/RUN.md).

从共享源码构建独立目标，验证 Full 关机时 Edge 能完成限定委托。Cortex-M3、FreeRTOS 与 Zephyr 复用同一 Micro 指令处理程序。串口仿真、认证联网、持久恢复和实物板卡分别取证。[设计](spec/adr/ADR-039-triad.md) · [复验](distribution/triad/RUN.md)。

## v0.6 Alpha · [Batches 66–70](management/INTEGRATION-66-70.md)

**Keep receipts usable when permission to execute has ended.** Extend the [general Core checks](spec/en/PAOS-Architecture-v0.5-en.md#s22-continuity) under G1. [ADR-038](spec/adr/ADR-038-continuity.md) defines the private test boundary. Record the Linux and QEMU results separately in [PROGRESS](PROGRESS.md).

| Batches | Demonstration target |
|---|---|
| 66–67 | Bind distinct lab user and device certificates. Grant a task and verify that credential changes invalidate the old authority. |
| 68 | Run a median calculation in a constrained child process. Reject a result after revocation. |
| 69 | Explicitly upgrade a stopped v1 store. Inspect a cold snapshot in a separate v2 archive that cannot dispatch work. |
| 70 | Retain unsettled charges on interruption. Reboot the assistant offline, check the original trust anchor and show a committed comparison without a new call. |

Personal pairing, arbitrary third-party code, writable disaster recovery and physical hardware acceptance remain open. The default Live image stays offline.

## v0.6 Alpha · [Batches 46–65](management/INTEGRATION-46-65.md)

**Batches 61–65** prioritize the first phase of the general Core. Keep the [batch 60 comparison](https://github.com/JayM0826/PAOS/issues/249) as a user-visible regression test. Move service authority, execution records and model accounting into Core. The default PC image stays offline.

[The twelve acceptance criteria](spec/en/PAOS-Architecture-v0.5-en.md#s22-core-phase-one) · [Core decision](spec/adr/ADR-037-general-core.md) · [Boot task](spec/adr/ADR-036-boot-task.md) · [Inference decision](spec/adr/ADR-035-online-inference.md) · [Delivery rules](management/BATCHES.md) · [Acceptance records](PROGRESS.md)

| Batches | Deliverable | Demonstration target |
| --- | --- | --- |
| 46–50 | Unified runtime, image and private network | Boot Desktop, Server and Edge in QEMU. Verify guest identities, recover from a link interruption and display a Micro receipt. |
| 51–55 | Inference and resource management | Connect an OpenAI-compatible HTTPS adapter, gate the local Rust classifier, measure bilingual accuracy, reserve cost and dispatch. Report isolated HTTPS, local CPU and live provider evidence separately. |
| 56–60 | One task in the booted system | Type and confirm a supported question. Compare three live readings. Check the Micro acknowledgment and recover the saved result and budget offline without repeating the task. |
| 61–62 | General Core and registry | Initialize without demo data, register actors, devices and services, then revoke a task grant and verify denial. |
| 63–64 | Execution and recovery | Run concurrent tasks with ordered steps, persistent events, service lifecycle and shared budgets. Recover committed state without replaying uncertain actions. |
| 65 | Assistant and profiles | Repeat the approved boot task through Core and verify Full, Edge and Micro behavior within the lab scope. |

Long-term enrollment, distributed synchronization, broader natural-language input, PC recovery and the Alpha decision remain open. Physical testing requires separate authorization.

**[Batches 41–45 / 第 41–45 批](management/MESH-41-45.md)** · Local Linux builds, discovery on dedicated channels, mutual authentication of local gateways and resource-aware selection across two servers. / 本地 Linux 构建、专用通道发现、本地网关双向认证和双服务器资源调度。

**[Four-guest checkpoint / 四机检查点](distribution/constellation/FOUR.md)** · [Evidence / 证据](https://github.com/JayM0826/PAOS/issues/216) covers isolated QEMU guests and reproducible builds. Physical ports, authenticated remote cooperation, durable recovery and full profile acceptance remain open. / 验证范围为隔离的 QEMU 来宾与可复核构建。实机移植、远端身份认证协同、持久化恢复和完整运行规格验收仍待完成。

**v0.6 · [Batches 36–40](management/PROFILES-36-40.md)** · Keep Full, Edge and Micro separate from hardware, role and UI choices. First validate the plan, then build and check the selected artifacts. The cooperation test adds a bare-metal Cortex-M3 indicator to the three Linux guests. Scope ends at 40.

**v0.6 · [第 36–40 批](management/PROFILES-36-40.md)** · Full、Edge、Micro 与硬件、职责及界面分别选择。先验证计划，再构建并检查选定产物。协同实验在三台 Linux 来宾之外增加一块裸机 Cortex-M3 指示器。授权止于 40。

**v0.6 · [Batches 31–35](management/UI-31-35.md)** · Follow the [three-guest demonstration](docs/THREE-GUEST-DEMO.md). A [branch preflight](https://github.com/JayM0826/PAOS/actions/runs/50501583899) demonstrated a memory check with the Desktop panel closed. Track final main verification in [#206](https://github.com/JayM0826/PAOS/issues/206).

**v0.6 · [第 31–35 批](management/UI-31-35.md)** · [三机演示](docs/THREE-GUEST-DEMO.md)在[分支预检](https://github.com/JayM0826/PAOS/actions/runs/50501583899)中展示了 Desktop 面板关闭期间完成的内存检查。主线最终复验见 [#206](https://github.com/JayM0826/PAOS/issues/206)。

For each batch, use the [delivery rules](management/BATCHES.md) and [current priorities](management/CURRENT.md) to choose one demonstrable outcome and record its budget, architecture review and handover.

The canonical Gate numbering is **G0-G7** (v0.5 section 22), product Gates V0-V4 (section 30). The tasks below are implementation work packages, not new Gates or promises of delivery dates.

## v0.6–v1.0 · PC Live and subsequent releases

The [Live roadmap](docs/PAOS-LIVE-ROADMAP.md#en) sets acceptance criteria for the OS, hardware and boot, graphics and intelligence tracks. Batch 20 delivered local intent routing. Keep the offline UEFI USB candidate and the direct-kernel QEMU serial lab as separate regression tests. Only the opt-in integration image targets isolated virtual Ethernet. Physical tests remain `blocked / not_run`. Emulation cannot authorize hardware activation.

| Batch | Acceptance target | Required evidence |
| --- | --- | --- |
| 21 | PC target and in-memory session | Driver and recovery inventory, read-only status, route replay checks |
| 22 | UEFI cold boot from virtual USB | Two independent builds, offline keyboard queries and shutdown, precise routing probes on both existing lab architectures |
| 23 | PC protection and rescue in emulation | No virtual internal disk writes, independent rescue, physical readiness gaps, score recomputation and reselection |
| 24 | Native guest home screen | Keyboard navigation, fallback to console, service visibility and operation declarations |
| 25 | Integrated Live candidate | Image and digest, authorized read-only data, quota denials and receipt recovery on separate virtual media |
| [26–30](management/PC-26-30.md) | One USB candidate | Boot without a serial port, show live status and check confirmation timing |
| 31 | [GUI independence](spec/adr/ADR-032-ui-independence.md) | Six bilingual principles, counterexamples and migration rules |
| 32 | PC service continuity | Replace the UI without resetting the service's launch count or reusing pending consent |
| 33 | Two headless guests | Edge samples its own memory. Server checks the preset intent offline and marks less than 20% available as `LOW` |
| 34 | Three guests, one task | After panel exit, the Desktop service stores the result. A new panel retrieves it without another request |
| 35 | Replacement and failure checks | Test alternative clients and crashes separately. Repeat the demo and PC recovery checks against the exact main revision |

For later stages use the current product gates at the top of this page. Installation and rollback need separate evidence. The V1 assistant device gate requires separate evidence.

## Engineering gates

**v0.5 hardware track.** Deliver independently bootable PAOS images or firmware for existing equipment. The G1 Linux pilot and G6 QEMU runs provide development evidence only. WP-062 tests direct boot and recovery on existing PCs and off-the-shelf boards. WP-070 measures power, wake, privacy and trusted controls on those devices. Focus on our own integrated device once independent builders reproduce the task and recovery on both families and measurements justify custom hardware. Maintain existing ports as the project grows. [Porting plan and PAOS ONE](hardware/README.md) · [Decision and migration](spec/adr/ADR-028-open-hardware.md)

| Gate | Work package | Exit evidence | Current status |
| --- | --- | --- | --- |
| G0 | WP-000 verify bilingual spec; WP-001 Rust baseline & lock; WP-002 DTO/IDL/ADR/security review; WP-003 language evaluation design | Reproducible build, typed input/output, authorization matrix, reviewed risk and tests | Partial: Windows and Ubuntu Rust baseline passes; local method shapes checked, transport review and gate evidence open |
| G1 | WP-010 local mock; WP-011 daemon/authenticated IPC; WP-012 authority/registry/journal/outbox; WP-013 component lifecycle & quotas | Trusted local capability dispatch, positive and negative tests, persistence/recovery, safe component removal, no LLM needed | [PILOT-001](docs/PILOT-001.md) uses Linux account identity for local mock calls. [Batch 5](https://github.com/JayM0826/PAOS/issues/142) checks committed event ownership, fixed receipts and rollback of skipped writes. Stop old writers for pilot-3 migration. Review the [integrated storage changes](management/INTEGRATION-REVIEW.md), [application identity](spec/adr/ADR-030-application-identity.md), [outbox proposal](https://github.com/JayM0826/PAOS/pull/126) and [component removal](https://github.com/JayM0826/PAOS/pull/14) separately. Real app isolation, production reserve sizing, physical power loss and CTS-049 remain open. [Earlier CI records](https://github.com/JayM0826/PAOS/blob/85c5930/ROADMAP.md) cover earlier revisions. |
| G2 | WP-020 Micro SDK and two ports; WP-021 device auth, transport & replay; WP-022 platform CTS | Same Micro Profile on ESP-IDF/FreeRTOS and Zephyr, behavior/safety evidence | [Shared C temperature result on both benches](profiles/micro/README.md); device auth and Micro CTS pending |
| G3 | WP-030 Harness A/B; WP-031 model interface/egress; WP-032 runtime install & sandboxed Python; WP-033 Compute Manager (WP-033A/B) | Replaceable Harness, bounded execution, sandbox escape tests, no secret access | [WP-030 offline clients and saved-plan scheduling](docs/WP-030-LOCAL-PLANS.md); independent Harness identity and isolation pending |
| G4 | WP-040 second Full & sync; WP-041 leases/fencing; WP-042 backup & device recovery | Recovery with distinct keys, partition/revocation and durable task ownership | [Local pilot snapshot export and inspection](docs/WP-042-LOCAL-SNAPSHOT.md); device recovery and sync planned |
| G5 | WP-050 family policy & sharing; WP-051 signed package distribution/removal & mock transactions; WP-052 open communication; [WP-053 service discovery](spec/adr/ADR-027-service-discovery.md) + WP-053A | Domain isolation, multi-approval, mock unknown-outcome reconciliation, community-compatible software, independent clients with equivalent discovery rights | WP-053 draft and [offline client comparison](tools/service_directory/README.md). Independently implemented clients and authenticated publication remain open. |
| G6 | WP-060 independent QEMU image; WP-061 rootfs/init/update; WP-062 existing x86_64 PCs and ARM64 boards | Independent boot, failure rollback, reproducible image, security review | [QEMU](distribution/README.md) covers x86_64 and ARM64 boots, embedded kernel and initramfs checks and x86_64 BIOS fallback. The [first UEFI review packet](hardware/ports/README.md) is blocked. Direct hardware evidence and recovery approval remain open. |
| G7 | WP-070 BSP/suspend/resume; WP-071 PAD tiers/benchmarks; WP-072 production hardening/community/release | Measured power/compute/storage, pilot user feedback, safety and compliance before product claims | Planned |

### v0.5 review scope

[§40](spec/en/PAOS-Architecture-v0.5-en.md#s40) ties G2 and G6 to target-specific builds with shared Profile behavior. Under G3 and G5, §§41–44 cover model evaluation, service declarations, routing and evidence. All 118 system cases for the 105 requirements remain `not_run`.

### v0.5 intelligence milestones

[ADR-029](spec/adr/ADR-029-intelligence.md) · [Exchange](spec/proposals/wp-033-exchange.json) · [Traceability](docs/TRACEABILITY.md). The [offline prototype](tools/placement/README.md) recomputes three fictional ratings and reselects after transfer permission changes. The [directory exercise](tools/service_directory/README.md) checks five declaration modes and discovery parity. An independent set of fictional ratings exercises one directory clock, withdrawal, re-selection and expiry without changing the original expired exchange. The live runtime still needs reviewed evidence sources, identity binding, durable grants, reservations, revocation and reconciliation.

| Work package | Deliverable and dependency | Exit evidence |
|---|---|---|
| G3 · WP-033A | Freeze a rating standard and reproducible evaluator before comparing configurations. | REQ-094–096 · CTS-104–107. Independent replay matches each dimension. Reject expired or incompatible results. |
| G3 · WP-033B | Use A plus WP-011/012 identity and recovery. Implement eligibility, deterministic ranking, reservations and a restricted decision log. | REQ-031, 097–099, 103–105 · CTS-108–111, 116, 118. Compare local, personal-domain and cloud options under one policy. Reproduce decisions, block revoked transfers and reconcile retries without double charges. |
| G5 · WP-053A | Integrate the operation map with WP-053 and WP-033B. Review publisher identity and revision changes under WP-002. | REQ-013, 070, 100–102 · CTS-112–115, 117 (SD-01). Built-in and third-party clients see identical permitted metadata under equal grants. Verify independent revocation and denial of invocation through discovery alone. |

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

PAOS spans hardware classes. CTS-071 separates Profile conformance from product readiness. A long-term alternative to Android and iOS is a goal for the mobile line.

V0: specification and local core; V1: assistant device prototype with independent boot, replaceable Harness, optional Python and dual Micro ports; V2: validated PAD product; V3: personal transaction main-device candidate; V4: general-purpose platform with mature open ecosystem. Price/value tiers remain independent of system Profile and security baseline. No production claims without measurements and review.

## Language rollout

Preserve G0-G7/V0-V4. G0/G1 Rust/SQL and Python validation; G2 C Micro; G3 Python reference harness, TypeScript second harness and cross-language SDK/optional runtimes; G4/G5 distributed services and native communication; G6/G7 platform/graphics/power. ADR-022 and `spec/language-matrix.json` define per-module choices; `spec/language-evaluation.json` specifies the planned comparison. No new gate sequence or implied completion.

---

# PAOS 研发路线图（中文）

## v0.6 Alpha · [第 66–70 批](management/INTEGRATION-66-70.md)

**执行权失效后仍可核验回执。** 在 G1 下扩展[通用 Core 验收](spec/zh/PAOS-Architecture-v0.5-zh.md#s22-continuity)。[ADR-038](spec/adr/ADR-038-continuity.md)界定私有实验范围。Linux 与 QEMU 结果在[研发进度](PROGRESS.md)中分别记录。

| 批次 | 演示目标 |
|---|---|
| 66–67 | 分别绑定实验用户和设备证书。向任务授权，验证凭据变更后旧授权失效。 |
| 68 | 在受限子进程内计算中位数。撤权后拒绝接收结果。 |
| 69 | 显式升级已停写的 v1 库。将冷快照恢复至独立 v2 归档，只读核查，禁止派发。 |
| 70 | 中断时保留未结算的预留额。助理离线重启后核对原信任锚，展示已提交的比较结果，不发起新调用。 |

个人配对、任意第三方代码执行、恢复后重新取得写权限及实机验收仍待完成。默认 Live 镜像保持离线。

## v0.6 Alpha · [第 46–65 批](management/INTEGRATION-46-65.md)

**第 61–65 批**优先建设通用 Core 第一阶段。以[第 60 批设备比较](https://github.com/JayM0826/PAOS/issues/249)作为用户可见的回归场景。将服务授权、执行记录与模型记账归入 Core。默认 PC 镜像保持离线。

[十二项验收标准](spec/zh/PAOS-Architecture-v0.5-zh.md#s22-core-phase-one) · [核心架构决策](spec/adr/ADR-037-general-core.md) · [镜像内任务](spec/adr/ADR-036-boot-task.md) · [推理架构决策](spec/adr/ADR-035-online-inference.md) · [交付规则](management/BATCHES.md) · [验收记录](PROGRESS.md)

| 批次 | 交付物 | 演示目标 |
| --- | --- | --- |
| 46–50 | 统一运行环境、镜像和隔离网络 | 在 QEMU 启动桌面、服务器和边缘节点，核验来宾身份，在断链后恢复连接并显示 Micro 回执。 |
| 51–55 | 推理与资源管理 | 接入兼容 OpenAI 的 HTTPS 接口，检查本地 Rust 分类器准入条件，测量双语准确率，预留费用并派发。隔离 HTTPS、本机 CPU 与真实线上服务分别举证。 |
| 56–60 | 镜像内完整任务 | 输入并确认受支持的问题，比较三台来宾实时读数，核对 Micro 回执，离线恢复结果和预算，避免重复执行。 |
| 61–62 | 通用 Core 与注册表 | 无演示数据初始化，登记主体、设备和服务，撤销任务授权并核验拒绝。 |
| 63–64 | 执行与恢复 | 并发执行多个有序步骤任务，持久化事件，管理服务生命周期与共享预算。恢复已提交状态，不重放结果未明的动作。 |
| 65 | 助理与运行规格 | 通过 Core 复跑获准的启动任务，在实验范围内验证 Full、Edge 和 Micro 行为。 |

长期登记、分布式同步、更多自然语言输入、PC 恢复与 Alpha 评审仍待完成。实机测试须另获授权。

每批按[交付规则](management/BATCHES.md)与[当前优先级](management/CURRENT.md)选择一项可演示的成果，记录预算、架构复核和交接。

## v0.6–v1.0 · PC Live 与后续版本

[Live 研发路线](docs/PAOS-LIVE-ROADMAP.md#zh)给出系统本体、硬件与启动、图形与交互、智能核心四线的验收条件。第 20 批已交付本地意图路由。离线 UEFI 启动盘候选和直接加载内核的 QEMU 串口实验分别保留为回归测试。仅显式选择的集成镜像面向隔离虚拟以太网。实机测试保持 `blocked / not_run`，仿真不能授权实机激活。

| 批次 | 验收目标 | 必需证据 |
| --- | --- | --- |
| 21 | PC 目标与内存会话 | 驱动与救援清单、只读状态、路由回放检查 |
| 22 | UEFI 从虚拟 U 盘冷启 | 独立双构建、断网键盘查询和关机、原有双架构实验精确路由探针 |
| 23 | PC 仿真保护与救援 | 模拟内盘零写入、独立救援、实机准入缺项、评分复算与重选 |
| 24 | 来宾原生图形首页 | 键盘导航、回退控制台、服务可见范围与操作声明 |
| 25 | 集成 Live 候选 | 镜像与摘要、授权只读查询、额度拒绝、独立虚拟介质上的回执恢复 |
| [26–30](management/PC-26-30.md) | 统一启动盘候选 | 无串口启动、显示来宾实时状态、核验确认时序 |
| 31 | [图形界面独立](spec/adr/ADR-032-ui-independence.md) | 六条双语原则、验收反例和迁移规则 |
| 32 | PC 服务连续运行 | 替换界面时服务的调用计数不重置，待确认请求不沿用 |
| 33 | 两个无图形来宾 | Edge 采集自身内存，Server 离线核对预置意图，可用内存低于 20% 时标为 `LOW` |
| 34 | 三个来宾协作完成一项任务 | 面板退出后，Desktop 服务保存结果。新面板读取原结果，不重新发起请求 |
| 35 | 界面替换与故障验证 | 分别测试替换客户端和异常退出。在主线精确提交上复验演示和 PC 恢复路径 |

后续阶段以本页顶部的产品里程碑为准，安装和回退须分别举证。V1 助理机门槛须另行举证。

## 工程门槛

**v0.5 硬件方向。** 为现有硬件交付能独立启动的 PAOS 系统镜像或固件。G1 Linux 原型与 G6 QEMU 运行仅作开发验证。WP-062 在现有电脑和市售板卡上验证直接启动和恢复。WP-070 在实机上测量功耗、唤醒、隐私和可信控制。独立团队能在两类设备上复现任务与恢复、实测瓶颈值得定制硬件解决后，再把重心转向自有整机。现有设备继续维护。[适配计划与 PAOS ONE](hardware/README.md#zh) · [决策与迁移](spec/adr/ADR-028-open-hardware.md#zh)

沿用 v0.5 §22 G0–G7、§30 V0–V4；WP 是实施任务，不是新 Gate 或工期承诺。

| Gate | 工作包 | 退出证据 | 当前状态 |
|---|---|---|---|
| G0 | WP-000 双语规范；001 Rust/锁定；002 DTO/IDL/ADR/安全审查；003 语言评估 | 可复现构建、类型化输入输出、授权矩阵、审查风险与测试 | 部分；Windows 与 Ubuntu Rust 基线通过，候选方法结构已校验，传输评审及门槛证据待补 |
| G1 | WP-010 本地模拟；WP-011 后台/认证 IPC；WP-012 权限/注册/日志/outbox；WP-013 组件生命周期与配额 | 可信本地能力分发、正反向测试、持久化/恢复、安全移除组件；无需 LLM | [PILOT-001](docs/PILOT-001.md)以 Linux 账户身份执行本地模拟调用。[第五批](https://github.com/JayM0826/PAOS/issues/142)检查已提交事件归属、固定回执与写入被跳过时的回滚。迁移到 pilot-3 期间须停止旧写入者。分别评审[已集成的存储变更](management/INTEGRATION-REVIEW.md)、[应用身份](spec/adr/ADR-030-application-identity.md)、[外部执行意图提案](https://github.com/JayM0826/PAOS/pull/126)和[组件移除](https://github.com/JayM0826/PAOS/pull/14)。真实应用隔离、生产预留空间定量、实物断电与 CTS-049 待完成。[早期 CI 记录](https://github.com/JayM0826/PAOS/blob/85c5930/ROADMAP.md)对应当时版本。 |
| G2 | 020 Micro SDK/两个端口；021 认证/传输/防重放；022 平台 CTS | ESP-IDF/FreeRTOS 与 Zephyr 同规格行为、安全证据 | [两个台架共用 C 温度结果](profiles/micro/README.md)；设备认证及 Micro CTS 待做 |
| G3 | 030 Harness A/B；031 模型/外发；032 运行时安装/Python 沙箱；033 计算管理（WP-033A/B） | Harness 可替换、有限额执行、逃逸测试、无秘密访问 | [WP-030 离线客户端及已保存计划调度](docs/WP-030-LOCAL-PLANS.md)；独立 Harness 身份和隔离待做 |
| G4 | 040 第二 Full/同步；041 租约/fencing；042 备份/恢复 | 独立密钥恢复、分区/撤权、持久任务归属 | [本地试点快照导出和检查](docs/WP-042-LOCAL-SNAPSHOT.md)；设备恢复及同步待做 |
| G5 | 050 家庭策略/共享；051 签名分发/卸载/模拟交易；052 开放通信；[053 服务发现](spec/adr/ADR-027-service-discovery.md#zh) + WP-053A | 域隔离、多方审批、未知交易对账、社区兼容、独立客户端同权查询 | WP-053 草案已有[离线客户端对比](tools/service_directory/README.md)。独立实现的客户端与发布认证仍待完成。 |
| G6 | 060 独立 QEMU；061 rootfs/init/更新；062 现有 x86_64 电脑和 ARM64 板卡 | 独立启动、失败回滚、可复现镜像、安全审查 | [QEMU](distribution/README.md)覆盖 x86_64 和 ARM64 启动、内嵌内核和初始文件系统核验及 x86_64 BIOS 回退。[首台 UEFI 候选材料](hardware/ports/README.md)仍处于阻塞状态，待取得实机证据并批准恢复方案。 |
| G7 | 070 BSP/休眠唤醒；071 PAD 分档/基准；072 生产加固/社区/发布 | 功耗/计算/存储实测、用户反馈、安全及合规 | 计划 |

### v0.5 评审范围

[第 40 章](spec/zh/PAOS-Architecture-v0.5-zh.md#s40)把 G2、G6 的设备构建与共享运行规格关联起来。G3 和 G5 按第 41–44 章设计模型评价、服务声明、调度及证据。105 条需求对应的 118 项系统验收用例均为 `not_run`。

### v0.5 原生智能里程碑

[ADR-029](spec/adr/ADR-029-intelligence.md#zh) · [交互示例](spec/proposals/wp-033-exchange.json) · [验收映射](docs/TRACEABILITY.md)。[离线原型](tools/placement/README.md#zh)复算三份模拟评级，传输权限变化后重新选择。[目录实验](tools/service_directory/README.md)检查五种声明和同权发现。另用独立模拟评级在同一目录时钟下检查撤权、重选与过期，原交互样例仍按时失效。实际运行仍需评审证据来源、身份绑定、持久授权、额度预留、撤权与核对机制。

| 工作包 | 交付物与依赖 | 通过条件 |
|---|---|---|
| G3 · WP-033A | 比较模型配置前先冻结评价标准，实现可复现的评价工具。 | REQ-094–096 · CTS-104–107。独立复算各维一致，拒绝过期或不兼容的结果。 |
| G3 · WP-033B | 依赖 A 和 WP-011/012 的身份与恢复机制。实现资格筛选、确定性排序、预算预留和受限决策日志。 | REQ-031、097–099、103–105 · CTS-108–111、116、118。统一评估本机、个人域内其他设备和云端方案。可复算选择，阻止已撤权的外发，重试对账不重复扣费。 |
| G5 · WP-053A | 将操作声明接入 WP-053 和 WP-033B，由 WP-002 评审发布者身份与版本变更。 | REQ-013、070、100–102 · CTS-112–115、117（SD-01）。内置与第三方客户端同权时可见元数据一致。验证单独撤权互不影响，均不能凭发现权直接调用。 |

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

PAOS 面向多种硬件。CTS-071 区分运行规格合规性和产品成熟度。替代 Android 和 iOS 是移动产品线的长期目标。

V0 规范/本地核心；V1 独立启动助理机原型、可换 Harness、可选 Python、双 Micro；V2 实测 PAD；V3 事务主终端候选；V4 通用开放平台。价格与规格、安全独立，实测与审查前不宣称生产可用。

语言引入：G0/G1 Rust/SQL、Python 校验；G2 C Micro；G3 Python/TypeScript Harness、跨语言 SDK/可选运行时；G4/G5 分布式与通信；G6/G7 平台/图形/功耗。见 ADR-022 和矩阵/评估；不新设 Gate 或暗示已完成。
