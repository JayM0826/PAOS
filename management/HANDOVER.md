# Integration handover / 集成交接

Date / 日期 · 2026-12-24
Branch / 分支 · `native/intelligence251-260`
Baseline / 基线 · `546766974bdb036a0284b263da1bfc4a71af556b`

## Scope / 范围

[251–260](PLAN-251-260.md) · [ADR-056](../spec/adr/ADR-056-document-task.md) · [#472](https://github.com/JayM0826/PAOS/issues/472). One local coordinator, at most eight workers, no continuous mode or BatchRelay. / 本地统一协调，最多八个子任务，不开持续模式或 BatchRelay。

## Evidence / 证据

[Results / 实测](../PROGRESS.md) · [Reproduce / 复验](../distribution/unified/DOC-260.md). Verify final review, CI, Linux sequence and merge on #472. / 通过 #472 核对最终审核、CI、Linux 序列与合并。

## Pending and blockers / 遗留与阻塞

Full document task requires a powered-off broker. One synthetic request consumed, price unknown.  Older volumes stay separate. Preserve ambiguous outcomes and never replay. No general filesystem or physical evidence. / Full 文档任务依赖关机代理，已消耗一次合成样本请求，金额未知，旧卷隔离。未决任务保留且不重放，无通用文件系统或实机证据。

## Resume / 恢复

Verify main, CI and handoff records. Preserve interrupted sessions and unknown ledger outcomes without replay. Keep CI offline. Never infer live authority from the repository. Local inference requires hardware eligibility and opt-in. / 复核主线、CI 与交接记录，保留中断状态与未知账目，不重放。线上优先，CI 隔离，仓库不授予外发权限，本地需硬件达标并显式选择。

## Next batch / 下一批

- Batch / 批次 · 261
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Proposed in-session classification / 建议同次启动内完成分类
- Acceptance / 验收 · Remove the powered-off handoff without widening access / 在不扩大权限的前提下取消关机交接
- Budget / 预算 · Await authorization, no activation or spending / 尚待授权，不激活设备或付费
- Architecture / 架构 · Preserve media boundaries / 保留介质隔离
- Evidence / 证据 · Issue 472 and exact main CI / 任务 472 与精确主线 CI
- Blockers / 阻塞 · No further live trial / 禁止重放联验
- First step / 第一步 · Verify main and inventory scope / 先核对主线与盘点范围
