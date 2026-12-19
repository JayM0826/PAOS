# Integration handover / 集成交接

Date / 日期 · 2026-12-19
Branch / 分支 · `native/paos-37`
Baseline / 基线 · `cfaebd2073e98fcd5da1ca92090eaecfbab31048`

## Scope / 范围

Batch 37 · Boot a Cortex-M Micro image / 构建并启动 Cortex-M Micro 固件 · #213 · G0/G1/G2/G3/G4/G6 · WP-021/022/033B/053A/060/062 · REQ-005/006/091–093 · ADR-032

Cross-compile an isolated bare-metal status indicator. Boot in QEMU, verify one bounded request, a negative case and a receipt. / 交叉编译独立裸机状态指示器，仿真启动并检查单次请求、拒绝与回执。

## Evidence / 证据

[First Linux run](https://github.com/JayM0826/PAOS/actions/runs/50514781307) passed 26 tests but timed out on UART. Re-arm RX before READY and repeat the emulator run. / 首次 Linux 运行通过 26 项测试，随后串口超时。就绪前重新唤醒接收端并复测。

Windows host tests passed 25 of 26 with one POSIX skip. Local Clang and LLD produced repeatable ARM images with and without the diagnostic strings. Verify both boots and denial paths in Linux CI. / Windows 本地 26 项中 25 项通过，1 项限 POSIX。Clang 和 LLD 重复构建两版 ARM 固件，验证诊断字符串随裁剪移除。两版启动与拒绝路径由 Linux CI 另验。

Implementation / 实现 `cfaebd2073`. [PR and main checks / PR 与主线核验](https://github.com/JayM0826/PAOS/issues/213). 118 CTS + 10 language evaluations remain `not_run`. / 118 项系统 CTS 和 10 项语言评估仍未执行。

[Previous PR / 上批 PR](https://github.com/JayM0826/PAOS/pull/217) · [Tracking / 跟踪](https://github.com/JayM0826/PAOS/issues/213)

## Pending and blockers / 遗留与阻塞

No physical tests, remote authentication or CTS promotion. / 不做实机操作、远端认证或 CTS 升级。 All profiles remain experimental. / 三种运行规格仍在实验阶段。

## Resume / 恢复

Read [current priorities](CURRENT.md) and [the plan](PROFILES-36-40.md). Recheck the exact main revision and CI. Keep continuous mode and BatchRelay dispatch off. / 阅读当前优先级与计划，复核准确主线版本和 CI。持续模式与 BatchRelay 派发保持关闭。

## Next batch / 下一批

- Batch / 批次 · 38
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Unified build and artifact verification / 统一构建入口与产物核验
- Acceptance / 验收 · Build Full and Edge Linux lab images and Micro firmware through a fixed dispatcher. Verify selection, removal, revision and file hashes. Reject substitution. / 通过固定入口构建 Full、Edge Linux 实验镜像和 Micro 固件，核对裁剪、版本及文件摘要，拒绝替换。
- Budget / 预算 · One package plus review and fixes. No extra spending. / 一包加审核修复，不增加开支。
- Architecture / 架构 · Keep profiles, build targets, UI and authority separate. / 区分规格、目标、界面和权限。
- Evidence / 证据 · Verify main and issue #213. / 复核主线与任务 #213。
- Blockers / 阻塞 · No physical tests, remote authentication or CTS promotion. / 不做实机操作、远端认证或 CTS 升级。
- First step / 第一步 · Read issue #214 and confirm the prior evidence. / 阅读下一任务并复核前序证据。
