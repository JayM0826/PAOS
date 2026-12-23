# Integration handover / 集成交接

Date / 日期 · 2026-12-23
Branch / 分支 · `native/experience-131-140`
Baseline / 基线 · `f130234eb9acedbf60857476b546966e3e116de5`

## Scope / 范围

[131–140](PLAN-131-140.md) · [ADR-049](../spec/adr/ADR-049-workspace-services.md) · [#335](https://github.com/JayM0826/PAOS/issues/335). One local coordinator, at most eight workers, no continuous mode or BatchRelay. / 本地统一协调，最多八个子任务，不开持续模式或 BatchRelay。

## Evidence / 证据

[Results / 实测](../PROGRESS.md) · [Reproduce / 复验](../distribution/unified/EXPERIENCE.md). Verify final review, CI, Linux sequence and merge on #335. / 通过 #335 核对最终审核、CI、Linux 序列与合并。

## Pending and blockers / 遗留与阻塞

USB-only sessions use RAM. Persistent data requires an enrolled lab pair. No physical devices, live model, signing, 24 h trial or formal CTS. Keep #291 separate. / 纯 USB 启动只用内存。持久保存须已登记的实验卷对。实机、真实模型、签名、24 小时长测和正式 CTS 未验。#291 单列。

## Resume / 恢复

Verify main, CI and handoff records. Preserve interrupted sessions and unknown ledger outcomes without replay. Online inference requires separate authorization, verified rates and budget. Local inference requires hardware eligibility and opt-in. / 复核主线、CI 与交接记录，保留中断状态与未知账目，不重放。线上优先，另核授权、费率和预算，本地需硬件达标并显式选择。

## Next batch / 下一批

- Batch / 批次 · 141
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Proposed PC compatibility review / 建议核对 PC 兼容性
- Acceptance / 验收 · Record evidence gaps per component / 逐组件记录证据缺口
- Budget / 预算 · Await authorization, no activation or spending / 尚待授权，不激活设备或付费
- Architecture / 架构 · Separate volatile USB and enrolled storage / 区分易失启动与已登记存储
- Evidence / 证据 · Issue 335 and exact main CI / 任务 335 与精确主线 CI
- Blockers / 阻塞 · Physical bench and rescue path unconfirmed / 未确认实机与救援路径
- First step / 第一步 · Verify main and inventory scope / 先核对主线与盘点范围
