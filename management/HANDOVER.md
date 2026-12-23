# Integration handover / 集成交接

Date / 日期 · 2026-12-23
Branch / 分支 · `native/recovery221-240`
Baseline / 基线 · `403264b210edccee5f63622d24e4235357f6faac`

## Scope / 范围

[221–240](PLAN-221-240.md) · [ADR-054](../spec/adr/ADR-054-recovery.md) · [#455](https://github.com/JayM0826/PAOS/issues/455). One local coordinator, at most eight workers, no continuous mode or BatchRelay. / 本地统一协调，最多八个子任务，不开持续模式或 BatchRelay。

## Evidence / 证据

[Results / 实测](../PROGRESS.md) · [Reproduce / 复验](../distribution/unified/RECOVERY-240.md). Verify final review, CI, Linux sequence and merge on #455. / 通过 #455 核对最终审核、CI、Linux 序列与合并。

## Pending and blockers / 遗留与阻塞

Full synthetic checkpoint only. Preserve ambiguous outcomes and never replay. No general filesystem or physical evidence. / 仅 Full 合成检查点。未决任务保留且不重放，无通用文件系统或实机证据。

## Resume / 恢复

Verify main, CI and handoff records. Preserve interrupted sessions and unknown ledger outcomes without replay. Online inference requires separate authorization, verified rates and budget. Local inference requires hardware eligibility and opt-in. / 复核主线、CI 与交接记录，保留中断状态与未知账目，不重放。线上优先，另核授权、费率和预算，本地需硬件达标并显式选择。

## Next batch / 下一批

- Batch / 批次 · 241
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Proposed independent Core reproduction / 建议独立复现 Core
- Acceptance / 验收 · Reproduce install, denial and recovery / 复现安装、拒绝和恢复
- Budget / 预算 · Await authorization, no activation or spending / 尚待授权，不激活设备或付费
- Architecture / 架构 · Preserve media boundaries / 保留介质隔离
- Evidence / 证据 · Issue 455 and exact main CI / 任务 455 与精确主线 CI
- Blockers / 阻塞 · No further live trial / 禁止重放联验
- First step / 第一步 · Verify main and inventory scope / 先核对主线与盘点范围
