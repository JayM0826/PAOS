# Integration handover / 集成交接

Date / 日期 · 2026-12-20
Branch / 分支 · `native/paos-66-70`
Baseline / 基线 · `a735bdfc8a6d31450e43dcbb9695d24df4144853`

## Scope / 范围

[66–70 / 研发计划](INTEGRATION-66-70.md) · #257–261 · [ADR-038](../spec/adr/ADR-038-continuity.md). One lead, eight specialist assignments at peak. No continuous mode. / 主进程统筹五批，子 Agent 派工峰值八个。持续模式关闭。

## Evidence / 证据

[Linux / 本地](../distribution/continuity/README.md) · [Guest / 来宾](../distribution/assistant/CORE.md) · [Evidence / 实测](../PROGRESS.md) · [PR and main / 合并与主线](https://github.com/JayM0826/PAOS/issues/261). Credential replacement denies stale authority. Restart preserves unknown outcomes and holds. Archive read-only and separate QEMU recovery paths verified. / 更换凭据后旧授权失效。重启保留未决状态和预留。只读归档和独立 QEMU 恢复路径分别验证。

## Pending and blockers / 遗留与阻塞

[Stop all old clients before upgrading](../docs/CORE-UPGRADE.md). Require a protected digest for a plaintext archive. Quiesce workers before recovery. No blind retry or archive promotion. Pending work includes independent identity proof, key custody, active failover, arbitrary application isolation and physical testing. Online models require transfer permission and budget. Local models require opt-in and hardware admission. All 118 CTS and 10 language evaluations remain not_run.

按手册停旧客户端后再升级。明文归档须另存受保护的摘要。恢复前停止工作进程，禁止盲目重发和直接启用旧归档。独立身份凭据、密钥托管、可写切换、任意应用隔离和实机验证待推进。常规线上推理须获外发授权并满足预算，本机须主动选择且硬件达标。118 项正式 CTS、10 项语言评估保持未运行。

## Resume / 恢复

Compare clean main with the reviewed tree, both CI workflows and [#261](https://github.com/JayM0826/PAOS/issues/261). Recheck recordings offline. / 核对干净主线、评审树、两组 CI 与任务 261，离线复验记录。

## Next batch / 下一批

- Batch / 批次 · 71
- Agent limit / 子 Agent 上限 · 1
- Milestone / 里程碑 · Planning only, recovery and device enrollment / 仅规划，恢复与设备登记
- Acceptance / 验收 · Recheck main and stop / 核验主线后停止
- Budget / 预算 · No further implementation authorized / 未授权后续实现
- Architecture / 架构 · Preserve identity separation and read-only history / 保持身份分离和历史只读
- Evidence / 证据 · Recheck main CI and issue 261 / 复核主线 CI 与任务 261
- Blockers / 阻塞 · Stop at 70 until a new mandate / 止于第 70 批，等待新授权
- First step / 第一步 · Await direction / 等待下一步安排
