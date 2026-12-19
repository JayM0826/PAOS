# Integration handover / 集成交接

Date / 日期 · 2026-12-19
Branch / 分支 · `native/paos-32`
Baseline / 基线 · `9ad83633efc41451ccc2ed19a45c77d936c30105`

## Scope / 范围

Batch 32 · Separate the PC session from its front end / 拆分 PC 会话与前端 · #203 · G0/G1/G3/G4/G6 · WP-033B/053A/060/062 · REQ-003/014/091–093 · ADR-032

Restart the UI in the PC guest, retain the service and its query budget. Exercise failures and explicit shutdown. Keep the USB checks. / 在 PC 访客重启前端，保留服务和查询额度，验证异常与显式关机并复测 USB。

## Evidence / 证据

A separate worker owns the boot allowance. Only a verified shutdown handshake ends the PC session. X replaces the front end. Review identified a renderer lifetime race and the child now checks its parent. Windows passed the focused lifecycle, display and probe tests where supported. Linux IPC and a fourth cold boot are required in CI. The separate session summary stays in the job log.

独立服务管理开机额度。仅关机握手结束 PC 会话。按 X 替换前端。评审发现渲染子进程可能残留，已增加父进程核验。本机通过适用的生命周期、画面和探针专项测试。Linux 进程通信及第四次冷启动由 CI 验证，会话摘要单列在作业日志。

Implementation / 实现 `9ad83633ef`. [PR and main results / PR 与主线结果](https://github.com/JayM0826/PAOS/issues/203). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未运行。

[Previous PR / 上批 PR](https://github.com/JayM0826/PAOS/pull/207) · [Final checks / 本批最终核验](https://github.com/JayM0826/PAOS/issues/203)

## Pending and blockers / 遗留与阻塞

Emulator only through batch 35. No device activation, external RPC, signing or release. / 仅仿真至第 35 批。无实机启用、外部 RPC、签名或发行。 RAM only. No persistent or production claims. / 限内存状态，无持久化或生产承诺。

## Resume / 恢复

Read [current priorities](CURRENT.md) and [the plan](UI-31-35.md). Verify revision, PR and CI. Keep BatchRelay and continuous mode off. / 阅读当前优先级和计划，核对版本、PR 和 CI。保持 BatchRelay 与持续模式关闭。

## Next batch / 下一批

- Batch / 批次 · 33
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Boot two independent headless roles / 启动两个独立无屏节点
- Acceptance / 验收 · Measure memory inside Edge and classify on Server using the offline PAOS route. Verify two independent QEMU guests with no panel, font, display or NIC. Reject malformed data. / Edge 采集自身内存，Server 调用 PAOS 离线路由并分级。分别启动无面板、字体、显示及网卡的两台 QEMU，拒绝异常报文。
- Budget / 预算 · One package with independent review, repair and rechecks. / 一个工作包，独立审核、修复及复验。
- Architecture / 架构 · Separate services from replaceable interfaces. Keep the lab offline. / 服务和可替换界面分离，实验断网。
- Evidence / 证据 · Consult issue #203 and verify CI at the merged SHA. / 查看任务单与合并版本 CI。
- Blockers / 阻塞 · Emulator only through batch 35. No device activation, external RPC, signing or release. / 仅仿真至第 35 批。无实机启用、外部 RPC、签名或发行。
- First step / 第一步 · Reconcile Git, issue #204 and previous main checks. / 核对 Git、任务单和前次主线结果。
