# Integration handover / 集成交接

Date / 日期 · 2026-12-24
Branch / 分支 · `native/core321-330`
Baseline / 基线 · `4990b4e90e8b989c775b3965542a37145b810716`

## Scope / 范围

[321–330](PLAN-321-380.md) · [ADR-061](../spec/adr/ADR-061-agent-authority.md) · [#482](https://github.com/JayM0826/PAOS/issues/482). One local coordinator, at most eight workers, no continuous mode or BatchRelay. / 本地统一协调，最多八个子任务，不开持续模式或 BatchRelay。

## Evidence / 证据

[Results / 实测](../PROGRESS.md) · [Reproduce / 复验](../distribution/unified/AGENT_CLI.md). Verify final review, CI, Linux sequence and merge on #482. / 通过 #482 核对最终审核、CI、Linux 序列与合并。

## Pending and blockers / 遗留与阻塞

Keep agent.2 sessions private, tied to the reviewed image. Do not open Home or populated agent.1 volumes with the console. / agent.2 会话须私有并绑定经核验镜像。控制台不得打开 Home 或已有数据的 agent.1 卷。

Keep the uncertain Meter volume from the first independent replay sealed. Run QEMU verification separately from other heavy jobs. Home tasks stop at 128. Preserve unresolved records and the original media. New direct transport tested on isolated TLS only. No new live provider request, physical activation or permanent credential vault. / 首轮独立复验的 Meter 未决卷封存。QEMU 复验与重负载错峰。Home 上限 128 项。保留未决记录与原卷。新增直连接口仅测试隔离 TLS。未新增线上请求、实机激活或永久凭据库。

## Resume / 恢复

Verify main, CI and handoff records. Preserve interrupted sessions and unknown ledger outcomes without replay. Keep CI offline. Never infer live authority from the repository. Local inference requires hardware eligibility and opt-in. / 复核主线、CI 与交接记录，保留中断状态与未知账目，不重放。线上优先，CI 隔离，仓库不授予外发权限，本地需硬件达标并显式选择。

Stop after 330. Keep fixed examples as regression fixtures. The 331–380 plan does not authorize implementation. / 止于 330，固定示例只留作回归。331–380 仅为规划。

## Next batch / 下一批

- Batch / 批次 · 331
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Read-only migration assessment / 只读迁移评估
- Acceptance / 验收 · Review a copy, compare data and demonstrate rollback / 仅验证副本，核对数据及回滚
- Budget / 预算 · Await authorization, no activation or spending / 尚待授权，不激活设备或付费
- Architecture / 架构 · Preserve media boundaries / 保留介质隔离
- Evidence / 证据 · Issue 482 and exact main CI / 任务 482 与精确主线 CI
- Blockers / 阻塞 · No hardware activation or credential replay / 不激活硬件或重放凭据
- First step / 第一步 · Verify main and inventory scope / 先核对主线与盘点范围
