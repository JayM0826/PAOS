# Current priorities / 当前优先级

2026-12-17 · G0/G1 · [Batch #131 / 首批任务](https://github.com/JayM0826/PAOS/issues/131) · [Handover / 交接](HANDOVER.md) · [Evidence / 证据](../PROGRESS.md)

PAOS targets independent boot on hardware. Keep the trusted local simulation, QEMU lab and physical qualification separate. All 118 system CTS remain `not_run`. / PAOS 的目标是在硬件上独立启动。区分本地可信模拟、QEMU 实验与实机验收。118 项系统 CTS 均未执行。

| Priority / 优先级 | Dependency and exit criteria / 依赖及完成条件 |
|---|---|
| P0 · WP-010/011 | [#133](https://github.com/JayM0826/PAOS/pull/133) independently targets main. Review expiry under contention, replay and quota before merge. Shared UID still cannot distinguish applications. / 独立面向主线。合并前复核锁竞争下的授权到期、重放和配额。同 UID 仍无法区分应用。 |
| P0 · WP-012 | [#134](https://github.com/JayM0826/PAOS/pull/134) → #124, then [#135](https://github.com/JayM0826/PAOS/pull/135) → #125. Both include `69f21dc`. Check Linux ext4 and QEMU on each tip. Reconcile #128 with the reviewed base and rerun paired mount tests. / 先评审预留区修复，再同步日志和挂载选项分支。共用提交只集成一次。逐个核验 Linux ext4 和 QEMU，组合后重跑配对测试。 |
| P1 · integration / 集成 | Keep #126 proposed until recovery semantics are reviewed. Compare #127 selectively against [#132](https://github.com/JayM0826/PAOS/pull/132), preserve v0.5 requirements and bilingual evidence. / 恢复语义评审前保留 #126 提案。逐项比较 #127 和 #132，保留 v0.5 要求及双语证据。 |
| P2 · WP-033/053 | Define the mapping for directory, listing and revision, reject cross-directory collisions, then review endpoint identity and revocation. / 明确目录、条目与修订号的映射，拒绝跨目录同名混用，再评审端点身份与撤销。 |

Owner review remains open for architecture, trust and storage changes. Follow [module entry points / 模块入口](MODULES.md). / 架构、信任和存储改动待负责人评审。
