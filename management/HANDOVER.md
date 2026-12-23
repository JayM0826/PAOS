# Integration handover / 集成交接

Date / 日期 · 2026-12-23
Branch / 分支 · `native/experience-111-120`
Baseline / 基线 · `4a019e9de696e363561ea6394fd88331425ddd15`

## Scope / 范围

[Eight workstreams / 八条线](WORKSTREAMS.md) · [111–150](ROAD-111-150.md) · [ADR-047](../spec/adr/ADR-047-workspace.md) · [#313](https://github.com/JayM0826/PAOS/issues/313). Local coordination through 120, maximum eight workers. No continuous mode or BatchRelay. / 本地协调至第 120 批，并行不超过八项，持续模式和 BatchRelay 关闭。

## Evidence / 证据

[Measured results / 实测](../PROGRESS.md) · [Run / 复验](../distribution/unified/INTERACTIVE.md) · Full, Edge and Micro on QEMU. Guest revision `eca630b21ed7227812e4f003629bfb300fb5f572` passed smoke, showcase and a Tk session with automated input. Later host preview, CI and documentation changes are separate. / 三规格仿真完成冒烟、脚本演示和 Tk 自动输入联验。后续预览、CI 及文档改动分列。

## Pending and blockers / 遗留与阻塞

Three session notes only. No arbitrary filesystem, live model, physical boot, 24 h renewal or formal CTS result. Keep [#291](https://github.com/JayM0826/PAOS/issues/291) unscored. No retries without new authorization. / 便签仅会话留存。通用文件系统、真实模型、实机启动、续期与 24 小时验证和正式 CTS 均待验。保留 #291，不计分，未经新授权不重试。

## Resume / 恢复

Verify live main, CI, review and the three-record delta. Retain pending pairs including the interrupted Tk input trial. Never replay or publish private state. Reproduce with fresh volumes. Online inference needs consent and budget. Local inference needs eligibility and opt-in. / 核对实时主线、CI、审核与三份记录差异。保留未决卷，包括中断的 Tk 输入试验。禁止重放或公开私有状态。复验配发新卷。线上优先，须授权和预算，本地须硬件达标且显式选择。

## Next batch / 下一批

- Batch / 批次 · 121
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Proposed explicit note saving / 建议实现便签主动保存
- Acceptance / 验收 · Retain opted-in notes through reboot and keep RAM-only mode / 经选择保存后跨重启留存，保留内存模式
- Budget / 预算 · Await authorization beyond 120, no physical or paid tests / 第 120 批后待授权，不实机或付费测试
- Architecture / 架构 · Separate private files from credentials and reports / 私有文件与凭据和报告分离
- Evidence / 证据 · Issue 313 and exact main CI / 任务 313 及主线精确提交验证
- Blockers / 阻塞 · Storage recovery and credential transition pending / 存储恢复与凭据切换待验
- First step / 第一步 · Verify main then define consent and interruption cases / 核验主线后定义同意与中断场景
