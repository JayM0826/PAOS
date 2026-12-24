# Integration handover / 集成交接

Date / 日期 · 2026-12-24
Branch / 分支 · `native/resident261-270`
Baseline / 基线 · `08262c829aac2f40f3833ec9e1c290db4e227e07`

## Scope / 范围

[261–270](PLAN-261-270.md) · [ADR-057](../spec/adr/ADR-057-resident-task.md) · [#474](https://github.com/JayM0826/PAOS/issues/474). One local coordinator, at most eight workers, no continuous mode or BatchRelay. / 本地统一协调，最多八个子任务，不开持续模式或 BatchRelay。

## Evidence / 证据

[Results / 实测](../PROGRESS.md) · [Reproduce / 复验](../distribution/unified/RESIDENT-270.md). Verify final review, CI, Linux sequence and merge on #474. / 通过 #474 核对最终审核、CI、Linux 序列与合并。

## Pending and blockers / 遗留与阻塞

Full completes the task in one boot with trusted forwarding and volatile credentials. One synthetic request consumed, price unknown.  Older volumes stay separate. Preserve ambiguous outcomes and never replay. No general filesystem or physical evidence. / Full 在一次启动内完成任务，依赖可信转发与临时凭据，已消耗一次合成样本请求，金额未知，旧卷隔离。未决任务保留且不重放，无通用文件系统或实机证据。

## Resume / 恢复

Verify main, CI and handoff records. Preserve interrupted sessions and unknown ledger outcomes without replay. Keep CI offline. Never infer live authority from the repository. Local inference requires hardware eligibility and opt-in. / 复核主线、CI 与交接记录，保留中断状态与未知账目，不重放。线上优先，CI 隔离，仓库不授予外发权限，本地需硬件达标并显式选择。

## Next batch / 下一批

- Batch / 批次 · 271
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Proposed responsive desktop / 建议异步桌面与服务隔离
- Acceptance / 验收 · Keep input responsive during classification without duplicate actions / 分类期间可交互且不重复执行
- Budget / 预算 · Await authorization, no activation or spending / 尚待授权，不激活设备或付费
- Architecture / 架构 · Preserve media boundaries / 保留介质隔离
- Evidence / 证据 · Issue 474 and exact main CI / 任务 474 与精确主线 CI
- Blockers / 阻塞 · No further live trial / 禁止重放联验
- First step / 第一步 · Verify main and inventory scope / 先核对主线与盘点范围
