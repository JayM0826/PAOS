# Integration handover / 集成交接

Date / 日期 · 2026-12-23
Branch / 分支 · `native/persistence-121-130`
Baseline / 基线 · `5bf327304732876b7721785047cca7ef764fcf2b`

## Scope / 范围

[121–130](PLAN-121-130.md) · [ADR-048](../spec/adr/ADR-048-renewal.md) · [#324](https://github.com/JayM0826/PAOS/issues/324). Local coordination, up to eight workers. Continuous mode and BatchRelay off. / 本地协调，最多八个子任务，不开持续模式或 BatchRelay。

## Evidence / 证据

[Results / 实测](../PROGRESS.md) · [Run / 复验](../distribution/unified/PERSISTENCE.md). QEMU Full, Edge and Micro. Check exact review, CI and merge on #324. / 三规格仿真，审核、CI 与合并须核对 #324。

## Pending and blockers / 遗留与阻塞

Private stopped pairs only. No physical boot, 24 h trial, real model, payment, permanent hardware identity or formal CTS. Keep #291 separate. / 仅私有停机实验卷对。实机、24 小时长测、真实模型、付费、硬件永久身份与正式 CTS 均未验证。#291 单列。

## Resume / 恢复

Verify live main and CI and compare the three records. Preserve private volumes and interruptions. Never replay a pending run. Online inference first with approved scope and budget. Local requires hardware eligibility and opt-in. / 核对主线、CI 与三份记录。保留私有卷与中断状态，不重放。线上优先且需外发授权与预算，本地须设备达标并显式选择。

## Next batch / 下一批

- Batch / 批次 · 131
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Proposed request preview / 建议实现推理请求预览
- Acceptance / 验收 · Exclude notes and identifiers by default / 默认排除便签及标识符
- Budget / 预算 · Await further approval, no transfer or spending / 后续待授权，不外发或付费
- Architecture / 架构 · Isolate report fields and provider credentials / 隔离报告字段与服务凭据
- Evidence / 证据 · Issue 324 and exact main CI / 任务 324 与精确主线验证
- Blockers / 阻塞 · No live approval or rate verification / 无实测授权或费率核验
- First step / 第一步 · Verify main and scope before planning / 先核对主线与范围再规划
