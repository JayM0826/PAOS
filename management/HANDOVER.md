# Integration handover / 集成交接

Date / 日期 · 2026-12-19
Branch / 分支 · `codex/v06-alpha-mandate`
Baseline / 基线 · `a03e204e37fa59d666f7b67fb2c07e6b32df613f`

## Scope / 范围

The owner approved v0.6 Alpha development for batches 18–20. This replaces the single-test proposal for 18. The truncated cancellation reply stays in scope. Each batch starts from verified main, uses one fresh integrator and at most eight concurrent specialists including reviewers. Share frozen interfaces and reviewed evidence. Separate file ownership and independent review are mandatory. Stop after 20. No continuous mode.

所有者批准第十八至二十批 v0.6 Alpha 研发，替换第十八批单项测试提案，保留取消回执截断回归。每批从已核验主线开始，由新集成会话负责，含评审人在内最多八名专项人员并行。共享冻结接口和已核验证据，分开文件归属并独立审核。第二十批后停止，不开启持续模式。

| Batch / 批次 | Observable milestone and negative control / 演示和反例 |
|---|---|
| 18 · G1/G6 WP-030/060 | Inspect guest resources, services, tasks and permission state through bounded console commands. Reject malformed input, avoid changes on inspection. / 通过受限控制台查询访客资源、服务、任务和权限状态。拒绝非法输入，查询不改变状态。 |
| 19 · G3/G6 WP-031/033A/060 | Run a small locally trained bilingual intent classifier on CPU. Report accuracy on held-out inputs, time and memory. Test stop, refusal and model absence. / 在 CPU 上运行本地训练的双语意图分类器，记录留出样本表现、耗时与内存。验证停止、拒绝和缺失模型。 |
| 20 · G3/G5/G6 WP-033B/053A/060 | Match a service requirement against two rated local configurations. Demonstrate an eligible inference, a recorded decision and a refusal with zero dispatches. / 根据服务需求在两种已评价的本地配置中选择，演示推理、决策记录及无匹配时零派发。 |

Preserve local operator boundaries and both boot targets. A prediction cannot grant access or execute actions. No arbitrary shell, remote provider, new IPC, paid service, physical activation, public release or changes to gate status. Verify real image behaviour in both QEMU jobs. Record any missing result explicitly. Existing pilot and optional AI must remain separable.

保留本机操作者边界和双架构启动。预测不能授权或执行操作。禁止任意命令、外部模型服务、新增进程间通信、付费、实机激活、公开发行或调整门禁状态。双架构 QEMU 作业核验镜像行为，缺失结果明确记录。已有试点与可选智能模块保持可分离。

## Evidence / 证据

[Batch 17 / 第十七批 #173](https://github.com/JayM0826/PAOS/pull/173) merged at `a03e204`. [Core / 核心](https://github.com/JayM0826/PAOS/actions/runs/50321741226) and [boot / 启动](https://github.com/JayM0826/PAOS/actions/runs/50321741028) passed all eight jobs. / 第十七批已合并，主线八个作业全部通过。下列各批记录为合并前的历史证据。 Earlier batch entries below are pre-merge history.

[Progress / 进度](../PROGRESS.md)

Batch 17 · `relay/batch-17-cbb3f61f96` · `cbb3f61f` → `51351859` · G3/G6 WP-030/060 · REQ-010/014/034/038 · ADR-021/028. Partial Windows host simulation. Step 2 lacked permission. After two cancellations the reboot fixture added the missing grant. Due selection stayed empty, manual resume returned `CONFLICT`, and one confirmed step and one charged call remained. / 第十七批 Windows 主机局部模拟。第二步缺少授权，两次取消后模拟重启并补齐授权。到期选择为空，手动恢复返回冲突，仍只确认一步、扣次一次。

Correction 1 · At `00718b1b`, a hard link to any of `cancel.db`, `cancel.db-wal` or `cancel.db-shm` allowed seven mock CLI calls per resume. The guest now requires each existing file to be regular with one link. All three cases stopped before any CLI call, with no reply and unchanged targets. / 首次修复。原版恢复时数据库、预写日志或共享内存文件任一存在硬链接仍会调用模拟命令七次。现要求已有文件为单链接普通文件。三种情况均在调用前停止，无回复，目标内容未变。

18 focused tests passed including second-charge rejection. Windows skipped one symlink test for lack of privilege. Independent re-review, merge, main CI and x86_64/aarch64 QEMU pending. Hardware untested. Stop after 17 pending new owner authorization. / 专项测试通过 18 项，含拒绝重复扣次。Windows 权限不足跳过一项符号链接测试。独立复审、合并、主线 CI 与双架构虚拟机验证待办。实机未测。第十七批后停止，等待所有者重新授权。

Batch 16 · `relay/batch-16-8ecea0a004` · `8ecea0a0` → `d4d18dc1` · G3/G6 WP-030/060 · REQ-010/014/034/038 · ADR-021/028. Partial Windows host demo. Boot one staged two plans. Boot two dispatched only the overdue plan once, returned an empty retry and denied the future plan with `UNAVAILABLE`. / 第十六批 Windows 主机局部演示。首次启动暂存两个计划，第二次仅派发到期计划一次，重试为空，未来计划仍被拒绝。

Correction 1 · The malformed store fixture exposed stderr at `ec5c4535`. The corrected guest stops on CLI diagnostics or wrong exit without serial diagnostics, reply or later commands. Silent exit 1 still returns the expected future denial JSON. / 首次修复。损坏存储模拟曾泄露标准错误。修复后遇命令诊断或退出码异常即停止，串口无诊断、无回复、不再执行后续命令。正常拒绝仍以退出码 1 返回未来计划的 JSON。

81 offline tests passed, 3 Windows symlink tests skipped. Independent re-review, merge, main CI and x86_64/aarch64 QEMU pending. No physical tests. / 离线通过 81 项，Windows 跳过 3 项符号链接测试。独立复审、合并、主线 CI 和双架构虚拟机验证待办，实机未测。

Batch 15 · `relay/batch-15-7176cdced5` · `7176cdce` → `6c558e8f` · G4/G6 WP-042/060 · REQ-018/034/045 · ADR-021/028. Partial Windows host demo. Resume preserved occupied `complete.sqlite` and stopped before export. / 第十五批 Windows 主机局部演示。恢复时保留已占用的完成快照，导出前停止。

17 offline tests discovered once each, 15 passed. Windows lacked permission for relative and dangling symlinks, so both skipped. Independent review, merge, main CI and x86_64/aarch64 QEMU checks pending. No physical run. / 离线发现 17 项各一次，通过 15 项。Windows 权限不足，跳过相对及悬空符号链接两项。独立评审、合并、主线 CI 和双架构虚拟机验证待办，实机未测。

[Batch 14 / 第十四批 #166](https://github.com/JayM0826/PAOS/pull/166) merged at `40c7af45`. Main passed [six CI jobs](https://github.com/JayM0826/PAOS/actions/runs/50276338350) and [both QEMU targets](https://github.com/JayM0826/PAOS/actions/runs/50276338107). / 第十四批合并后的主线通过六项常规作业与两项虚拟机启动作业。

[CI inputs / 构建输入](../docs/CI-INPUT-CACHE.md) · `19e39bca` · G4/G6 WP-042/060 · REQ-018/034/045 · ADR-021/028. Verify public Cargo archives against the lock before use. Save only from main. Keep two independent builds and boot both target architectures. Compare verified cache hits separately from wall time and whole-host CPU. / 使用前按锁文件校验公开依赖包，仅主线写入缓存。保留独立双构建和双架构启动。分别统计核验命中、交付耗时与整机 CPU。

Review against VISION, architecture §1 and the local contract. CI inputs do not change the independent OS image model, core, removable profiles, rights, quota, retry or revocation. Local simulation only. No external dispatch, physical board claim or gate change. All 118 CTS and 10 language evaluations remain `not_run`. / 对照愿景、架构第 1 章和本地契约。构建输入不改变独立系统镜像、核心、可裁剪配置、权限、配额、重试或撤权。仅本地模拟，无对外派发、实机结论或门槛变更。118 项系统验收和 10 项语言评估仍未运行。

## Pending and blockers / 遗留与阻塞

Defer live cancellation failure injection. Batch 18 includes offline rejection of a truncated reply. / 真实环境取消故障注入另议。第十八批保留离线拒绝截断回执的测试。

Recheck the due symlink on a supported host. Defer live scheduling and hardware activation. / 在支持的平台复测调度符号链接，真实调度和硬件启用另议。

Recheck both symlinks on a supported host. Keep live collision testing deferred. / 在支持的平台复测两种符号链接，真实访客冲突测试另行安排。

Deferred separately — proposed ADR-030, same-account transfer, application identity, unknown outcomes, quota and retention, snapshot migration, board readiness, evaluator trust, production AI and external dispatch. / 另行处理 ADR-030 提案、同账户转交、应用身份、未知结果、额度与留存、快照迁移、实机准备、评价方信任、生产级 AI 和外部派发。

Durable ownership and order history remain deferred. / 持久归属与历史订单另议。

## Resume / 恢复

Follow [memory](README.md) and [batch rules](BATCHES.md). Verify the pinned plan and external mandate before intake. This record alone cannot authorize a launch or merge. / 遵循研发记忆与批次规则。启动前核验锁定计划与外部授权。交接记录本身不能授权启动或合并。

## Next batch / 下一批

- Batch / 批次 · 18
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · G1/G6 WP-030/060. Inspect PAOS resources and local services from a booted guest console. / 从启动后的访客控制台查询系统资源与本地服务。
- Acceptance / 验收 · Inspect resources, task, service and permission state on both targets, reject malformed commands and truncated cancellation evidence. / 双架构查询资源、任务、服务及权限状态，拒绝非法命令与截断的取消证据。
- Budget / 预算 · Each batch has 240 minutes, 24 calls and up to two repairs including review, merge and main verification. Costs unknown. / 每批 240 分钟、24 次调用、最多两轮修复，含审核、合并与主线复验，费用未知。
- Architecture / 架构 · Only fixed unprivileged inspection. Keep the trusted pilot boundary, no arbitrary command execution or state changes. / 固定的非特权查询，保持本地试点边界，不执行任意命令或改变状态。
- Evidence / 证据 · Compare before and after on host fixtures and both QEMU architectures. Keep CTS status unchanged. / 主机夹具和双架构虚拟机对照前后状态，保留系统验收状态。
- Blockers / 阻塞 · None. / 无。
- First step / 第一步 · Verify the external mandate, main, open work, checks and shared interfaces before dispatch. / 派发前核实外部授权、主线、开放任务、检查结果和共享接口。
