# Integration handover / 集成交接

Date / 日期 · 2026-12-24
Branch / 分支 · `native/storage246-250`
Baseline / 基线 · `9af4a299e06fb3c9543c9d639fc4029c2e041a0a`

## Scope / 范围

[246–250](PLAN-246-250.md) · [ADR-055](../spec/adr/ADR-055-shared-volume.md) · [#465](https://github.com/JayM0826/PAOS/issues/465). One local coordinator, at most eight workers, no continuous mode or BatchRelay. / 本地统一协调，最多八个子任务，不开持续模式或 BatchRelay。

## Evidence / 证据

[Results / 实测](../PROGRESS.md) · [Reproduce / 复验](../distribution/unified/SHARED-250.md). Verify final review, CI, Linux sequence and merge on #465. / 通过 #465 核对最终审核、CI、Linux 序列与合并。

## Pending and blockers / 遗留与阻塞

Opt-in Full shared journal only. Older volumes stay separate. Preserve ambiguous outcomes and never replay. No general filesystem or physical evidence. / 仅 Full 专用模式同卷，旧卷隔离。未决任务保留且不重放，无通用文件系统或实机证据。

## Resume / 恢复

Verify main, CI and handoff records. Preserve interrupted sessions and unknown ledger outcomes without replay. Online inference requires separate authorization, verified rates and budget. Local inference requires hardware eligibility and opt-in. / 复核主线、CI 与交接记录，保留中断状态与未知账目，不重放。线上优先，另核授权、费率和预算，本地需硬件达标并显式选择。

## Next batch / 下一批

- Batch / 批次 · 251
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Proposed scoped intelligence / 建议限定范围的智能任务
- Acceptance / 验收 · One file and one purpose with offline refusal tests / 单文件、单用途及离线拒绝测试
- Budget / 预算 · Await authorization, no activation or spending / 尚待授权，不激活设备或付费
- Architecture / 架构 · Preserve media boundaries / 保留介质隔离
- Evidence / 证据 · Issue 465 and exact main CI / 任务 465 与精确主线 CI
- Blockers / 阻塞 · No further live trial / 禁止重放联验
- First step / 第一步 · Verify main and inventory scope / 先核对主线与盘点范围
