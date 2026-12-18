# Integration handover / 集成交接

Date / 日期 · 2026-12-18
Branch / 分支 · `relay/batch-12-12b987aa27`
Baseline / 基线 · `c35ca8db38416a3c98c1764585e223f4935b931b`

## Scope / 范围

Batch 12 · `relay/batch-12-12b987aa27` · `fe4dd06c` → `c35ca8db` · G3 WP-033B · REQ-097/099/103–105 · ADR-027/029. Partial Windows host demonstration of restricted offline editor patch history. / 第十二批在 Windows 主机局部演示离线编辑器补丁的受限结算历史。

Checkpoint budget checked at intake, midpoint and delivery. Four modules, peak three workers, one checkpoint writer. Coordinator tracks totals against 180 minutes and 18 calls, reserving independent review, up to two corrections and main CI. Cost unknown. / 交接启动、中途及交付核对预算。四个模块，峰值三个并行开发会话，一名交接记录编写者。协调方按 180 分钟、18 次调用跟踪总量，预留独立评审、最多两次修复与主线验证。成本未知。

After the documentation and media merge #161, the coordinator verified the disjoint changes and carried the same implementation to the new base for fresh tests and review. / 文档与媒体合并 #161 后，协调方核对差异互不重叠，将同一实现迁至新基线，重新测试和评审。

## Evidence / 证据

[Progress / 进度](../PROGRESS.md)

`python -B -m tools.service_directory.settlement_demo` · The base viewer showed the decision and ceiling only. For patch-1 the original client now sees HELD → UNKNOWN → SETTLED(4500). From 12000 fictional micro-USD, available/held stayed 6000/6000 through retry and uncertainty, then 7500/0 through receipt replay. No sends or real charges. / 原视图仅展示决策及上限。原客户端现可查看同一调用从预留、未知到结算 4500 的过程。模拟总额 12000 微美元，重试和未知期间可用与预留保持 6000/6000，结算及回执重放后均为 7500/0。零发送、零实际扣费。

Windows Python 3.11.7 · `python -B -m unittest discover -s tools/placement` passed 30 and `python -B -m unittest discover -s tools/service_directory` passed 64, including 19 new regressions overall. Retry preserved the first record and handle. Reads exposed no receipt and moved no funds. Another client, ledger, invocation, forged handle and changed binding were rejected. Withdrawal preserved review but denied reuse. / 两套测试分别通过 30 和 64 项，共含新增回归 19 项。重试保留首条记录和句柄，读取不显示回执、不改变余额。拒绝其他客户端、账本、调用、伪造句柄及绑定替换。撤回后可复核但不可复用。

VISION, architecture §1, contract and ADR review · Single-process synthetic history grants no authority. Independent boot, removable profiles, identity, grants, revocation, quota, retry and recovery rules remain unchanged. No authentication, persistence, dispatch or payment. / 对照愿景、架构第 1 章、契约与决策记录，单进程模拟历史不授权。独立启动、可移除配置、身份、授权、撤权、额度、重试与恢复规则不变。不涉及认证、持久化、派发或支付。

## Pending and blockers / 遗留与阻塞

Independent review, merge and exact main CI pending with the coordinator. QEMU and physical hardware untested. No gate advanced. All 118 CTS and 10 language evaluations remain `not_run`. / 独立评审、合并及主线精确提交验证待协调方处理。未测模拟器及实机，未推进门槛，118 项系统验收和 10 项语言评估仍未运行。

Deferred separately — proposed ADR-030, same-account transfer, application identity, unknown outcomes, quota and retention, snapshot migration, board readiness, evaluator trust, live AI and dispatch. / 另行处理 ADR-030 提案、同账户转交、应用身份、未知结果、额度与留存、快照迁移、实机准备、评价方信任、真实 AI 和派发。

Durable ownership and order history remain deferred. / 持久归属与历史订单另议。

The owner renewed the mandate for batches 12–14 only. Each batch requires its own fresh intake, independent review, exact merge and main CI. Stop after 14. The local plan and owner instruction govern execution. This record grants no rights. / 项目所有者本次仅授权第十二至十四批。每批重新接收任务、独立评审并核验合并结果和主线 CI，第十四批结束后停止。执行依据为本地计划和所有者指令，本文不授予权限。

## Resume / 恢复

Follow [memory](README.md) and [batch rules](BATCHES.md). Verify the pinned plan and external mandate before intake. This record alone cannot authorize a launch or merge. / 遵循研发记忆与批次规则。启动前核验锁定计划与外部授权。交接记录本身不能授权启动或合并。

## Next batch / 下一批

- Batch / 批次 · 13
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · G3/G6 WP-030/060. Resume a fixed local two-step plan across two QEMU console boots on one ext4 disk. / 同一 ext4 磁盘跨两次 QEMU 控制台启动恢复本地固定两步计划。
- Acceptance / 验收 · A missing grant stops step 2. Resume never charges step 1 twice. / 缺少授权时停止第二步，恢复时第一步不重复扣费。
- Budget / 预算 · 180 minutes and 18 calls including one demo, independent review, up to two repairs and main CI. / 180 分钟、18 次调用，含一次演示、独立评审、最多两次修复及主线验证。
- Architecture / 架构 · Fixed unprivileged verbs only. Preserve earlier labs and both architectures. No general shell or external effects. / 仅用固定非特权操作，保留既有实验与两种架构，不开放通用命令行或外部副作用。
- Evidence / 证据 · Compare grant denial, step state and charges across boots on x86_64 and aarch64 in CI. / 在 CI 中对照两种架构跨启动的授权拒绝、步骤状态与扣费。
- Blockers / 阻塞 · None. / 无。
- First step / 第一步 · Verify ownership and exact main CI, then inspect existing ext4 recovery tests. / 核对归属和主线精确提交的 CI，再检查现有 ext4 恢复测试。
