# Integration handover / 集成交接

Date / 日期 · 2026-12-19
Branch / 分支 · `relay/batch-20-2cb736c4e6`
Baseline / 基线 · `a7fb1743346a30a8b6814dbf63a0a3317427e2db`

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

Batch 20 · G3/G5/G6 WP-033A/B, WP-053A, WP-060 · REQ-031/034/094–105 · ADR-021/028/029 · `2cb736c4` (#178 merged) → `a7fb1743`. Local routing demonstrated on Windows and both QEMU targets. Coverage remains partial. / 第十九批已合并。第二十批已在 Windows 和双架构虚拟机演示本地路由，仅覆盖部分需求。

An interrupted module resumed successfully from receipts after three failed automated restarts. / 一项模块任务中断，自动重启三次均失败，随后依据回执成功续接。

At `973a1918`, replay accepted 49/50 with context selected and a fixture used 90. Both `status-v1` scores now require exact integers in {0, 16, 33, 50, 66, 83, 100} from floor(100 × correct / 6). On both architectures and boots, tests coordinate selection, nested profile and scratch estimate. Context passes at 33/50 and fails at 49/50 or 33/90. Compact replies with 99 or a context score of 90 also fail. / 原回放误收 49/50 的 context 选择，夹具曾用 90。两项评分现仅接受六题正确率向下取整所得的上述整数。双架构首次和恢复启动测试同步修改选择、内层配置和暂存估算，接受 33/50，拒绝 49/50、33/90 及 compact 回执中两项分别伪造为 99 或 90 的情况。

Coordinator verification only · `verify/v06-20-75b25aab` · `043b9581ba290f825ed21b142d23924fb386cd08` · prior tree `274cd8c496f2db2f9d8f92e7651c19a70f67b4eb`. Both `ci.yml` and `qemu-boot.yml` passed with live guests. Windows offline debug CLI and digest-checked archives from run `50458868861` reproduced the comparison in `docs/V06-ROUTING.md`. Only replay checks, tests and measurement docs changed afterward. / 协调方仅复核上述旧实现树，两项工作流和双架构访客实测通过。Windows 离线调试版与核验摘要后的归档经严格回放复现指南结果。后续仅修订回放校验、测试和测量文档，运行时代码未变。

Demo / 演示 · `route show memory usage` and / 与 `limit show memory usage`. Per request across two Windows runs or first and resumed boots, each rated profile scored 6/6. Every success returned `system`. All charges were zero. Limited requests stopped before scoring, with no diagnostic fallback. / Windows 两轮及各访客首次和恢复启动结果一致。下表按单次请求统计用户推理派发。两种配置评分均为六题全对，成功均返回 system，全部零扣费。受限请求在评分前拒绝，不回退到诊断推理。

| Target / 目标 | compact/context (%) | Standard 8192 KiB / 标准 | Precise 8192 KiB / 精确 | Limited 1024 KiB / 受限 |
|---|---|---|---|---|
| Windows x86_64 CLI | 100/100 | compact × 1 | context × 1 | NO_MATCH × 0 |
| QEMU x86_64 · `17298152720` | 100/100 | compact × 1 | Unprobed / 未测 | NO_MATCH × 0 |
| QEMU aarch64 · `17298012023` | 100/100 | compact × 1 | Unprobed / 未测 | NO_MATCH × 0 |

The manifest prefers compact (4096 KiB) for standard at ≥50%, then context (8192 KiB). Precise requires context at ≥66%. Estimates are admission limits. / 标准操作要求至少 50%，优先 compact，其次 context。精确操作仅接受至少 66% 的 context。内存估算仅用于准入。

Windows · `python -B -X utf8 -m unittest discover -s distribution/qemu -p test_console.py` passed 15 synthetic tests before and after checkpoint edits. / 更新记录前后，Windows 主机均通过 15 项模拟回放测试。

VISION · §1 · contract · Local operator simulation only. Scores and predictions grant no authority. Independent boot, removable profiles, identity, grants, revocation, quotas, retry and recovery remain unchanged. No WP-033 certification or gate advancement. 118 CTS and 10 language evaluations remain `not_run`. / 对照愿景、架构第 1 章及契约，仅限本机操作者模拟。评分和预测不授权。独立启动、可裁剪配置、身份、授权、撤权、配额、重试与恢复语义不变。未获评分认证，不推进门禁，118 项系统验收和 10 项语言评估仍未运行。

Batch 20 limits · 240 minutes, 24 calls, two repairs, eight concurrent agents including review. Reserve review and main verification. Cost unknown. / 第二十批上限为 240 分钟、24 次调用、两轮修复、含评审最多八人并行。预留复审及主线复验，成本未知。

### Prior results / 历史结果

Batch 19 · G3/G6 WP-031/033A/060 · REQ-094–096 · ADR-021/028/029 · `deb85b29` (#176, batch 18 merged) → `f6cf5840`. Optional CPU classification demonstrated locally. Guest comparison resolved for two probes only. / 第十八批已合并。第十九批已演示可选本地 CPU 分类，已补齐两条探针的访客对比证据。

Corrections · Addressed Clippy findings. Replay now rejects successful replies with `elapsed_us >= 2000000` on either boot. The second repair changed replay validation, tests and measurement docs only. / 两次修复依次处理 Clippy 问题和两秒协作期限。两次启动回放均拒绝达到或超过期限的成功回执，第二次仅改回放校验、测试与测量文档。

Run `50452285556` · `context` · 12/12 labels matched. Fit and score times cover two CLI calls or first and resumed boots. Scratch is an admission estimate. RAM use and hardware speed remain unknown. / 标签全部符合预期。拟合与评分耗时依次对应两次命令行调用或首次与恢复启动。暂存估算仅用于准入，未测实际内存或硬件性能。

| Target / 目标 | show memory usage (µs) | 查看任务进度 (µs) | Configured budget / 配置预算 (KiB) | Estimated scratch / 暂存估算 (KiB) |
| --- | --- | --- | ---: | ---: |
| Windows x86_64 CLI | system 545 / 523 | task 468 / 512 | 8192 | 8192 |
| QEMU x86_64 | system 2054 / 2152 | task 367 / 392 | 8192 | 8192 |
| QEMU aarch64 | system 3850 / 3632 | task 705 / 1150 | 8192 | 8192 |

Coordinator verification only · `verify/v06-19-b7eb8631` · `fc70c3710791e420deef495a10d4bb946c5b6061` · prior tree `12b88aa866fba38b55cc746714f48159e6427f21`. Both `ci.yml` and `qemu-boot.yml` passed with live guests. Windows debug CLI and digest-checked archive replay reproduced the comparison. / 协调方仅核验上述历史实现树。两项工作流及双架构虚拟机运行通过，Windows 调试版命令行与摘要核验后的归档回放复现了对比结果。

Earlier evidence / 历史证据

Batch 18 · G1/G6 WP-030/060 · `0439fef7` → `e22a4254`. Guest inspection demonstrated on both QEMU targets. Replay now rejects coordinated permission changes on either boot. The coordinator verified the implementation tree only. / 第十八批已在双架构虚拟机演示访客查询。回放现可拒绝任一启动阶段的权限同步篡改。协调方仅预验了实现树。

At `ab032f10`, setting `revoked_grants=1` in all four first-boot status replies before the call passed replay despite a successful call and zero revocations at shutdown. Reproduced on the x86_64 host fixture. Both phases now require initial `grants=1` and `revoked_grants=0`. The same archive failed as expected. / 原版只比较状态是否相同。首次调用前四条状态同时伪造一次撤权，虽随后调用成功且关机时撤权为零，回放仍通过。主机夹具已复现。修复后两阶段初始状态均须授权一次、撤权零次，原反例被拒绝。

Coordinator precheck · `verify/v06-18-0f60ffa7` · `d14a18d1fa8b0e90d27f954bbcff14968b7aadfa` · tree `bf59fd55f5b4fa3d23f018263949a1759f4b9e77`. Both `ci.yml` and `qemu-boot.yml` passed, including live x86_64 and aarch64 guests. This closes the emulator evidence gap. Local BusyBox unavailable. Physical hardware untested. / 协调方确认上述仅验证提交与实现树一致，两项工作流及双架构虚拟机实际启动均通过，已补齐仿真证据。本地缺少 BusyBox，实机未测。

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

Batch 20 pending · Coordinator checkpoint validation, final candidate tests, independent re-review, feature and PR CI, merge and exact main CI confirmation. Local BusyBox unavailable. Physical hardware untested. Defer authenticated registration, billing, external dispatch and durable audit replay. Stop after 20. Batch 21 requires new owner authorization. / 第二十批待协调方校验交接、测试最终候选、独立复审、分支与 PR 检查、合并及主线精确提交复验。本地缺少 BusyBox，实机未测。认证注册、计费、外部派发与持久审计回放另议。第二十批后停止，第二十一批须所有者重新授权。

Defer live cancellation failure injection. Batch 18 includes offline rejection of a truncated reply. / 真实环境取消故障注入另议。第十八批保留离线拒绝截断回执的测试。

Recheck the due symlink on a supported host. Defer live scheduling and hardware activation. / 在支持的平台复测调度符号链接，真实调度和硬件启用另议。

Recheck both symlinks on a supported host. Keep live collision testing deferred. / 在支持的平台复测两种符号链接，真实访客冲突测试另行安排。

Deferred separately — proposed ADR-030, same-account transfer, application identity, unknown outcomes, quota and retention, snapshot migration, board readiness, evaluator trust, production AI and external dispatch. / 另行处理 ADR-030 提案、同账户转交、应用身份、未知结果、额度与留存、快照迁移、实机准备、评价方信任、生产级 AI 和外部派发。

Durable ownership and order history remain deferred. / 持久归属与历史订单另议。

## Resume / 恢复

Follow [memory](README.md) and [batch rules](BATCHES.md). Verify the pinned plan and external mandate before intake. This record alone cannot authorize a launch or merge. / 遵循研发记忆与批次规则。启动前核验锁定计划与外部授权。交接记录本身不能授权启动或合并。

## Next batch / 下一批

- Batch / 批次 · 21
- Agent limit / 子 Agent 上限 · 1
- Milestone / 里程碑 · Proposed offline audit of route replay consistency. Unstarted. / 提议离线审计路由回放一致性，尚未启动。
- Acceptance / 验收 · Accept unchanged fixtures and reject a forged dispatch on refusal. / 接受原始夹具，拒绝伪造的拒绝后派发。
- Budget / 预算 · Pending owner approval. Cost unknown. / 预算待所有者批准，成本未知。
- Architecture / 架构 · Use offline fixtures only. No inference or new authority. / 仅使用离线夹具，不推理、不新增权限。
- Evidence / 证据 · Compare original and altered refusals for both boot targets. / 对比双架构原始及篡改后的拒绝回执。
- Blockers / 阻塞 · Owner mandate ends at 20. New authorization required. / 所有者授权止于第二十批，须重新授权。
- First step / 第一步 · Stay stopped until new authorization, then verify main and CI. / 重新授权前保持停止，获批后核验主线和 CI。
