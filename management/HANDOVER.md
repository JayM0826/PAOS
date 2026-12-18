# Integration handover / 集成交接

Date / 日期 · 2026-12-18
Branch / 分支 · `relay/batch-13-fbafff793a`
Baseline / 基线 · `59badf4568d7f8b0e283c5cacacdb7e4219cd545`

## Scope / 范围

Batch 13 · `relay/batch-13-fbafff793a` · `fbafff79` → `59badf45` · G3/G6 WP-030/060 · REQ-010/014/034/038 · ADR-021/028. Partial Windows host demo of fixed plan recovery across two console boots on one ext4 disk. / 第十三批在 Windows 主机模拟同一 ext4 磁盘跨两次控制台启动恢复固定计划，局部完成。

Checkpoint budget reviewed at intake, midpoint and delivery. One writer, eight-agent cap. Coordinator tracks 180 minutes and 18 calls including one demo, independent review, up to two repairs and main CI. Cost unknown. / 交接启动、中途和交付核对预算。一人编写，并发上限八个。协调方跟踪 180 分钟、18 次调用，含一次演示、独立评审、最多两次修复与主线验证。成本未知。

## Evidence / 证据

[Progress / 进度](../PROGRESS.md)

Host demo / 主机演示 · `python -B -m unittest discover -s distribution/qemu -p test_console.py -k test_both_targets`

Correction 1 · At `98c16e10`, six audit records still allowed grant:second and resume-plan in the guest fixture. Resume now requires one run and five audit records before granting. Extra audits, runs, charges or revocations stop after plan-status and status. / 第一次修复前，模拟访客在六条审计记录下仍补授权并续跑。现补授权前须有一次运行和五条审计记录。审计、运行、扣次或撤权计数异常时仅读取两项状态即停止。

The base allowlist rejected `plan`. Synthetic x86_64 and aarch64 logs now show step 2 stopped with PERMISSION_DENIED. Only grant:second is added on resume. Step 1 replays its receipt and step 2 completes. Confirmed steps go 0→1→2, plan.db calls and completed invocations 1→2, pilot calls stay at 1. / 基线拒绝 plan。双架构模拟日志显示第二步缺授权而停止。恢复时仅补第二步授权，第一步重放原回执，第二步完成。确认步数 0→1→2，独立计划库调用消耗和完成数均为 1→2，原型库消耗保持 1。

`python -B -m unittest discover -s distribution/qemu` passed 42/42 offline, including regressions covering extra arguments, repeats, revoked state, forged receipts and double charging. / 离线通过 42 项，回归测试覆盖多余参数、重复命令、已撤权状态、伪造回执和重复扣次。

VISION, architecture §1, contract and ADR review · Fixed local fixture under UID 65534, once per session. No changes to independent boot, removable profiles, identity, grants, revocation, quota, retry or recovery rules. No general shell, external dispatch or payment. / 对照愿景、架构第 1 章、契约与决策记录，固定本地模拟以 UID 65534 每会话执行一次。独立启动、可移除配置、身份、授权、撤权、配额、重试与恢复规则不变。无通用命令行、外部派发或支付。

## Pending and blockers / 遗留与阻塞

Independent review, merge and exact main CI pending. Live Rust/BusyBox and ext4 recovery on x86_64 and aarch64 QEMU await CI. Physical hardware untested. No gate advanced. All 118 CTS and 10 language evaluations remain `not_run`. / 独立评审、合并及主线精确提交验证待办。双架构 QEMU 下真实 Rust、BusyBox 和 ext4 恢复待 CI 验证。实机未测，门槛未推进，118 项系统验收与 10 项语言评估仍未运行。

Deferred separately — proposed ADR-030, same-account transfer, application identity, unknown outcomes, quota and retention, snapshot migration, board readiness, evaluator trust, live AI and dispatch. / 另行处理 ADR-030 提案、同账户转交、应用身份、未知结果、额度与留存、快照迁移、实机准备、评价方信任、真实 AI 和派发。

Durable ownership and order history remain deferred. / 持久归属与历史订单另议。

The owner renewed the mandate for batches 12–14 only. Each batch requires its own fresh intake, independent review, exact merge and main CI. Stop after 14. The local plan and owner instruction govern execution. This record grants no rights. / 项目所有者本次仅授权第十二至十四批。每批重新接收任务、独立评审并核验合并结果和主线 CI，第十四批结束后停止。执行依据为本地计划和所有者指令，本文不授予权限。

## Resume / 恢复

Follow [memory](README.md) and [batch rules](BATCHES.md). Verify the pinned plan and external mandate before intake. This record alone cannot authorize a launch or merge. / 遵循研发记忆与批次规则。启动前核验锁定计划与外部授权。交接记录本身不能授权启动或合并。

## Next batch / 下一批

- Batch / 批次 · 14
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · G4/G6 WP-042/060. Compare read-only snapshots of the same partial and completed plan across boots. / 跨启动只读对比同一计划部分完成和全部完成的快照。
- Acceptance / 验收 · Accept partial to complete and reject reverse order without changing active state. / 接受从部分到完成的对比，拒绝逆序，活动状态不变。
- Budget / 预算 · 180 minutes and 18 calls including one demo, independent review, up to two repairs and main CI. / 180 分钟、18 次调用，含一次演示、独立评审、最多两次修复及主线验证。
- Architecture / 架构 · Fixed unprivileged verbs only. Preserve earlier labs and both architectures. No general shell or external effects. / 仅用固定非特权操作，保留既有实验与两种架构，不开放通用命令行或外部副作用。
- Evidence / 证据 · Check both orders and unchanged active state on x86_64 and aarch64 in CI. / 在双架构 CI 核对正反顺序及活动状态不变。
- Blockers / 阻塞 · None. / 无。
- First step / 第一步 · Verify ownership and exact main CI, then inspect snapshot and console tests. / 核对归属与主线精确提交 CI，再检查快照及控制台测试。
