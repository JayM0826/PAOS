# Current priorities / 当前优先级

2026-12-17 · [Batch 2 / 第二批 #136](https://github.com/JayM0826/PAOS/issues/136) · [Handover / 交接](HANDOVER.md) · [Evidence / 证据](../PROGRESS.md)

The v0.5 integration candidate lives on `codex/batch2-g1-platform` above [#132](https://github.com/JayM0826/PAOS/pull/132). Main was `6c895e7` at intake. The candidate is for review. All 118 system CTS remain `not_run`. / v0.5 集成候选基于 #132，接手时主线为上述提交。候选待评审，118 项系统 CTS 均未运行。

| Priority / 优先级 | Review and next action / 评审与下一步 |
|---|---|
| P0 · G0/G1 | Verify both Linux targets and paired ext4 evidence on the final SHA. Review #133, #134 → #124, #135 → #125 and #128 as distinct changes. The candidate contains their commits. Avoid reapplying them. / 按最终提交核对双架构 Linux 和 ext4 配对证据。分项评审，勿重复移植已纳入的提交。 |
| P0 · WP-011/030 | Review early peer rejection and ordered plan recovery with current grants. A UID identifies the connecting account only. Define the trust boundary for inherited descriptors before widening access. / 评审会话准入、顺序恢复及授权复核。UID 只识别连接账户，扩大权限前须确定描述符转交的信任边界。 |
| P1 · WP-012 | Keep [#126](https://github.com/JayM0826/PAOS/pull/126) proposed. Decide how to reconcile unknown outcomes, revocation and quota with a provider before external effects. Preserve original state for migration tests. / 保留恢复提案。对外执行前确定未知结果、撤销和额度的核对方式，保留迁移原始状态。 |
| P1 · WP-062 | [Offline preparation](../hardware/ports/README.md) precedes board selection, firmware and authorized recovery testing. No physical target has qualified. / 先离线核对资料，再选定板卡及固件，另行授权恢复测试。尚无实机通过验收。 |
| P2 · WP-033/053 | [Reference comparison](../docs/WP-033-DIRECTORY-BINDING.md) covers one synthetic mapping. Specify authenticated ownership, endpoint binding, expiry and revocation before live scheduling. / 仅完成虚构条目离线映射。真实调度前须定义可信归属、端点绑定、有效期和撤销。 |

The [module map / 模块入口](MODULES.md) and [resume protocol / 恢复流程](README.md) apply across sessions. Architecture, identity and storage promotion need owner review. / 跨会话遵循恢复流程。架构、身份与存储进入主线前需负责人评审。
