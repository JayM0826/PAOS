# Integration handover / 集成交接

Date / 日期 · 2026-12-20
Branch / 分支 · `native/paos-91-95`
Baseline / 基线 · `8d2f20228e841a0924f910903d1479878cc9c057`

## Scope / 范围

[91–95 / 计划](INTEGRATION-91-95.md) · #288–292 · [ADR-043](../spec/adr/ADR-043-independent-boot.md). One coordinator, eight parallel specialties and independent agent review. Continuous mode off. / 唯一主协调、八个并行专项、独立 Agent 复核，持续模式关闭。

## Evidence / 证据

[Progress / 实测](../PROGRESS.md) · [USB](../distribution/standalone/IMAGE.md) · [Vault / 状态库](../distribution/resident/VAULT.md) · [Review / 审核](https://github.com/JayM0826/PAOS/issues/292). Two PC tasks, read-only fallback and a separate three-process paired trial. Pi and ESP tested in emulation. / 两次本机任务、无键盘降级及独立的三进程双端联验。两类板卡均只做仿真。

## Pending and blockers / 遗留与阻塞

One authorized Codex CLI turn exited successfully but the first parser rejected the response. Its raw output was discarded. Scores, token usage and cost remain unknown. The revised parser has only offline evidence. Do not retry without new approval.

一次获准的 Codex CLI 调用正常退出，首版解析器未接受回执，原始输出已丢弃。得分、词元和费用均未知。修订后的解析器只通过离线验证，未经新授权不得重试。

No installed PC persistence, hardware key custody, physical boot, power-loss recovery or external API billing verification. / 未验证安装态持久化、硬件密钥、实机启动、真实掉电恢复及外部 API 计费。

## Resume / 恢复

Check clean main and CI. Follow the [three-launch instructions](../distribution/resident/DURABLE.md) on a fresh private pair and [inspect](../distribution/resident/INSPECT.md) after shutdown. Never publish volumes or replay uncertain effects. Review [model evidence](../tools/codex_lab/README.md) offline only. Online inference requires transfer consent and budget. Local requires hardware eligibility and opt-in.

核对干净主线及 CI。使用新的私有卷对，依照三次启动说明在每轮关机后离线复核。不得发布状态卷或重放未决效果。模型证据仅供离线复核。常规线上推理须外发许可及预算，本地须硬件达标并显式选择。

## Next batch / 下一批

- Batch / 批次 · 96
- Agent limit / 子 Agent 上限 · 1
- Milestone / 里程碑 · Review only / 仅复核
- Acceptance / 验收 · Verify evidence and stop / 核验记录后停止
- Budget / 预算 · No implementation beyond 95 / 未授权第九十五批之后的开发
- Architecture / 架构 · Preserve role isolation, budget and no replay / 保留角色隔离、预算与未决阻断
- Evidence / 证据 · Issue 292 and exact main CI / 任务 292 与主线精确提交核验
- Blockers / 阻塞 · New mandate required / 待新授权
- First step / 第一步 · Check CURRENT and the boot and storage evidence / 核对当前优先级与引导与存储实测
