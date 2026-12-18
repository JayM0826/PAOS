# Integration handover / 集成交接

Date / 日期 · 2026-12-18
Branch / 分支 · `relay/batch-9-3cddaccebd`
Baseline / 基线 · `f8585f69b01d0785f669051b43af4bee96132f5e`

## Scope / 范围

Batch 9 · `relay/batch-9-3cddaccebd` · `3cddacce` → `f8585f69` · G3/G5 WP-053A/033B · REQ-009/033/034/101/102 · ADR-027 SD-01/06, ADR-029. Partial Windows host demo of rating expiry and publisher withdrawal. / 第九批在 Windows 主机局部演示评级到期与发布者撤回。

Checked at intake, midpoint and delivery. One writer, one demo, no subagents. Limits of 180 minutes and 18 calls include independent review, up to two repairs and main CI. Coordinator tracks totals. Tokens and cost unknown. / 启动、中途与交付核对预算，单人一次演示，未启子代理。180 分钟及 18 次调用内预留独立评审、最多两次修复和主线验证。总量由协调方跟踪，词元与成本未知。

## Evidence / 证据

[Progress / 进度](../PROGRESS.md) · Windows Python 3.11.7 · `python -B -m unittest discover -s tools/service_directory` passed 29 tests. `python -B -m tools.service_directory` reproduced the `expiry` scenario. / 目录测试 29 项通过，演示复现到期场景。

Both clients shared one review. At +59 both paths returned SELECTED. At +60 required selection returned NO_MATCH and optional comparison returned NO_MODEL while the editor remained visible. Withdrawal that same second denied old cursors, both rechecks, description, invocation checks and mapping. Only the reader remained. Zero sends. / 双客户端共用一次评审，第 59 秒两路均选中，第 60 秒必选无匹配、可选无模型，编辑器仍可见。同秒撤回后旧游标、两路复核、详情、调用检查与映射均被拒，仅阅读器可见，零发送。

At `3cddacce`, selection at +60 returned NO_MATCH but directory description at +59 still succeeded. Now each review shares its clock with its directory. Client and publisher rewind fail. Invalid future withdrawals preserve time and pages. Omitted time follows the review clock and standalone directories retain snapshot behavior. / 基线第 60 秒无匹配后仍能回退到第 59 秒查详情。现每次评审与其目录共享独立时钟，拒绝客户端和发布者回退。无效未来撤回不改变时间或分页。省略时间沿用评审时钟，独立目录保留快照行为。

## Pending and blockers / 遗留与阻塞

Independent review and exact main CI pending. Linux/Rust, QEMU and physical hardware not run here. 118 CTS and 10 evaluations remain not_run. / 独立评审与主线精确版本 CI 待办，未运行 Linux、Rust、模拟器或实机。118 项系统验收与 10 项评估仍未运行。

Deferred separately — proposed ADR-030, same-account transfer, application identity, unknown outcomes, quota and retention, snapshot migration, board readiness, evaluator trust, live AI and dispatch. / 另行处理 ADR-030 提案、同账户转交、应用身份、未知结果、额度与留存、快照迁移、实机准备、评价方信任、真实 AI 和派发。

Only the independent harness publisher role may withdraw `dir:offline / listing:editor / 1` once per instance. Forged roles, wrong keys and boolean revisions preserve pages. Submission checks cannot restore rows. Client revocation remains independent. No durable ownership or historical order handling. / 每个实例仅允许测试环境独立提供的发布者角色撤下一次指定条目。伪造角色、错误键和布尔版本不改变分页。声明检查不能恢复条目，客户端独立撤权。未实现持久归属或历史订单处理。

## Resume / 恢复

Follow [memory](README.md) and [batch rules](BATCHES.md). Coordinator replaces baseline and validates handover. Proposal only, no launch or merge authority. / 遵循研发记忆与批次规则。协调方替换基线并验证交接。仅提案，无启动或合并授权。

## Next batch / 下一批

- Batch / 批次 · 10
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · G3/G5 WP-033B/053A. Review restricted decision history offline. / 离线复核受限决策历史。
- Acceptance / 验收 · Reproduce original fast and fallback choices from synthetic snapshots. Deny mismatched viewers and flag changed or missing inputs. / 从合成快照复现原快速选择与回退选择，拒绝身份不符的查看者，标记变更或缺失的输入。
- Budget / 预算 · 180 minutes, 18 calls. Two independent writers, then one joint demo and separate review. Reserve two repairs and main CI. / 180 分钟、18 次调用。两人独立编写后集成一次演示，另行独立评审，预留两次修复与主线验证。
- Architecture / 架构 · Restrict history by viewer. Past decisions confer no current permission. No dispatch. / 按查看者限制历史访问，历史决策不授予当前权限，不派发。
- Evidence / 证据 · Compare sanitized original and replayed choices, viewer denials and input warnings. Verify zero sends. / 对照脱敏原选择与复现结果、越权拒绝与输入警告，验证零发送。
- Blockers / 阻塞 · None. / 无。
- First step / 第一步 · Coordinator verifies exact main CI and ownership before reproducing both choices offline. / 协调方核验主线精确版本 CI 和归属后，离线复现两种选择。
