# Integration handover / 集成交接

Date / 日期 · 2026-12-24
Branch / 分支 · `native/runtime291-320`
Baseline / 基线 · `ba2e18c4636d4a8c6833c3360b7c6e979508d8f5`

## Scope / 范围

[291–320](PLAN-291-320.md) · [ADR-060](../spec/adr/ADR-060-home-runtime.md) · [#480](https://github.com/JayM0826/PAOS/issues/480). One local coordinator, at most eight workers, no continuous mode or BatchRelay. / 本地统一协调，最多八个子任务，不开持续模式或 BatchRelay。

## Evidence / 证据

[Results / 实测](../PROGRESS.md) · [Reproduce / 复验](../distribution/unified/HOME.md). Verify final review, CI, Linux sequence and merge on #480. / 通过 #480 核对最终审核、CI、Linux 序列与合并。

## Pending and blockers / 遗留与阻塞

Keep the uncertain Meter volume from the first independent replay sealed. Run QEMU verification separately from other heavy jobs. Home tasks stop at 128. Preserve unresolved records and the original media. New direct transport tested on isolated TLS only. No new live provider request, physical activation or permanent credential vault. / 首轮独立复验的 Meter 未决卷封存。QEMU 复验与重负载错峰。Home 上限 128 项。保留未决记录与原卷。新增直连接口仅测试隔离 TLS。未新增线上请求、实机激活或永久凭据库。

## Resume / 恢复

Verify main, CI and handoff records. Preserve interrupted sessions and unknown ledger outcomes without replay. Keep CI offline. Never infer live authority from the repository. Local inference requires hardware eligibility and opt-in. / 复核主线、CI 与交接记录，保留中断状态与未知账目，不重放。线上优先，CI 隔离，仓库不授予外发权限，本地需硬件达标并显式选择。

Stop after 320. Keep fixed examples as regression fixtures. Before further work, present a plan for Core, headless CLI, external SDK and hardware evidence for review. / 止于 320，固定示例只留作回归。继续前先提交 Core、无图形界面的 CLI、仓库外 SDK 和硬件验证方案供审阅。

## Next batch / 下一批

- Batch / 批次 · 321
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Proposed hardware readiness / 建议硬件就绪度复核
- Acceptance / 验收 · Document target, rescue path and offline readiness before hardware work / 实机前先确认目标、救援路径及离线准入
- Budget / 预算 · Await authorization, no activation or spending / 尚待授权，不激活设备或付费
- Architecture / 架构 · Preserve media boundaries / 保留介质隔离
- Evidence / 证据 · Issue 480 and exact main CI / 任务 480 与精确主线 CI
- Blockers / 阻塞 · No hardware activation or credential replay / 不激活硬件或重放凭据
- First step / 第一步 · Verify main and inventory scope / 先核对主线与盘点范围
