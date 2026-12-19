# Integration handover / 集成交接

Date / 日期 · 2026-12-19
Branch / 分支 · `native/paos-31`
Baseline / 基线 · `95d73cf3b84b4c2f5b66bad08795c81be383174c`

## Scope / 范围

Batch 31 · Make the six UI independence rules testable / 确立六条界面解耦规范 · #202 · G0/G1/G3/G4/G6 · WP-033B/053A/060/062 · REQ-003/014/091–093 · ADR-032

Compare the two architecture texts and ADR-032. Require failure tests, replaceable front ends and real headless builds without changing CTS status. / 核对两版架构与 ADR-032，明确可替换前端、无屏构建和故障反例，保留 CTS 原状态。

## Evidence / 证据

The two architecture editions and ADR-032 now distinguish a renderer fallback, a closed desktop, a service restart and a headless image. The specification, layout, pilot, bilingual and handover checks passed on the architecture change. Runtime verification follows in 32–35.

两版规范和 ADR-032 分列渲染回退、桌面退出、服务重启与无屏镜像。架构改动已通过规范、布局、原型、双语和交接检查。运行验收分配给第 32–35 批。

Implementation / 实现 `95d73cf3b8`. [PR and main results / PR 与主线结果](https://github.com/JayM0826/PAOS/issues/202). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未运行。

[Previous PR / 上批 PR](https://github.com/JayM0826/PAOS/pull/201) · [Final checks / 本批最终核验](https://github.com/JayM0826/PAOS/issues/202)

## Pending and blockers / 遗留与阻塞

Emulator only through batch 35. No device activation, external RPC, signing or release. / 仅仿真至第 35 批。无实机启用、外部 RPC、签名或发行。 RAM only. No persistent or production claims. / 限内存状态，无持久化或生产承诺。

## Resume / 恢复

Read [current priorities](CURRENT.md) and [the plan](UI-31-35.md). Verify revision, PR and CI. Keep BatchRelay and continuous mode off. / 阅读当前优先级和计划，核对版本、PR 和 CI。保持 BatchRelay 与持续模式关闭。

## Next batch / 下一批

- Batch / 批次 · 32
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Separate the PC session from its front end / 拆分 PC 会话与前端
- Acceptance / 验收 · Restart the UI in the PC guest, retain the service and its query budget. Exercise failures and explicit shutdown. Keep the USB checks. / 在 PC 访客重启前端，保留服务和查询额度，验证异常与显式关机并复测 USB。
- Budget / 预算 · One package with independent review, repair and rechecks. / 一个工作包，独立审核、修复及复验。
- Architecture / 架构 · Separate services from replaceable interfaces. Keep the lab offline. / 服务和可替换界面分离，实验断网。
- Evidence / 证据 · Consult issue #202 and verify CI at the merged SHA. / 查看任务单与合并版本 CI。
- Blockers / 阻塞 · Emulator only through batch 35. No device activation, external RPC, signing or release. / 仅仿真至第 35 批。无实机启用、外部 RPC、签名或发行。
- First step / 第一步 · Reconcile Git, issue #203 and previous main checks. / 核对 Git、任务单和前次主线结果。
