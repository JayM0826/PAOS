# Current priorities / 当前优先级

2026-12-18 · [Batch 4 / 第四批 #140](https://github.com/JayM0826/PAOS/issues/140) · [Handover / 交接](HANDOVER.md) · [Evidence / 证据](../PROGRESS.md) · [Review order / 评审顺序](INTEGRATION-REVIEW.md)

The fourth batch starts at [#139](https://github.com/JayM0826/PAOS/pull/139) `5fa4120`. Main was `6c895e7` at intake. The partial runner exercises parts of 12 definitions. All 118 system CTS and 10 language evaluations remain `not_run`. / 第四批从第三批候选开始，接手时主线为上述提交。局部检查覆盖 12 个条目的部分行为。118 项系统验收及 10 项语言评估均未运行。

| Priority / 优先级 | Next action / 下一步 |
|---|---|
| P0 · G0/G1 | Reconcile [#132](https://github.com/JayM0826/PAOS/pull/132) → [#137](https://github.com/JayM0826/PAOS/pull/137) → #139 → batch 4 with their actual bases, reviews and workflow runs. Review the six earlier heads already included in #137 in context. / 按依赖顺序核对基线、评审及工作流，结合第二批的整合结果审查已纳入的六份变更。 |
| P0 · WP-002/011 | Decide how a sender can prove its application, deployment and current process under [ADR-030](../spec/adr/ADR-030-application-identity.md). Specify transfer, re-admission and receipt access before changing the daemon. / 明确应用、部署与当前进程的可信凭据。修改后台前决定连接转交、重新准入及回执访问规则。 |
| P1 · WP-012/042 | Measure the cost of checking the whole affected stream on long histories. Review migration with writers stopped and audit the rollback tests. Keep [#126](https://github.com/JayM0826/PAOS/pull/126) separate until reconciliation, revocation, quota and retention are decided. / 测量长历史下整条流检查的代价，评审停写迁移与回滚测试。核对、撤权、额度及留存机制确定前单独保留恢复提案。 |
| P1 · WP-060/062 | Review the [first physical candidates](../hardware/ports/WP-062-first-board-review.md). Establish board revision, firmware, drivers, recovery medium and independent rollback evidence before any hardware action. The [build](../distribution/README.md) targets QEMU. / 复核首批实机候选，先确认板卡修订版、固件、驱动、恢复介质与独立回退证据。当前构建目标是 QEMU。 |
| P2 · WP-033A/B, WP-053A | Review authenticated evaluation inputs and a common clock for [ratings](../tools/placement/README.md) and [publication](../tools/service_directory/README.md). Plan independent clients and a revocation check immediately before transfer. No live dispatch. / 评审评价输入认证和目录、评级共用的时钟。规划独立客户端与传输前撤权检查。尚未接入实际派发。 |

Use the [module map / 模块导航](MODULES.md) and [resume protocol / 恢复流程](README.md). Promotion of architecture, identity and storage changes awaits owner review. / 架构、身份与存储变更进入主线前须经负责人评审。
