# Integration handover / 集成交接

Date / 日期 · 2026-12-19
Branch / 分支 · `native/paos-34`
Baseline / 基线 · `e8aac85503153efc31069015f620c5481d234d7a`

## Scope / 范围

Batch 34 · Finish a three-guest task with Desktop detached / 三台访客在桌面退出后完成任务 · #205 · G0/G1/G3/G4/G6 · WP-033B/053A/060/062 · REQ-003/014/091–093 · ADR-032

Use S and X in Desktop. Relay only after the panel is gone. Restore the result with R and a new panel PID. Check guest shutdown and evidence replay. / 在桌面按 S 和 X，面板退出后才中继。按 R 用新面板进程恢复原结果，核验关机和证据回放。

## Evidence / 证据

[Preview 50501583899](https://github.com/JayM0826/PAOS/actions/runs/50501583899) showed the controller at PID 137 and a panel change from 138 to 139. The recorded result arrived on the same run between panel exit and restoration. All 12 archived files and four frames were checked independently. Recheck the integrated build. The lab uses an isolated relay. The demonstration deliberately withholds the sample until the panel has exited. The later batch also exercises delivery with the panel left open.

组合预检的控制器 PID 为 137，面板从 138 换到 139，面板退出后收到同一运行的结果。独立核验了 12 个归档文件与四帧画面。集成版本另验。隔离中继为演示刻意等面板退出再启动采样，下一批同时覆盖面板保持打开时交付。

Implementation / 实现 `e8aac85503`. [PR and main results / PR 与主线结果](https://github.com/JayM0826/PAOS/issues/205). All 118 CTS and 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未运行。

[Previous PR / 上批 PR](https://github.com/JayM0826/PAOS/pull/209) · [Final checks / 本批最终核验](https://github.com/JayM0826/PAOS/issues/205)

## Pending and blockers / 遗留与阻塞

Emulator only through batch 35. No device activation, external RPC, signing or release. / 仅仿真至第 35 批。无实机启用、外部 RPC、签名或发行。 RAM only. No persistent or production claims. / 限内存状态，无持久化或生产承诺。

## Resume / 恢复

Read [current priorities](CURRENT.md) and [the plan](UI-31-35.md). Verify revision, PR and CI. Keep BatchRelay and continuous mode off. / 阅读当前优先级和计划，核对版本、PR 和 CI。保持 BatchRelay 与持续模式关闭。

## Next batch / 下一批

- Batch / 批次 · 35
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Verify replacement, failure isolation and handover / 核验替换、故障隔离与交接
- Acceptance / 验收 · Exercise an alternate client and abnormal panel termination. Recheck the three-node task, default PC recovery and evidence on main. Document the local demo. / 验证替换客户端与面板异常退出，主线复验三节点任务、默认 PC 恢复和归档，提供复现教程。
- Budget / 预算 · One package with independent review, repair and rechecks. / 一个工作包，独立审核、修复及复验。
- Architecture / 架构 · Separate services from replaceable interfaces. Keep the lab offline. / 服务和可替换界面分离，实验断网。
- Evidence / 证据 · Consult issue #205 and verify CI at the merged SHA. / 查看任务单与合并版本 CI。
- Blockers / 阻塞 · Emulator only through batch 35. No device activation, external RPC, signing or release. / 仅仿真至第 35 批。无实机启用、外部 RPC、签名或发行。
- First step / 第一步 · Reconcile Git, issue #206 and previous main checks. / 核对 Git、任务单和前次主线结果。
