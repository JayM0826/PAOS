# Integration handover / 集成交接

Date / 日期 · 2026-12-19
Branch / 分支 · `native/paos-33`
Baseline / 基线 · `3543e3a2c32f45b1a55457291c92d46cbe1f2fb4`

## Scope / 范围

Batch 33 · Boot two independent headless roles / 启动两个独立无屏节点 · #204 · G0/G1/G3/G4/G6 · WP-033B/053A/060/062 · REQ-003/014/091–093 · ADR-032

Measure memory inside Edge and classify on Server using the offline PAOS route. Verify two independent QEMU guests with no panel, font, display or NIC. Reject malformed data. / Edge 采集自身内存，Server 调用 PAOS 离线路由并分级。分别启动无面板、字体、显示及网卡的两台 QEMU，拒绝异常报文。

## Evidence / 证据

Two RAM-only guests relay a live Edge sample to a bounded Server route. Review fixed abnormal node exit handling, the virtual memory bound and final serial frame ordering. A combined preview [50501583899](https://github.com/JayM0826/PAOS/actions/runs/50501583899) demonstrated cold boot. Recheck the exact integrated revision. This intermediate Server packages the regular CLI, including an unused HTML export. Batch 35 trims it.

两台内存访客转交 Edge 实时样本，由 Server 执行受限路由。评审修正了异常退出、内存上限与串口末帧时序。组合预检已演示冷启动，正式集成版本须复测。此中间版 Server 使用常规 CLI，含未调用的 HTML 导出，第 35 批裁剪。

Implementation / 实现 `3543e3a2c3`. [PR and main results / PR 与主线结果](https://github.com/JayM0826/PAOS/issues/204). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未运行。

[Previous PR / 上批 PR](https://github.com/JayM0826/PAOS/pull/208) · [Final checks / 本批最终核验](https://github.com/JayM0826/PAOS/issues/204)

## Pending and blockers / 遗留与阻塞

Emulator only through batch 35. No device activation, external RPC, signing or release. / 仅仿真至第 35 批。无实机启用、外部 RPC、签名或发行。 RAM only. No persistent or production claims. / 限内存状态，无持久化或生产承诺。

## Resume / 恢复

Read [current priorities](CURRENT.md) and [the plan](UI-31-35.md). Verify revision, PR and CI. Keep BatchRelay and continuous mode off. / 阅读当前优先级和计划，核对版本、PR 和 CI。保持 BatchRelay 与持续模式关闭。

## Next batch / 下一批

- Batch / 批次 · 34
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Finish a three-guest task with Desktop detached / 三台访客在桌面退出后完成任务
- Acceptance / 验收 · Use S and X in Desktop. Relay only after the panel is gone. Restore the result with R and a new panel PID. Check guest shutdown and evidence replay. / 在桌面按 S 和 X，面板退出后才中继。按 R 用新面板进程恢复原结果，核验关机和证据回放。
- Budget / 预算 · One package with independent review, repair and rechecks. / 一个工作包，独立审核、修复及复验。
- Architecture / 架构 · Separate services from replaceable interfaces. Keep the lab offline. / 服务和可替换界面分离，实验断网。
- Evidence / 证据 · Consult issue #204 and verify CI at the merged SHA. / 查看任务单与合并版本 CI。
- Blockers / 阻塞 · Emulator only through batch 35. No device activation, external RPC, signing or release. / 仅仿真至第 35 批。无实机启用、外部 RPC、签名或发行。
- First step / 第一步 · Reconcile Git, issue #205 and previous main checks. / 核对 Git、任务单和前次主线结果。
