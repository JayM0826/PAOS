# Integration handover / 集成交接

Date / 日期 · 2026-12-18
Branch / 分支 · `relay/batch-7-b8bafc8103`
Baseline / 基线 · `c7ce9e1266fe34e12c892da67ac1ae8376b91793`

## Scope / 范围

Batch 7 from `b8bafc8` · G1/G6 WP-011/012/060 REQ-009/012/014/023. One separate-account mock boot. Preserve console and recovery. / 第七批新增一次分账户模拟启动，保留串口与恢复路径。

## Evidence / 证据

[Progress](../PROGRESS.md) and [lab](../distribution/README.md) · Windows passed seven console tests before, 34 offline tests after and eight syntax checks. Synthetic logs only. / Windows 修改前七项串口、修改后三十四项离线测试和八项语法检查通过，仅合成日志。

Correction from `9757955` · Connect and EOF share one second. Ordered negative tests verify the exact failure. Windows passed 34 offline tests and eight syntax checks. Six Rust tests and both QEMU boots pending. / 连接与 EOF 共用一秒，负例保持记录顺序并核对具体错误。Windows 通过 34 项离线测试及八项语法检查，六项 Rust 测试与双架构模拟待验。

## Pending and blockers / 遗留与阻塞

Coordinator holds merge for independent review, Linux and both QEMU suites, then checks exact main CI. Deferred separately — proposed ADR-030, same-account transfer, application identity, unknown outcomes, quota and retention, snapshot migration, board readiness, evaluator trust, live AI and dispatch. / 协调方待独立审核、Linux 与双架构模拟通过再合并并复验主线。ADR-030 仍为提案，同账户转交、应用身份、结果不明、额度与留存、快照迁移、实机、评价方信任、真实 AI 和派发均另行处理。

## Resume / 恢复

Follow [memory](README.md) and [batch rules](BATCHES.md). Coordinator substitutes baseline, validates handover and previews batch 8. No launch or merge claimed. / 遵循记忆和批次规则。协调方填入基线后验证交接并预览第八批，未启动或合并。

## Next batch / 下一批

- Batch / 批次 · 8
- Agent limit / 子 Agent 上限 · 1
- Milestone / 里程碑 · G3/G5 WP-053A/033B. Demonstrate offline service withdrawal and pre-send revalidation. / 离线演示服务撤下与发送前复核。
- Acceptance / 验收 · Re-select locally when external processing is denied. Remove a published listing and reject old cursors and stale selections across clients while unrelated services stay visible. / 外部处理被拒时重选本地服务，撤下已发布条目，跨客户端拒绝旧游标和过期选择，保留无关服务可见性。
- Budget / 预算 · One demo and up to three workstreams including independent review and main verification. Reassess after two failed approaches per blocker. / 一个演示，含独立评审和主线复验最多三条工作线，每项阻塞两次尝试失败后复核。
- Architecture / 架构 · Discovery confers no authority. Recheck locally before sending. No dispatch. / 发现不授予权限，发送前本地复核，不派发。
- Evidence / 证据 · Compare sanitized client selections, cursor denials and unaffected listings before and after withdrawal. Verify zero sends. / 对照撤下前后脱敏选择、游标拒绝和未受影响条目，验证零发送。
- Blockers / 阻塞 · None. / 无。
- First step / 第一步 · Verify exact main CI and ownership, then reproduce offline selection and withdrawal across two clients. / 核对主线精确版本 CI 与负责人，再用两个客户端复现离线选择与撤下。
