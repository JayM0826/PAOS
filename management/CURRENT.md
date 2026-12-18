# Current priorities / 当前优先级

2026-12-18 · [Management / 研发管理 #145](https://github.com/JayM0826/PAOS/issues/145) · [Handover / 交接](HANDOVER.md) · [Evidence / 证据](../PROGRESS.md) · [Batch rules / 批次规则](BATCHES.md)

[PR #143](https://github.com/JayM0826/PAOS/pull/143) integrated batches 1–5. [PR #144](https://github.com/JayM0826/PAOS/pull/144) integrated #108 and #122 at `a6952e8`. The prior checkpoint reports 11 passing jobs for that revision only. The partial runner covers parts of 12 definitions. All 118 system CTS and 10 language evaluations remain `not_run`. / 前五批已通过 #143 集成，#144 后续纳入 #108 与 #122。旧记录仅报告该提交的 11 个作业通过。局部检查涉及 12 项定义的部分行为，118 项系统验收和 10 项语言评估仍未运行。

**Batch 6 candidate / 第六批候选** · From `bb0c3f0`, the [console](../distribution/README.md) has offline coverage. Linux, both QEMU targets, independent review and main CI await the coordinator. [Batch 7](HANDOVER.md) proposes a separate-account fixture only. / 基于上述版本，受限串口已有离线覆盖，协调方待核验 Linux、双架构模拟、独立评审及主线 CI。第七批仅提议分账户夹具。

Review correction · CR and LF framing are separate. Both denial records reject extra fields. 29 offline tests passed. GitHub QEMU CI awaits review. / 评审修正已分离回车与换行分帧，两次拒绝均禁止额外字段。29 项离线测试通过，双架构模拟 CI 待评审后运行。

| Priority / 优先级 | Next action / 下一步 |
|---|---|
| P0 · G0/G1 | Recheck [independent proposals](INTEGRATION-REVIEW.md) against the latest main. #108 and #122 are integrated. Align WP-002 retries with WP-012 recovery before any external dispatch. / 按最新主线重新核对独立提案，#108 和 #122 已纳入。外部派发前先统一 WP-002 重试规则与 WP-012 恢复语义。 |
| P0 · WP-002/011 | Review [ADR-030](../spec/adr/ADR-030-application-identity.md). Identify trustworthy per-message sender evidence and process lifetime guarantees. The [offline sessions](../tools/app_identity/) show expected rejection behavior. Linux still verifies only the connecting account. / 评审逐消息发送者证据与进程存续保证。离线会话仅演示预期拒绝行为，Linux 仍只核验连接账户。 |
| P1 · WP-012/030/042 | Review prior authorization, route binding, migration with writers stopped and [recovery diagnostics](../docs/WP-042-LOCAL-SNAPSHOT.md). Measure snapshot cost on larger independent histories. Keep [#126](https://github.com/JayM0826/PAOS/pull/126) separate pending decisions on unknown outcomes, quota and retention. / 核对前序授权、入口绑定、停写迁移和恢复诊断，继续测量更大规模多运行快照。结果不明、配额和留存方案决策前单独评审 #126。 |
| P1 · WP-060/062 | Use the [PC review](../hardware/ports/README.md) to collect a real board revision, firmware policy, driver and independent recovery evidence. The worksheet is blocked. Review the ARM64 board separately. [Images](../distribution/README.md) remain QEMU-only. / 补齐真实板卡修订、固件策略、驱动与独立恢复证据。PC 样表仍阻塞，ARM64 板卡另行评审，镜像仅限 QEMU。 |
| P2 · WP-033A/B, WP-053A | Review authenticated evaluators, trusted time, publication withdrawal and a final sender-side authorization check. The [combined exercise](../tools/service_directory/selection.py) uses fictional inputs and cannot dispatch. / 评审评价方认证、可信时钟、发布撤销与发送端最后一次授权核验。联合实验使用虚构输入，不能派发。 |

See the [module map / 模块导航](MODULES.md) and [review procedure / 评审流程](README.md).
