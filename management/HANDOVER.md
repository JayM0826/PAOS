# Integration handover / 集成交接

Date / 日期 · 2026-12-18
Branch / 分支 · `relay/batch-8-75d4a43b38`
Baseline / 基线 · `772f4f523b7c5f80ac8fe268016c1815ab75270c`

## Scope / 范围

Batch 8 candidate from `75d4a43` · G3/G5 WP-053A/033B · REQ-009/033/034/101/102 · ADR-027 SD-01/06 and ADR-029. Partial offline demonstration only. / 第八批候选，仅离线演示部分行为。

Intake, midpoint and delivery within 180 minutes. One writer and demo. Review and main CI reserved for coordinator. Cost unknown. / 启动、中途和交付均在 180 分钟内，单人写入，一次演示，预留协调方评审和主线验证。费用未知。

## Evidence / 证据

[Progress / 进度](../PROGRESS.md) · Windows host · `python -B -m unittest discover -s tools/service_directory` passed 18 before (no withdrawal), 22 after. Repeat with `-s tools/placement` for 19 passes. / Windows 主机修改前无撤回接口，目录测试由 18 增至 22 项，调度 19 项均通过。

Run `python -B -m tools.service_directory`. Both clients select cloud, then a personal-domain peer after cloud denial. Blocking both yields `NO_MATCH` for patch because local coding scores 90 against 100 required. Standalone suggest case 3 selects local under the same egress restrictions. It has no directory binding. / 两个客户端先选云端，禁云后本地重选个人域设备。禁止全部外发时，本机编码评分 90 未达补丁要求 100，无匹配。独立建议用例 3 在同样限制下选本机，无目录映射。

After withdrawal both old cursors and both pre-send reviews fail. Only the reader remains visible. Invocation checks deny both clients even before withdrawal. Zero sends by construction, no transport. / 撤回后双方旧游标和发送前复核均被拒，仅阅读器仍可见。撤回前双方也无调用权。无传输路径，零发送。

## Pending and blockers / 遗留与阻塞

Independent review and exact main CI pending. Linux/Rust, QEMU and physical hardware not run here. 118 CTS and 10 evaluations remain not_run. / 独立评审与主线精确版本 CI 待办，未运行 Linux、Rust、模拟器或实机。118 项系统验收与 10 项评估仍未运行。

Deferred separately — proposed ADR-030, same-account transfer, application identity, unknown outcomes, quota and retention, snapshot migration, board readiness, evaluator trust, live AI and dispatch. / 另行处理 ADR-030 提案、同账户转交、应用身份、未知结果、额度与留存、快照迁移、实机准备、评价方信任、真实 AI 和派发。

Only the independent harness publisher role may withdraw `dir:offline / listing:editor / 1` once per instance. Forged roles, wrong keys and boolean revisions preserve pages. Submission checks cannot restore rows. Client revocation remains independent. No durable ownership or historical order handling. / 每个实例仅允许测试环境独立提供的发布者角色撤下一次指定条目。伪造角色、错误键和布尔版本不改变分页。声明检查不能恢复条目，客户端独立撤权。未实现持久归属或历史订单处理。

## Resume / 恢复

Follow [memory](README.md) and [batch rules](BATCHES.md). Coordinator replaces baseline and validates handover. Proposal only, no launch or merge authority. / 遵循研发记忆与批次规则。协调方替换基线并验证交接。仅提案，无启动或合并授权。

## Next batch / 下一批

- Batch / 批次 · 9
- Agent limit / 子 Agent 上限 · 1
- Milestone / 里程碑 · G3/G5 WP-053A/033B. Exercise withdrawal at rating expiry. / 演示评级到期时撤回服务。
- Acceptance / 验收 · Compare two clients at seconds 59 and 60. Reject rewind and retain reader visibility. / 对比第 59 和 60 秒两个客户端的结果，拒绝时钟回退并保留阅读器可见性。
- Budget / 预算 · One demo and up to three workstreams including independent review and main verification. Reassess after two failed approaches per blocker. / 一个演示，含独立评审和主线复验最多三条工作线，每项阻塞两次尝试失败后复核。
- Architecture / 架构 · Discovery confers no authority. Recheck locally before sending. No dispatch. / 发现不授予权限，发送前本地复核，不派发。
- Evidence / 证据 · Compare sanitized client selections, cursor denials and unaffected listings before and after withdrawal. Verify zero sends. / 对照撤下前后脱敏选择、游标拒绝和未受影响条目，验证零发送。
- Blockers / 阻塞 · None. / 无。
- First step / 第一步 · Verify exact main CI and ownership, then reproduce offline selection and withdrawal across two clients. / 核对主线精确版本 CI 与负责人，再用两个客户端复现离线选择与撤下。
