# Integration handover / 集成交接

Date / 日期 · 2026-12-18
Branch / 分支 · `codex/paos-plan-12-14`
Baseline / 基线 · `d7889f8fa906212729c70f5770afcba2a2898bca`

## Scope / 范围

Batch 11 · `relay/batch-11-b5161d0bfc` · `b5161d0b` → `70bee688` · G3 WP-033B · REQ-097/099/102–104 · ADR-027 and ADR-029 §6. Partial Windows host demo of synthetic editor patch consent and budget holds. / 第十一批在 Windows 主机局部演示编辑器补丁的模拟同意与额度预留。

Checkpoint budget checked at intake, midpoint and delivery. One writer, no subagents. Coordinator tracks totals against 180 minutes and 18 calls, reserving independent review, up to two corrections and main CI. Cost unknown. / 交接启动、中途及交付核对预算。单人无子代理，协调方按 180 分钟、18 次调用跟踪总量，预留独立评审、最多两次修复与主线验证。成本未知。

## Evidence / 证据

[Progress / 进度](../PROGRESS.md) · Windows Python 3.11.7 · On the integrated revision, `python -B -m unittest tools.placement.test_placement tools.service_directory.test_selection` passed 28 unchanged cases. `python -B -m unittest discover -s tools/placement` passed 24 and `python -B -m unittest discover -s tools/service_directory` passed 51. Total 75 including 16 new regressions. / 集成版本复跑原有 28 项通过，两套测试分别通过 24 和 51 项，共 75 项，含新增回归 16 项。

`python -B -m tools.service_directory.preflight_demo` · Available/held in micro-USD went from 12000/0 to 6000/6000 under concurrent cloud holds and stayed there on retry. Unknown blocked retry and retained the hold. Settlement of 4500 released 1500. Receipt replay left 7500/0. / 可用与预留从 12000/0 变为 6000/6000，并发与重试仅预留一次。结果未知时拒绝重试并保留额度。结算 4500 释放 1500，重放回执仍为 7500/0。

Fresh directory and placement checks rejected the old cloud approval after peer reselection. Fresh approval failed at 8999 and held 9000 at 9000. Expiry and withdrawal left zero held. Invocation stayed denied. Zero sends or real charges. / 重新查询目录与调度后，改选个人域使原云端批准失效。重新批准后额度 8999 不足，9000 可足额预留。到期或撤回均无预留，调用仍被拒，零发送、零实际扣费。

VISION, architecture §1 and contract review · Separate synthetic use and spend consent grants no rights. Only ledger updates are atomic in memory. No authentication, durable intent, production settlement or exactly-once guarantee. Independent boot, removable profiles, identity, grants, revocation and production quota, retry and recovery remain unchanged. No gate advanced. / 对照愿景、架构第 1 章及契约，模拟使用与支出同意分开且不授权。仅账本更新在内存中原子执行，无认证、持久意图、生产结算或恰好一次保证。独立启动、可移除配置、身份、授权、撤权和生产配额、重试与恢复不变，未推进门槛。

## Pending and blockers / 遗留与阻塞

Batch 11 · [PR #158](https://github.com/JayM0826/PAOS/pull/158) merged after independent AI review. [Main CI](https://github.com/JayM0826/PAOS/actions/runs/50248718860) passed six jobs at `d7889f8`. No new boot or board result. All 118 CTS and 10 language evaluations remain not_run. / 第十一批经独立 AI 评审后合并，主线该提交六项作业通过。未新增启动或实机结论，118 项系统验收与 10 项语言评估仍未运行。

Deferred separately — proposed ADR-030, same-account transfer, application identity, unknown outcomes, quota and retention, snapshot migration, board readiness, evaluator trust, live AI and dispatch. / 另行处理 ADR-030 提案、同账户转交、应用身份、未知结果、额度与留存、快照迁移、实机准备、评价方信任、真实 AI 和派发。

Durable ownership and order history remain deferred. / 持久归属与历史订单另议。

The owner renewed the mandate for batches 12–14 only. Each batch requires its own fresh intake, independent review, exact merge and main CI. Stop after 14. The local plan and owner instruction govern execution. This record grants no rights. / 项目所有者本次仅授权第十二至十四批。每批重新接收任务、独立评审并核验合并结果和主线 CI，第十四批结束后停止。执行依据为本地计划和所有者指令，本文不授予权限。

## Resume / 恢复

Follow [memory](README.md) and [batch rules](BATCHES.md). Verify the pinned plan and external mandate before intake. This record alone cannot authorize a launch or merge. / 遵循研发记忆与批次规则。启动前核验锁定计划与外部授权。交接记录本身不能授权启动或合并。

## Next batch / 下一批

- Batch / 批次 · 12
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · G3 WP-033B. Show hold and settlement status in restricted offline decision history. / 在受限离线决策历史中展示预留与结算状态。
- Acceptance / 验收 · Show unknown then settled for one invocation. Reject cross-client reads and mismatched bindings. Replay cannot alter balances. / 同一调用先显示未知再显示已结算。拒绝跨客户端读取和绑定不符，重放不得改变余额。
- Budget / 预算 · 180 minutes and 18 calls including one demo, independent review, up to two repairs and main CI. / 180 分钟、18 次调用，含一次演示、独立评审、最多两次修复及主线验证。
- Architecture / 架构 · REQ-103/104. Read-only synthetic history confers no rights. No persistence or dispatch. / 只读模拟历史不授予权限，不持久化或派发。
- Evidence / 证据 · Compare restricted views and balances before and after receipt replay. Check zero sends. / 对照重放回执前后的受限视图与余额，验证零发送。
- Blockers / 阻塞 · None. / 无。
- First step / 第一步 · Check ownership and exact main CI, then trace the hold to the original decision. / 核对归属与主线精确提交的 CI，再核对预留与原始决策的关联。
