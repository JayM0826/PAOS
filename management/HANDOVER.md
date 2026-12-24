# Integration handover / 集成交接

Date / 日期 · 2026-12-24
Branch / 分支 · `native/portable-takeover`
Baseline / 基线 · `ca0c5139abf824faa55254f11f7cfc6189c0e8e7`

## Scope / 范围

[New host / 新机器](TAKEOVER.md) · [#486](https://github.com/JayM0826/PAOS/issues/486). Infrastructure only. The last product batch is still 340. / 仅更新研发基础设施，产品仍止于 340。

[331–340](PLAN-331-340.md) · [ADR-062](../spec/adr/ADR-062-local-domain.md) · [#484](https://github.com/JayM0826/PAOS/issues/484). One local coordinator, at most eight workers, no continuous mode or BatchRelay. / 本地统一协调，最多八个子任务，不开持续模式或 BatchRelay。

## Evidence / 证据

[Results / 实测](../PROGRESS.md) · [Reproduce / 复验](../distribution/unified/AGENT_CLI.md). Review #484 for guest runs and #486 for bootstrap and main CI. / #484 对应来宾验收，#486 对应接管工具及主线 CI。

## Pending and blockers / 遗留与阻塞

Keep old media immutable. [Copy one offline image](../distribution/unified/MIGRATE.md) to a new private domain. Home history stays archived. Reconcile task IDs after restart, never replay uncertain tasks. Two fixed local identities only. No general sandbox or hostile rollback defense. / 旧卷保持只读，离线复制到新私有卷。Home 历史仅归档，重启后按任务号核对，禁止重放未决任务。仅限两个固定本地主体，未验证通用沙箱或恶意回滚防护。

Keep the uncertain Meter volume from the first independent replay sealed. Run QEMU verification separately from other heavy jobs. Home tasks stop at 128. Preserve unresolved records and the original media. New direct transport tested on isolated TLS only. No new live provider request, physical activation or permanent credential vault. / 首轮独立复验的 Meter 未决卷封存。QEMU 复验与重负载错峰。Home 上限 128 项。保留未决记录与原卷。新增直连接口仅测试隔离 TLS。未新增线上请求、实机激活或永久凭据库。

## Resume / 恢复

Verify main, CI and handoff records. Preserve interrupted sessions and unknown ledger outcomes without replay. Keep CI offline. Never infer live authority from the repository. Local inference requires hardware eligibility and opt-in. / 复核主线、CI 与交接记录，保留中断状态与未知账目，不重放。线上优先，CI 隔离，仓库不授予外发权限，本地需硬件达标并显式选择。

Stop after 340. Keep fixed examples as regression fixtures. The 341–380 plan does not authorize implementation. / 止于 340，固定示例只留作回归。341–380 仅为规划。

## Next batch / 下一批

- Batch / 批次 · 341
- Agent limit / 子 Agent 上限 · 8
- Milestone / 里程碑 · External package tooling / 仓库外软件包工具
- Acceptance / 验收 · Offline import, list, remove and reject tampering / 离线导入、列出、移除并拒绝篡改
- Budget / 预算 · Await authorization, no activation or spending / 尚待授权，不激活设备或付费
- Architecture / 架构 · Preserve media boundaries / 保留介质隔离
- Evidence / 证据 · Issues 484, 486 and exact main CI / 任务 484、486 与精确主线 CI
- Blockers / 阻塞 · No hardware activation or credential replay / 不激活硬件或重放凭据
- First step / 第一步 · Verify main and inventory scope / 先核对主线与盘点范围
