# Integration handover / 集成交接

Date / 日期 · 2026-12-18
Branch / 分支 · `relay/batch-14-89c5d59c97`
Baseline / 基线 · `39f546bfb5b11721be6e26a63aeee488c23f08e2`

## Scope / 范围

Batch 14 · `relay/batch-14-89c5d59c97` · `89c5d59c` → `39f546bf` · G4/G6 WP-042/060 · REQ-018/034/045 · ADR-021/028. Partial Windows host demonstration of snapshot continuity across two console boots. / 第十四批在 Windows 主机模拟跨两次控制台启动的快照连续性，局部完成。

Checkpoint budget reviewed at intake, midpoint and delivery. One writer, eight-agent cap. Coordinator tracks 180 minutes and 18 calls including one demo, independent review, up to two repairs and main CI. Both repairs used. Cost unknown. / 交接启动、中途和交付核对预算。一人编写，并发上限八个。协调方跟踪 180 分钟、18 次调用，含一次演示、独立评审、最多两次修复与主线验证。两次修复已用完，成本未知。

## Evidence / 证据

[Progress / 进度](../PROGRESS.md)

Host demo / 主机演示 · `python -B -m unittest discover -s distribution/qemu -p test_console.py -k test_both_targets`

Correction 1 · With valid plan progress but only four audit records, the guest fixture at `6a1ce32b` left `complete.sqlite` behind. Before export, `snapshot-info` must now report the expected formats, integrity, watermark 5 and matching totals. Missing final or interior records and a wrong watermark stop the fixture without a complete export or success frame. / 第一次修复前，计划进度正常但仅四条审计记录时，模拟访客仍留下完成快照。现导出前核对格式、完整性、水位 5 和统计值。缺末条、中间记录或水位错误时均停止，不生成完成快照或成功帧。

Correction 2 · At `9f1ed401`, changing one audit outcome left SQLite integrity intact and count and maximum row ID at 5, yet the guest fixture created `complete.sqlite`. Boot one now saves SHA-256 in a fixed file with umask 077 and no overwrite. On resume a mismatch or missing digest stops export and suppresses snap success. This assumes a trusted local disk. Replacing both files defeats the check. / 第二次修复前，改动一条审计结果后 SQLite 完整性检查通过，条数和最大行号仍为 5，模拟访客却生成了完成快照。现首次启动以 umask 077 在固定位置保存 SHA-256 摘要，禁止覆盖。恢复时摘要不符或缺失均停止导出且不返回成功帧。依赖可信本地磁盘，无法防止两个文件同时被替换。

Base source inspection showed `snap` fell through to rejection. Synthetic x86_64 and aarch64 records now require one snapshot after each plan step. The second boot rereads the partial plan. Partial → complete passes (audit 5→9), reverse fails (9→5). Active plan status matches before and after each export and comparison sequence. / 基线源码中 snap 默认被拒。双架构模拟记录要求每次启动执行 plan 后取一次快照。第二次重读部分计划，部分到完成通过（审计 5→9），逆序拒绝（9→5），每轮快照操作前后活动计划状态一致。

`python -B -m unittest discover -s distribution/qemu -p test_guest_snap.py` passed all 11 guest fixtures. / 访客模拟测试 11 项全部通过。

Host demo passed (1). `python -B -m unittest discover -s distribution/qemu -p test_console.py -k test_snapshot_exchange_and_tampering` passed (1), rejecting missing frames and changed audit totals. `python -B -m unittest discover -s distribution/qemu -p "test_*evidence.py"` passed (8). / 主机演示通过 1 项，篡改回归通过 1 项，拒绝缺帧和审计总数变化，证据测试通过 8 项。

VISION, architecture §1, contract and ADR review · UID 65534 exports plan.db to distinct fixed files and compares read-only. No restore, snapshot execution, new authority, shell access or external effects. Independent boot, removable profiles, identity, grants, revocation, quota, retry and recovery rules unchanged. / 对照愿景、架构第 1 章、契约与决策记录，UID 65534 将计划库导出至不同固定文件并只读比较。不恢复或执行快照，不新增权限、命令行入口或外部副作用。独立启动、可移除配置、身份、授权、撤权、配额、重试及恢复规则不变。

## Pending and blockers / 遗留与阻塞

Independent re-review, merge and exact main CI pending. Live Rust/BusyBox and ext4 snapshot comparisons on x86_64 and aarch64 QEMU await CI. Physical hardware untested. No gate advanced. All 118 CTS and 10 language evaluations remain `not_run`. / 独立复审、合并及主线精确提交验证待办。双架构 QEMU 下真实 Rust、BusyBox 和 ext4 快照比较待 CI 验证。实机未测，门槛未推进，118 项系统验收与 10 项语言评估仍未运行。

Deferred separately — proposed ADR-030, same-account transfer, application identity, unknown outcomes, quota and retention, snapshot migration, board readiness, evaluator trust, live AI and dispatch. / 另行处理 ADR-030 提案、同账户转交、应用身份、未知结果、额度与留存、快照迁移、实机准备、评价方信任、真实 AI 和派发。

Durable ownership and order history remain deferred. / 持久归属与历史订单另议。

The owner renewed the mandate for batches 12–14 only. Each batch requires its own fresh intake, independent review, exact merge and main CI. Stop after 14. The local plan and owner instruction govern execution. This record grants no rights. / 项目所有者本次仅授权第十二至十四批。每批重新接收任务、独立评审并核验合并结果和主线 CI，第十四批结束后停止。执行依据为本地计划和所有者指令，本文不授予权限。

## Resume / 恢复

Follow [memory](README.md) and [batch rules](BATCHES.md). Verify the pinned plan and external mandate before intake. This record alone cannot authorize a launch or merge. / 遵循研发记忆与批次规则。启动前核验锁定计划与外部授权。交接记录本身不能授权启动或合并。

## Next batch / 下一批

- Batch / 批次 · 15
- Agent limit / 子 Agent 上限 · 1
- Milestone / 里程碑 · G4/G6 WP-042/060. Add an offline guest regression for an occupied completion path on resume. / 增加恢复时完成快照路径已占用的离线回归测试。
- Acceptance / 验收 · Prepopulate complete.sqlite. Require unchanged bytes, no export and no snap success frame. / 预置完成快照，核对原字节不变、无导出且无快照成功帧。
- Budget / 预算 · Proposed 180 minutes and 18 calls including one demo, independent review, up to two repairs and main CI. / 建议 180 分钟、18 次调用，含一次演示、独立评审、最多两次修复及主线验证。
- Architecture / 架构 · Offline fixture only. Preserve fixed verbs, permissions and both boot targets. / 仅离线模拟，保留固定操作、权限及双架构启动目标。
- Evidence / 证据 · Compare valid and failed resume call sequences and retained files. / 对比正常和失败恢复的调用顺序与留存文件。
- Blockers / 阻塞 · New owner authorization required after batch 14. / 第十四批后须所有者重新授权。
- First step / 第一步 · After authorization verify ownership and exact main CI, then inspect guest snapshot fixtures. / 获授权后核对归属及主线精确提交 CI，再检查访客快照模拟测试。
