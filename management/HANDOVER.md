# Integration handover / 集成交接

Date / 日期 · 2026-12-19
Branch / 分支 · `native/paos-36`
Baseline / 基线 · `a450add4720a7fe50c2e5f8a5d2fe2142b3cdaa4`

## Scope / 范围

Batch 36 · Profile and build selection / 分离运行规格、硬件和界面 · #212 · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060/062 · REQ-005/006/091–093 · ADR-032

List valid builds, resolve a graphical and a headless target, reject unsupported combinations and removal of required services. / 列出可用构建，解析有屏和无屏组合，拒绝错配与缺失必需服务。

## Evidence / 证据

Windows Python 3.11 passed seven catalog tests including 72 selector combinations. Omitting Micro diagnostics retains the indicator. Removing mandatory authorization is rejected. / Windows Python 3.11 通过七项选择器测试，覆盖 72 种组合。移除 Micro 诊断保留指示器，移除必要授权校验遭拒。

Implementation / 实现 `a450add472`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/212). 118 CTS + 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未执行。

[Previous PR / 上批 PR](https://github.com/JayM0826/PAOS/pull/211) · [Tracking / 跟踪](https://github.com/JayM0826/PAOS/issues/212)

## Pending and blockers / 遗留与阻塞

No physical tests, remote authentication or CTS promotion. / 不做实机操作、远端认证或 CTS 升级。 All profiles remain experimental. / 三种运行规格仍在实验阶段。

## Resume / 恢复

Read [current priorities](CURRENT.md) and [the plan](PROFILES-36-40.md). Recheck the exact main revision and CI. Keep continuous mode and BatchRelay dispatch off. / 阅读当前优先级与计划，复核准确主线版本和 CI。持续模式与 BatchRelay 派发保持关闭。

## Next batch / 下一批

- Batch / 批次 · 37
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Boot a Cortex-M Micro image / 构建并启动 Cortex-M Micro 固件
- Acceptance / 验收 · Cross-compile an isolated bare-metal status indicator. Boot in QEMU, verify one bounded request, a negative case and a receipt. / 交叉编译独立裸机状态指示器，仿真启动并检查单次请求、拒绝与回执。
- Budget / 预算 · One package plus review and fixes. No extra spending. / 一包加审核修复，不增加开支。
- Architecture / 架构 · Keep profiles, build targets, UI and authority separate. / 区分规格、目标、界面和权限。
- Evidence / 证据 · Verify main and issue #212. / 复核主线与任务 #212。
- Blockers / 阻塞 · No physical tests, remote authentication or CTS promotion. / 不做实机操作、远端认证或 CTS 升级。
- First step / 第一步 · Read issue #213 and confirm the prior evidence. / 阅读下一任务并复核前序证据。
