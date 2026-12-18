# Integration handover / 集成交接

Date / 日期 · 2026-12-18
Branch / 分支 · `relay/batch-17-cbb3f61f96`
Baseline / 基线 · `51351859c8c47c77cc5a08b03d652446d0c248e0`

## Scope / 范围

Owner mandate under [#145](https://github.com/JayM0826/PAOS/issues/145) covers batches 15–17 only. Fresh integration per batch, versioned shared contracts, up to eight simultaneous specialists, independent review, up to two corrections. Check the 180-minute and 18-call budget at intake, midpoint and delivery including main CI. Continuous mode off. Stop after 17. Only the external instruction and approved plan govern execution. / 所有者仅授权第十五至十七批。每批独立集成，共享版本化契约，最多八名专项人员并行，独立评审，最多两轮修复。每批含主线复验限 180 分钟、18 次调用，立项、中途和交付时核对。持续模式关闭，第十七批后停止。以外部指令和核准计划为准。

| Batch / 批次 | Demonstration and rejection / 演示与拒绝条件 |
|---|---|
| 15 · G4/G6 WP-042/060 | On resume preserve an occupied completion snapshot byte-for-byte. Reject before export without a success reply. / 恢复时保留既有完成快照的每个字节，导出前拒绝且不返回成功帧。 |
| 16 · G3/G6 WP-030/060 | On reboot dispatch only the overdue local task once. Retry is empty and a future task stays blocked. / 再次启动后只执行一次已到期的本地任务，重试为空，未到期任务仍受阻。 |
| 17 · G3/G6 WP-030/060 | Keep a partly completed plan canceled across boots. Supplying the missing grant cannot restart it or consume another call. / 跨启动保留部分完成计划的取消状态，补齐授权仍无法重启计划或再次扣次。 |

## Evidence / 证据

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

Defer live cancellation failure injection. Batch 18 requires new owner authorization. / 真实环境取消故障注入另议。第十八批须获所有者新授权。

Recheck the due symlink on a supported host. Defer live scheduling and hardware activation. / 在支持的平台复测调度符号链接，真实调度和硬件启用另议。

Recheck both symlinks on a supported host. Keep live collision testing deferred. / 在支持的平台复测两种符号链接，真实访客冲突测试另行安排。

Deferred separately — proposed ADR-030, same-account transfer, application identity, unknown outcomes, quota and retention, snapshot migration, board readiness, evaluator trust, live AI and dispatch. / 另行处理 ADR-030 提案、同账户转交、应用身份、未知结果、额度与留存、快照迁移、实机准备、评价方信任、真实 AI 和派发。

Durable ownership and order history remain deferred. / 持久归属与历史订单另议。

## Resume / 恢复

Follow [memory](README.md) and [batch rules](BATCHES.md). Verify the pinned plan and external mandate before intake. This record alone cannot authorize a launch or merge. / 遵循研发记忆与批次规则。启动前核验锁定计划与外部授权。交接记录本身不能授权启动或合并。

## Next batch / 下一批

- Batch / 批次 · 18
- Agent limit / 子 Agent 上限 · 1
- Milestone / 里程碑 · G3/G6 WP-030/060. Propose one offline test for a truncated archived cancellation reply. / 提议离线测试一条截断的取消归档回执。
- Acceptance / 验收 · Reject the truncated reply and accept the intact control. / 拒绝截断回执，接受完整对照。
- Budget / 预算 · 180 minutes and 18 calls including one demo, independent review, up to two repairs and main CI. / 180 分钟、18 次调用，含一次演示、独立评审、最多两次修复及主线验证。
- Architecture / 架构 · Offline fixture only. Preserve fixed verbs, permissions and both boot targets. / 仅离线模拟，保留固定操作、权限及双架构启动目标。
- Evidence / 证据 · Compare archive validation outcomes for the two inputs. / 对比两份输入的归档验证结果。
- Blockers / 阻塞 · Owner authorization ends at batch 17. New authorization required. / 所有者授权止于第十七批，须重新授权。
- First step / 第一步 · Stop. Only after new authorization verify ownership, exact main and CI. / 停止。重新获授权后方可核对归属、主线精确提交与 CI。
