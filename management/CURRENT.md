# Current priorities / 当前优先级

2026-12-17 · [Batch 3 / 第三批 #138](https://github.com/JayM0826/PAOS/issues/138) · [Handover / 交接](HANDOVER.md) · [Evidence / 证据](../PROGRESS.md)

Review order is [#132](https://github.com/JayM0826/PAOS/pull/132) → [#137](https://github.com/JayM0826/PAOS/pull/137) → [#139](https://github.com/JayM0826/PAOS/pull/139). The last branch starts at `3c294a3`. Main was `6c895e7` at intake. All 118 system CTS remain `not_run`. / 按此顺序评审。第三批从第二批候选独立分支开始。接手时主线为上述提交。全部 118 项系统验收均未运行。

| Priority / 优先级 | Next action / 下一步 |
|---|---|
| P0 · G0/G1 | Check the exact head and review each change before promotion. #137 already contains #133, #134 → #124, #135 → #125 and #128. Do not apply these twice. / 按最终提交核对证据，逐项评审。第二批已纳入上述变更，勿重复移植。 |
| P0 · WP-011/030 | Define the application identity and transfer rules for an inherited connection under WP-002. A UID identifies the connecting account. Recheck the previous grant and plan order under the writer lock. / 按 WP-002 明确应用身份与连接转交规则。UID 只识别连接账户。复核写锁内前序授权和计划顺序。 |
| P1 · WP-012/042 | Review active and migrated streams, damaged snapshots and writer shutdown before migration. Keep [#126](https://github.com/JayM0826/PAOS/pull/126) proposed until reconciliation, revocation, quota and retention are settled. / 评审活动流、迁移流、损坏快照和迁移前停写。核对、撤权、额度与留存方式确定前保留恢复提案。 |
| P1 · WP-062 / QA | Independently reproduce [partial coverage](../cts/README.md) from a clean checkout. Retain build provenance. Select a board and recovery procedure through [offline preparation](../hardware/ports/README.md) before seeking hardware authorization. / 从干净检出独立复现局部证据，保留构建来源。离线选择板卡和恢复流程，实机操作另行授权。 |
| P2 · WP-033/053 | Extend [fixture selection](../tools/placement/README.md) to independently verifiable rating inputs for all three configurations. Review publisher, endpoint, expiry and transfer permission binding before connecting live services. / 为三项配置补齐可独立复算的评价输入，接入真实服务前评审发布者、端点、有效期及外发权限绑定。 |

The [module map / 模块入口](MODULES.md) and [resume protocol / 恢复流程](README.md) apply across sessions. Architecture, identity and storage promotion need owner review. / 跨会话遵循恢复流程。架构、身份与存储进入主线前需负责人评审。
