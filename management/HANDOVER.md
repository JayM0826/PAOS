# Integration handover / 集成交接

Date / 日期 · 2026-12-23
Branch / 分支 · `native/beta151-170`
Baseline / 基线 · `18643416edb2fca19171ea54031e3c7f1781cd24`

## Scope / 范围

[151–170](PLAN-151-170.md) · [ADR-051](../spec/adr/ADR-051-guest-services.md) · [#359](https://github.com/JayM0826/PAOS/issues/359). One local coordinator, at most eight workers, no continuous mode or BatchRelay. / 本地统一协调，最多八个子任务，不开持续模式或 BatchRelay。

## Evidence / 证据

[Results / 实测](../PROGRESS.md) · [Reproduce / 复验](../distribution/unified/BETA.md). Verify final review, CI, Linux sequence and merge on #359. / 通过 #359 核对最终审核、CI、Linux 序列与合并。

## Pending and blockers / 遗留与阻塞

Two local folders, shared-process statistics, host-only recovery. No physical boot or guest online model. Keep #291 separate. / 两个固定目录，同进程统计，恢复在宿主执行。实机及来宾联网推理仍待验。#291 单列。

## Resume / 恢复

Verify main, CI and handoff records. Preserve interrupted sessions and unknown ledger outcomes without replay. Online inference requires separate authorization, verified rates and budget. Local inference requires hardware eligibility and opt-in. / 复核主线、CI 与交接记录，保留中断状态与未知账目，不重放。线上优先，另核授权、费率和预算，本地需硬件达标并显式选择。

## Next batch / 下一批

- Batch / 批次 · 171
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Proposed guest networking / 建议来宾联网
- Acceptance / 验收 · Verify a scoped virtual network / 验证受限虚拟网络
- Budget / 预算 · Await authorization, no activation or spending / 尚待授权，不激活设备或付费
- Architecture / 架构 · Preserve media boundaries / 保留介质隔离
- Evidence / 证据 · Issue 359 and exact main CI / 任务 359 与精确主线 CI
- Blockers / 阻塞 · No guest egress approval / 未授权来宾外发
- First step / 第一步 · Verify main and inventory scope / 先核对主线与盘点范围
