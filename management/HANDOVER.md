# Integration handover / 集成交接

Date / 日期 · 2026-12-28
Branch / 分支 · `native/resident351-360`
Baseline / 基线 · `a58ff84b482be05d42a4a02dc82496f309fd421d`

## Scope / 范围

[New host / 新机器](TAKEOVER.md) · [#486](https://github.com/JayM0826/PAOS/issues/486). Bootstrap / 研发环境接管。

[351–360](PLAN-351-400.md) · [ADR-064](../spec/adr/ADR-064-resident-goals.md) · [#490](https://github.com/JayM0826/PAOS/issues/490). One local coordinator, at most eight workers, no continuous mode or BatchRelay. / 本地统一协调，最多八个子任务，不开持续模式或 BatchRelay。

## Evidence / 证据

[Results / 实测](../PROGRESS.md) · [Reproduce / 复验](../distribution/unified/AGENT_CLI.md). See #490 for independent tests, Linux runs, artifacts and CI. / 独立复验、Linux、制品与 CI 见 #490。

## Pending and blockers / 遗留与阻塞

Inspect goal and task receipts after restart. Resume a verified prefix with only remaining grants. Never retry uncertainty. Keep a private pre-goal copy for older readers. / 重启核对目标和任务回执。确认前缀后仅用剩余授权显式续行，未决不重试。为旧版保留首次提交目标前的私有副本。

Full only. Keep a private pre-import copy. Older readers reject extended domains. Removal retains history and version floors. No signing or general sandbox. / 仅 Full。导入前留私有副本，旧版拒读扩展卷，移除仍保留历史与版本下限。无签名及通用沙箱。

Keep old media immutable. [Copy one offline image](../distribution/unified/MIGRATE.md) to a new private domain. Home history stays archived. Reconcile task IDs after restart, never replay uncertain tasks. Two fixed local identities only. No general sandbox or hostile rollback defense. / 旧卷保持只读，离线复制到新私有卷。Home 历史仅归档，重启后按任务号核对，禁止重放未决任务。仅限两个固定本地主体，未验证通用沙箱或恶意回滚防护。

Keep the uncertain Meter volume from the first independent replay sealed. Run QEMU verification separately from other heavy jobs. Home tasks stop at 128. Preserve unresolved records and the original media. New direct transport tested on isolated TLS only. No new live provider request, physical activation or permanent credential vault. / 首轮独立复验的 Meter 未决卷封存。QEMU 复验与重负载错峰。Home 上限 128 项。保留未决记录与原卷。新增直连接口仅测试隔离 TLS。未新增线上请求、实机激活或永久凭据库。

## Resume / 恢复

Verify main, CI and handoff records. Preserve interrupted sessions and unknown ledger outcomes without replay. Keep CI offline. Never infer live authority from the repository. Local inference requires hardware eligibility and opt-in. / 复核主线、CI 与交接记录，保留中断状态与未知账目，不重放。线上优先，CI 隔离，仓库不授予外发权限，本地需硬件达标并显式选择。

Stop after 360. Keep fixed examples as regression fixtures. The 361–400 plan does not authorize implementation. / 止于 360，固定示例只留作回归。361–400 仅为规划。

## Next batch / 下一批

- Batch / 批次 · 361
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · Virtual USB matrix / 虚拟 USB 矩阵
- Acceptance / 验收 · Boot two sizes, verify input, display, storage and recovery / 两种容量启动并验证输入、显示、存储与恢复
- Budget / 预算 · Await authorization, no activation or spending / 尚待授权，不激活设备或付费
- Architecture / 架构 · Preserve media boundaries / 保留介质隔离
- Evidence / 证据 · Issue 490 and exact main CI / 任务 490 与精确主线 CI
- Blockers / 阻塞 · No hardware activation or credential replay / 不激活硬件或重放凭据
- First step / 第一步 · Verify main and inventory scope / 先核对主线与盘点范围
