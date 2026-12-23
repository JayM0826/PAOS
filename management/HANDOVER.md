# Integration handover / 集成交接

Date / 日期 · 2026-12-23
Branch / 分支 · `native/integration241-245`
Baseline / 基线 · `bf8f1f49d2da34b96f3cf347c56ca2d4ae1f2ab1`

## Scope / 范围

[241–245](PLAN-241-260.md) · [ADR-054](../spec/adr/ADR-054-recovery.md) · [#458](https://github.com/JayM0826/PAOS/issues/458). One local coordinator, at most eight workers, no continuous mode or BatchRelay. / 本地统一协调，最多八个子任务，不开持续模式或 BatchRelay。

## Evidence / 证据

[Results / 实测](../PROGRESS.md) · [Reproduce / 复验](../distribution/unified/METER-245.md). Verify final review, CI, Linux sequence and merge on #458. / 通过 #458 核对最终审核、CI、Linux 序列与合并。

## Pending and blockers / 遗留与阻塞

Full Meter journal separate from F8. Preserve ambiguous outcomes and never replay. No general filesystem or physical evidence. / Full Meter 日志与 F8 分离。未决任务保留且不重放，无通用文件系统或实机证据。

## Resume / 恢复

Verify main, CI and handoff records. Preserve interrupted sessions and unknown ledger outcomes without replay. Online inference requires separate authorization, verified rates and budget. Local inference requires hardware eligibility and opt-in. / 复核主线、CI 与交接记录，保留中断状态与未知账目，不重放。线上优先，另核授权、费率和预算，本地需硬件达标并显式选择。

## Next batch / 下一批

- Batch / 批次 · 246
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Proposed document persistence / 建议文档持久化
- Acceptance / 验收 · Reopen user files without coupling them to removal / 重开用户文件，卸载不影响数据
- Budget / 预算 · Await authorization, no activation or spending / 尚待授权，不激活设备或付费
- Architecture / 架构 · Preserve media boundaries / 保留介质隔离
- Evidence / 证据 · Issue 458 and exact main CI / 任务 458 与精确主线 CI
- Blockers / 阻塞 · No further live trial / 禁止重放联验
- First step / 第一步 · Verify main and inventory scope / 先核对主线与盘点范围
