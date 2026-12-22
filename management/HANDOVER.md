# Integration handover / 集成交接

Date / 日期 · 2026-12-22
Branch / 分支 · `native/qa-environments`
Baseline / 基线 · `51a11cce92533a610d37ca4426bf4434848c2d3b`

## Scope / 范围

[QA / 研发验证](QA.md) · [#300](https://github.com/JayM0826/PAOS/issues/300) · Main coordinator, independent Dot review, Codex Cloud and Linux lab. Previous batch evidence follows. / 主进程管理、Dot 独立评审、Codex Cloud 和 Linux 台架。下列为上一批证据。

[96–100 / 计划](INTEGRATION-96-100.md) · #294–298 · [ADR-044](../spec/adr/ADR-044-unified.md). v0.7 Alpha lab, one coordinator and eight parallel specialists. Continuous mode off. / 统一系统实验，主进程直接协调八项并行专项，持续模式关闭。

## Evidence / 证据

[Progress / 实测](../PROGRESS.md) · [CLI / 操作](../distribution/unified/README.md) · [Audit / 审计](../distribution/unified/AUDIT.md) · [Review / 审核](https://github.com/JayM0826/PAOS/issues/298). 21 cold launches on one pair, then a separate 49-task run spanning 28801.393 s on the same build. / 同一对卷完成 21 次启动，另用同组制品连续完成 49 项任务，首末间隔 28801.393 秒。

## Pending and blockers / 遗留与阻塞

Check #300 for Cloud publication and fresh-instance evidence. Retain Cloud daemon failures. Linux full-suite coverage remains mandatory. / 按 #300 核查云环境发布和新实例证据。保留云端守护进程失败，必须补齐 Linux 全量验证。

Pre-enrolled private volumes use short-lived keys. No automatic enrollment, renewal, installed user filesystem, physical boot or real power-cut recovery. Keep [#291](https://github.com/JayM0826/PAOS/issues/291) unscored. The earlier Codex outcome is unknown. No retry without fresh approval.

预登记的私有卷使用短期密钥。自动入网、续期、安装态用户文件系统、实机启动和真实掉电恢复待验。第 94 批 Codex 结果未知，保留 #291，不计分，未经新授权不重试。

## Resume / 恢复

Verify clean main and CI. For an authorized rerun use the [unified instructions](../distribution/unified/README.md) and new virtual volumes. Check both sides after shutdown. Preserve pending markers and inspect offline, never replay. Do not publish state or traces. Normal inference uses approved online services within budget. Local requires hardware eligibility and explicit choice.

核对干净主线及 CI。获准复验时按统一系统说明配发新的虚拟卷，关机后核对双端。保留未决标记并离线复核，禁止重放或公开卷及原始日志。常规推理须获准在线上预算内执行，本地须硬件达标且显式选择。

## Next batch / 下一批

- Batch / 批次 · 101
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · 101–110 isolated preparation / 第 101–110 批隔离预研
- Acceptance / 验收 · Recheck startup diagnostics and baseline before integration / 集成前核验启动诊断及主线基线
- Budget / 预算 · Isolated development through 110, no physical or paid runs / 至 110 批独立开发，禁止实机与付费调用
- Architecture / 架构 · Preserve consent, identity and no replay / 保留授权、身份和未决阻断
- Evidence / 证据 · Issue 298 and exact main CI / 任务 298 与主线精确提交核验
- Blockers / 阻塞 · Revalidate on merged main before integration / 集成前须在已合并主线复验
- First step / 第一步 · Check main CI and existing 101–110 work before allocating / 先核对主线 CI 和已有 101–110 任务再分配
