# Current priorities / 当前优先级

2026-12-18 · [Batch 5 / 第五批 #142](https://github.com/JayM0826/PAOS/issues/142) · [Handover / 交接](HANDOVER.md) · [Evidence / 证据](../PROGRESS.md) · [Integration review / 集成评审](INTEGRATION-REVIEW.md)

The fifth candidate builds on [#141](https://github.com/JayM0826/PAOS/pull/141) `85c5930` for review against main, recorded at `6c895e7`. The partial runner covers parts of 12 definitions. All 118 system CTS and 10 language evaluations remain `not_run`. / 第五批从第四批候选继续开发，直接对照主线评审。接手时主线为上述提交。局部检查涉及 12 个条目的部分行为。118 项系统验收和 10 项语言评估均未运行。

| Priority / 优先级 | Next action / 下一步 |
|---|---|
| P0 · G0/G1 | Recheck the [full comparison](https://github.com/JayM0826/PAOS/compare/6c895e7...codex/batch5-g1-integration) and the [increment](https://github.com/JayM0826/PAOS/compare/85c5930...codex/batch5-g1-integration) against current Git, reviews and CI. Decide the integration route once. Preserve earlier PRs until the owner decides. / 用最新提交、评审和 CI 复核整体差异及本批增量，统一决定集成路径。负责人决定前保留早期 PR。 |
| P0 · WP-002/011 | Review [ADR-030](../spec/adr/ADR-030-application-identity.md). Identify trustworthy per-message sender evidence and process lifetime guarantees. The [offline sessions](../tools/app_identity/) show expected rejection behavior. Linux still verifies only the connecting account. / 评审逐消息发送者证据与进程存续保证。离线会话仅演示预期拒绝行为，Linux 仍只核验连接账户。 |
| P1 · WP-012/030/042 | Review prior authorization, route binding, migration with writers stopped and [recovery diagnostics](../docs/WP-042-LOCAL-SNAPSHOT.md). Measure snapshot cost on larger independent histories. Keep [#126](https://github.com/JayM0826/PAOS/pull/126) separate pending decisions on unknown outcomes, quota and retention. / 核对前序授权、入口绑定、停写迁移和恢复诊断，继续测量更大规模多运行快照。结果不明、配额和留存方案决策前单独评审 #126。 |
| P1 · WP-060/062 | Use the [PC review](../hardware/ports/README.md) to collect a real board revision, firmware policy, driver and independent recovery evidence. The worksheet is blocked. Review the ARM64 board separately. [Images](../distribution/README.md) remain QEMU-only. / 补齐真实板卡修订、固件策略、驱动与独立恢复证据。PC 样表仍阻塞，ARM64 板卡另行评审，镜像仅限 QEMU。 |
| P2 · WP-033A/B, WP-053A | Review authenticated evaluators, trusted time, publication withdrawal and a final sender-side authorization check. The [combined exercise](../tools/service_directory/selection.py) uses fictional inputs and cannot dispatch. / 评审评价方认证、可信时钟、发布撤销与发送端最后一次授权核验。联合实验使用虚构输入，不能派发。 |

See the [module map / 模块导航](MODULES.md) and [resume protocol / 恢复流程](README.md). Architecture, identity and storage changes await owner review before promotion. / 架构、身份与存储变更进入主线前仍须负责人评审。
