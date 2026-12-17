# Module map / 模块导航

| Area / 方向 | Start here / 入口 | Work / 工作包 | Check / 验证重点 |
|---|---|---|---|
| Core / 核心 | [Core](../crates/paos-core/) | WP-010 | Replay and quota / 重放与配额 |
| Security / 安全 | [Policy](../crates/paos-policy/) · [Daemon](../crates/paos-local/) | WP-011 | Peer and grant / 对端及授权 |
| Distributed / 分布式 | [Snapshot / 快照](../docs/WP-042-LOCAL-SNAPSHOT.md) | WP-040–042 | Local snapshot only / 仅本地快照 |
| Storage / 存储 | [Pilot](../pilot/) · [Core](../crates/paos-core/) | WP-012 | Recovery / 恢复 |
| Plans / 计划 | [Named plans / 命名计划](../docs/WP-030-LOCAL-PLANS.md) | WP-030 | Prefix and authorization / 顺序与授权 |
| Intelligence / 智能 | [ADR-029](../spec/adr/ADR-029-intelligence.md) · [References / 目录映射](../docs/WP-033-DIRECTORY-BINDING.md) · [Planner / 调度原型](../tools/placement/README.md) | WP-033 | Offline ranking / 离线排序 |
| Platform / 平台 | [Port preparation / 移植准备](../hardware/ports/README.md) · [QEMU](../distribution/qemu/) | WP-062 | Boot and recovery / 启动恢复 |
| SDK and ecosystem / 开发生态 | [SDK](../sdk/) · [ADR-027](../spec/adr/ADR-027-service-discovery.md) | WP-020, WP-053 | Compatibility / 兼容 |
| QA / 质量 | [CTS](../spec/tests/acceptance.json) · [Partial checks / 局部检查](../cts/README.md) · [CI](../.github/workflows/) | G0–G7 | [Traceability / 追踪](../docs/TRACEABILITY.md) |

Consult [priorities / 优先级](CURRENT.md) before claiming work. A path alone does not prove completion. / 领取任务前检查优先级，目录存在不代表实现完成。
