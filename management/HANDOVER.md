# Integration handover / 集成交接

Date / 日期 · 2026-12-18
Branch / 分支 · `relay/batch-10-fd34c8e84b`
Baseline / 基线 · `ca40486f5daf4542115e14eb1fd5f083ebb48de0`

## Scope / 范围

Batch 10 · `relay/batch-10-fd34c8e84b` · `fd34c8e8` → `ca40486f` · G3/G5 WP-033B/053A · REQ-101–105 · ADR-027/029. Partial Windows host demo of restricted editor patch history. / 第十批在 Windows 主机局部演示编辑器补丁决策历史的受限复核。

Checkpoint budget checked at intake, midpoint and delivery. One writer, no subagents. Within 180 minutes and 18 calls reserve independent re-review, one remaining repair and main CI. Coordinator tracks totals. Cost unknown. / 交接启动、中途、交付核对预算，单人无子代理。180 分钟和 18 次调用内预留独立复审、剩余一次修复及主线验证。协调方跟踪总量，成本未知。

## Evidence / 证据

[Progress / 进度](../PROGRESS.md) · Windows Python 3.11.7 · `python -B -m unittest discover -s tools/service_directory` passed 40 tests including 29 unchanged cases rerun separately and 11 new regressions. `python -B -m tools.service_directory.audit_demo` reproduced both choices. / 在集成版本单独复跑原有 29 项，再含新增 11 项共 40 项通过。演示复现两种选择。

Correction 1 after `380c376c` · Separate reads could hide missing or corrupt evidence for an unselected candidate. Capture and replay now validate the planner's single registry read per operation. Sequential changes to local-v1 reject bad capture or yield UNVERIFIABLE on replay. The temporary loader replacement is limited to this synchronous simulation. / 第一次修复前，分次读取可能漏检未选候选的缺失或损坏证据。现记录和复核均校验规划器当次唯一读取的数据。连续变更 local-v1 时，异常数据导致拒绝记录或复核无法验证。临时替换加载函数仅用于同步模拟。

Both clients selected cloud a-v1-fast (ceiling 6000), then personal domain a-v1-high (9000) when cloud egress closed. After withdrawal all four replays returned MATCH. Current lookup stayed denied before and after replay. Cross-client viewing failed. Changed egress or missing fixture returned UNVERIFIABLE. Zero sends. / 两个客户端均先选云端（上限 6000），禁云端外发后改选个人域（9000）。撤回后四次复核均匹配，复核前后当前查询均被拒，跨客户端不可见。外发限制变化或样本缺失均无法验证，零发送。

VISION, architecture §1 and contract review · Synthetic client checks and pinned inputs establish reproducibility only. No authentication, durable audit, new rights, invocation or billing. Independent boot, removable profiles, identity, grants, revocation, quota, retry and recovery unchanged. / 对照愿景、架构第 1 章及契约，模拟客户端与固定输入仅验证可复现性。无认证、持久审计、新授权、调用或计费。独立启动、可移除硬件配置、身份、授权、撤权、配额、重试与恢复均不变。

## Pending and blockers / 遗留与阻塞

Independent review and exact main CI pending. Linux/Rust, QEMU and physical hardware not run here. 118 CTS and 10 evaluations remain not_run. / 独立评审与主线精确版本 CI 待办，未运行 Linux、Rust、模拟器或实机。118 项系统验收与 10 项评估仍未运行。

Deferred separately — proposed ADR-030, same-account transfer, application identity, unknown outcomes, quota and retention, snapshot migration, board readiness, evaluator trust, live AI and dispatch. / 另行处理 ADR-030 提案、同账户转交、应用身份、未知结果、额度与留存、快照迁移、实机准备、评价方信任、真实 AI 和派发。

Durable ownership and order history remain deferred. / 持久归属与历史订单另议。

## Resume / 恢复

Follow [memory](README.md) and [batch rules](BATCHES.md). Coordinator replaces baseline and validates handover. Proposal only, no launch or merge authority. / 遵循研发记忆与批次规则。协调方替换基线并验证交接。仅提案，无启动或合并授权。

## Next batch / 下一批

- Batch / 批次 · 11
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · G3 WP-033B. Simulate consent and bounded budget holds before sending offline. / 离线模拟同意与发送前有限额度预留。
- Acceptance / 验收 · Duplicate retries share one hold. Reselection invalidates approval. Settle once or retain the hold on unknown outcome. / 重复重试共用一次预留，重选使批准失效，仅结算一次，结果未知则保留预留。
- Budget / 预算 · 180 minutes, 18 calls. Two independent writers, then one joint demo and separate review. Reserve two repairs and main CI. / 180 分钟、18 次调用。两人独立编写后集成一次演示，另行独立评审，预留两次修复与主线验证。
- Architecture / 架构 · Bind synthetic consent to choice and ceiling. No real dispatch or billing. / 模拟同意绑定选择与上限，不实际派发或计费。
- Evidence / 证据 · Compare balances and hold counts across retry, reselection, settlement and unknown outcome. Verify zero sends and zero real charges. / 对照重试、重选、结算及未知结果的余额与预留次数，确认零发送、零实际扣费。
- Blockers / 阻塞 · None. / 无。
- First step / 第一步 · Coordinator checks exact main CI and ownership before tracing an offline approval and hold. / 协调方核对主线精确提交的 CI 与归属，再离线追踪一次批准与预留。
