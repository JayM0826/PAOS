# Integration handover / 集成交接

Date / 日期 · 2026-12-20
Branch / 分支 · `native/paos-86-90`
Baseline / 基线 · `2489b65df81a6bd1185fae9f263ceede6d83e069`

## Scope / 范围

[86–90 / 计划](INTEGRATION-86-90.md) · #282–286 · [ADR-042](../spec/adr/ADR-042-resident.md). One coordinator, eight specialist assignments, independent agent review and ordered integration. Continuous mode off. Two x86-64 guests share a read-only boot image. A Cortex-M3 runs the indicator firmware.

唯一主协调、八个并行专项、独立 Agent 复核与有序集成。持续模式关闭。两个 x86-64 来宾共用只读引导镜像，Cortex-M3 单独启动指示器固件。

## Evidence / 证据

[Progress / 实测](../PROGRESS.md) · [Usage / 运行](../distribution/resident/README.md) · [Main and review / 主线及审核](https://github.com/JayM0826/PAOS/issues/286). Four modes, 14 boot rounds, 115 completed comparisons. Cold restart and 30-minute endurance use separate enrollments. No live inference. / 四项联验，14 轮启动，115 次完成。冷重启与半小时长测分开登记。未调用真实模型。

## Pending and blockers / 遗留与阻塞

The private volumes last only while the launcher runs. Physical installation, native board roles in this topology, power-loss tests, hardware-backed credentials, Micro authentication and real provider cost checks remain open. Formal CTS and language trials are not_run.

私有卷仅在启动器本次运行期间有效。实机安装、本拓扑中板级原生角色、掉电验证、硬件凭据、Micro 认证及真实模型费用核验仍未完成。正式 CTS 与语言评估未运行。

## Resume / 恢复

Verify clean main and exact CI. Start at [the controller](../distribution/resident/guest.py) and [ledger](../distribution/resident/CORE.md). Run [the four modes](../distribution/resident/RUN.md) in sequence on a constrained host. Keep state private. Never replay ambiguous effects. Require permission and budget for normal online inference. Local requires hardware eligibility and opt-in.

核对干净主线和精确提交 CI。先看控制器和账本。资源有限时顺序执行四个模式。私有状态不得发布，未决动作不得重放。常规线上推理须获授权和预算，本地推理须硬件达标且显式选择。

## Next batch / 下一批

- Batch / 批次 · 91
- Agent limit / 子 Agent 上限 · 1
- Milestone / 里程碑 · Review only / 仅复核
- Acceptance / 验收 · Verify evidence and stop / 核验记录后停止
- Budget / 预算 · No implementation beyond 90 / 未授权第九十批之后的开发
- Architecture / 架构 · Preserve role isolation, budget and no replay / 保留角色隔离、预算与未决阻断
- Evidence / 证据 · Issue 286 and exact main CI / 任务 286 与主线精确提交核验
- Blockers / 阻塞 · New mandate required / 待新授权
- First step / 第一步 · Check CURRENT and the four-mode evidence / 核对当前优先级与四模式实测
