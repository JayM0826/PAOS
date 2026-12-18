# Integration handover / 集成交接

Date / 日期 · 2026-12-18
Branch / 分支 · `relay/batch-15-7176cdced5`
Baseline / 基线 · `6c558e8fa3a8bc2c3583e2b44dd2a3d0ff44c13c`

## Scope / 范围

Owner mandate under [#145](https://github.com/JayM0826/PAOS/issues/145) covers batches 15–17 only. Fresh integration per batch, versioned shared contracts, up to eight simultaneous specialists, independent review, up to two corrections. Check the 180-minute and 18-call budget at intake, midpoint and delivery including main CI. Continuous mode off. Stop after 17. Only the external instruction and approved plan govern execution. / 所有者仅授权第十五至十七批。每批独立集成，共享版本化契约，最多八名专项人员并行，独立评审，最多两轮修复。每批含主线复验限 180 分钟、18 次调用，立项、中途和交付时核对。持续模式关闭，第十七批后停止。以外部指令和核准计划为准。

| Batch / 批次 | Demonstration and rejection / 演示与拒绝条件 |
|---|---|
| 15 · G4/G6 WP-042/060 | On resume preserve an occupied completion snapshot byte-for-byte. Reject before export without a success reply. / 恢复时保留既有完成快照的每个字节，导出前拒绝且不返回成功帧。 |
| 16 · G3/G6 WP-030/060 | On reboot dispatch only the overdue local task once. Retry is empty and a future task stays blocked. / 再次启动后只执行一次已到期的本地任务，重试为空，未到期任务仍受阻。 |
| 17 · G3/G6 WP-030/060 | Keep a partly completed plan canceled across boots. Supplying the missing grant cannot restart it or consume another call. / 跨启动保留部分完成计划的取消状态，补齐授权仍无法重启计划或再次扣次。 |

## Evidence / 证据

[Progress / 进度](../PROGRESS.md)

Batch 15 · `relay/batch-15-7176cdced5` · `7176cdce` → `6c558e8f` · G4/G6 WP-042/060 · REQ-018/034/045 · ADR-021/028. Partial Windows host demo. Resume preserved occupied `complete.sqlite` and stopped before export. / 第十五批 Windows 主机局部演示。恢复时保留已占用的完成快照，导出前停止。

17 offline tests discovered once each, 15 passed. Windows lacked permission for relative and dangling symlinks, so both skipped. Independent review, merge, main CI and x86_64/aarch64 QEMU checks pending. No physical run. / 离线发现 17 项各一次，通过 15 项。Windows 权限不足，跳过相对及悬空符号链接两项。独立评审、合并、主线 CI 和双架构虚拟机验证待办，实机未测。

[Batch 14 / 第十四批 #166](https://github.com/JayM0826/PAOS/pull/166) merged at `40c7af45`. Main passed [six CI jobs](https://github.com/JayM0826/PAOS/actions/runs/50276338350) and [both QEMU targets](https://github.com/JayM0826/PAOS/actions/runs/50276338107). / 第十四批合并后的主线通过六项常规作业与两项虚拟机启动作业。

[CI inputs / 构建输入](../docs/CI-INPUT-CACHE.md) · `19e39bca` · G4/G6 WP-042/060 · REQ-018/034/045 · ADR-021/028. Verify public Cargo archives against the lock before use. Save only from main. Keep two independent builds and boot both target architectures. Compare verified cache hits separately from wall time and whole-host CPU. / 使用前按锁文件校验公开依赖包，仅主线写入缓存。保留独立双构建和双架构启动。分别统计核验命中、交付耗时与整机 CPU。

Review against VISION, architecture §1 and the local contract. CI inputs do not change the independent OS image model, core, removable profiles, rights, quota, retry or revocation. Local simulation only. No external dispatch, physical board claim or gate change. All 118 CTS and 10 language evaluations remain `not_run`. / 对照愿景、架构第 1 章和本地契约。构建输入不改变独立系统镜像、核心、可裁剪配置、权限、配额、重试或撤权。仅本地模拟，无对外派发、实机结论或门槛变更。118 项系统验收和 10 项语言评估仍未运行。

## Pending and blockers / 遗留与阻塞

Recheck both symlinks on a supported host. Keep live collision testing deferred. / 在支持的平台复测两种符号链接，真实访客冲突测试另行安排。

Deferred separately — proposed ADR-030, same-account transfer, application identity, unknown outcomes, quota and retention, snapshot migration, board readiness, evaluator trust, live AI and dispatch. / 另行处理 ADR-030 提案、同账户转交、应用身份、未知结果、额度与留存、快照迁移、实机准备、评价方信任、真实 AI 和派发。

Durable ownership and order history remain deferred. / 持久归属与历史订单另议。

## Resume / 恢复

Follow [memory](README.md) and [batch rules](BATCHES.md). Verify the pinned plan and external mandate before intake. This record alone cannot authorize a launch or merge. / 遵循研发记忆与批次规则。启动前核验锁定计划与外部授权。交接记录本身不能授权启动或合并。

## Next batch / 下一批

- Batch / 批次 · 16
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · G3/G6 WP-030/060. Dispatch only the overdue local task across two boots. / 跨两次启动仅派发到期的本地任务。
- Acceptance / 验收 · On boot two run the overdue task once, recheck future task denial and require an empty retry. / 第二次启动仅执行到期任务一次，复核未到期任务仍被拒绝且重试为空。
- Budget / 预算 · 180 minutes and 18 calls including one demo, independent review, up to two repairs and main CI. / 180 分钟、18 次调用，含一次演示、独立评审、最多两次修复及主线验证。
- Architecture / 架构 · Offline fixture only. Preserve fixed verbs, permissions and both boot targets. / 仅离线模拟，保留固定操作、权限及双架构启动目标。
- Evidence / 证据 · Compare both boot traces, dispatch counts and retry results. / 对比两次启动轨迹、派发次数和重试结果。
- Blockers / 阻塞 · None. / 无。
- First step / 第一步 · Verify ownership and exact main CI, then inspect local scheduling fixtures. / 核对归属及主线精确提交 CI，再检查本地调度模拟测试。
