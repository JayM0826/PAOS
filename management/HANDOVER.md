# Integration handover / 集成交接

Date / 日期 · 2026-12-24
Branch / 分支 · `native/async271-280`
Baseline / 基线 · `0b6188f479e3af998b110d9c27a378aab305951f`

## Scope / 范围

[271–280](PLAN-271-280.md) · [ADR-058](../spec/adr/ADR-058-async-task.md) · [#476](https://github.com/JayM0826/PAOS/issues/476). One local coordinator, at most eight workers, no continuous mode or BatchRelay. / 本地统一协调，最多八个子任务，不开持续模式或 BatchRelay。

## Evidence / 证据

[Results / 实测](../PROGRESS.md) · [Reproduce / 复验](../distribution/unified/ASYNC-280.md). Verify final review, CI, Linux sequence and merge on #476. / 通过 #476 核对最终审核、CI、Linux 序列与合并。

## Pending and blockers / 遗留与阻塞

Manual polling, same-UID classifier and volatile credentials only. One synthetic request consumed, price unknown.  Older volumes stay separate. Preserve ambiguous outcomes and never replay. No general filesystem or physical evidence. / 手动刷新，同用户分类进程与临时凭据，已消耗一次合成样本请求，金额未知，旧卷隔离。未决任务保留且不重放，无通用文件系统或实机证据。

## Resume / 恢复

Verify main, CI and handoff records. Preserve interrupted sessions and unknown ledger outcomes without replay. Keep CI offline. Never infer live authority from the repository. Local inference requires hardware eligibility and opt-in. / 复核主线、CI 与交接记录，保留中断状态与未知账目，不重放。线上优先，CI 隔离，仓库不授予外发权限，本地需硬件达标并显式选择。

## Next batch / 下一批

- Batch / 批次 · 281
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Proposed completion notifications / 建议任务完成通知
- Acceptance / 验收 · Notify without granting execution or replay / 通知不授予执行权且不重放
- Budget / 预算 · Await authorization, no activation or spending / 尚待授权，不激活设备或付费
- Architecture / 架构 · Preserve media boundaries / 保留介质隔离
- Evidence / 证据 · Issue 476 and exact main CI / 任务 476 与精确主线 CI
- Blockers / 阻塞 · No further live trial / 禁止重放联验
- First step / 第一步 · Verify main and inventory scope / 先核对主线与盘点范围
