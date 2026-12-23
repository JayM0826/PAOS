# Integration handover / 集成交接

Date / 日期 · 2026-12-23
Branch / 分支 · `native/core201-220`
Baseline / 基线 · `c0aced55fa8ef0f6a69b85cad484589c819ff327`

## Scope / 范围

[201–220](PLAN-201-250.md) · [ADR-053](../spec/adr/ADR-053-core-apps.md) · [#433](https://github.com/JayM0826/PAOS/issues/433). One local coordinator, at most eight workers, no continuous mode or BatchRelay. / 本地统一协调，最多八个子任务，不开持续模式或 BatchRelay。

## Evidence / 证据

[Results / 实测](../PROGRESS.md) · [Reproduce / 复验](../distribution/unified/CORE-APPS.md). Verify final review, CI, Linux sequence and merge on #433. / 通过 #433 核对最终审核、CI、Linux 序列与合并。

## Pending and blockers / 遗留与阻塞

One declarative memory capability only. No persistent guest install, third-party native sandbox or publisher authentication. Preserve interrupted trials. / 仅声明式内存查询，来宾安装不持久，未提供第三方原生沙箱或发布者认证。保留中断现场。

## Resume / 恢复

Verify main, CI and handoff records. Preserve interrupted sessions and unknown ledger outcomes without replay. Online inference requires separate authorization, verified rates and budget. Local inference requires hardware eligibility and opt-in. / 复核主线、CI 与交接记录，保留中断状态与未知账目，不重放。线上优先，另核授权、费率和预算，本地需硬件达标并显式选择。

## Next batch / 下一批

- Batch / 批次 · 221
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Proposed storage and recovery / 建议存储与恢复
- Acceptance / 验收 · Recover consistent state after interruption / 中断恢复一致状态
- Budget / 预算 · Await authorization, no activation or spending / 尚待授权，不激活设备或付费
- Architecture / 架构 · Preserve media boundaries / 保留介质隔离
- Evidence / 证据 · Issue 433 and exact main CI / 任务 433 与精确主线 CI
- Blockers / 阻塞 · No further live trial / 禁止重放联验
- First step / 第一步 · Verify main and inventory scope / 先核对主线与盘点范围
