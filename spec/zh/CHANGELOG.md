## 草案补充 · 2026-12-17

- 第 8.1 节和第 17 章新增 [WP-053 / ADR-027](../adr/ADR-027-service-discovery.md#zh) 供评审。八项候选操作与只读示例独立于 v0.3 的 134 项正式方法目录，运行时行为不变。

# v0.3（2026-12-08）

- 保留 v0.2 全部 30 章、REQ-001–063、CTS-001–073；新增 §31–35、REQ-064–078、CTS-074–089。
- ADR-022 语言战略（ADR-021 保留给 Starter Kit 原型）；48 模块与 10 项语言评估计划、跨语言 SDK/IDL 与 AI 工程质量标准。
- 134 语义 API、21 DTO 类型、65 示例记录不变；核心 schema 0.1、扩展 schema 0.2 不变。无 wire 变更或生产实现承诺。
- 原 G0–G7 / V0–V4 保持；WP-003 为新工作包，Rust 编译、实测、所有系统 CTS 与语言评估仍待执行。两语言同步静态校验。

---

# v0.2 变更记录

- 保留 REQ-001–041 与核心记录 schema 0.1；新增 REQ-042–063 和第25–30章，并修订前24章。
- 产品：高性价比助理机切入、高端可选、长期替代 Android/iOS；档位与 Profile 分离。
- 平台：SAL，Compute/Storage/Component Manager，条件性 MUST，完整可卸载生命周期。
- 扩展 schema 0.2：component_manifest、deployment、removal_plan、compute_job、communication_policy。
- 通信：原生能力、手动入口、E2EE/出口、兼容与授权桥接。
- 开放：公开参考实现/SDK/CTS、社区治理、多商店、许可证待决。
- 迁移：旧核心结构可读；新 Full 必需特性需独立验证，不自动赋予安全能力；重新验证组件与授权，保留用户资产。
- 未完成：完整 RPC/密码协议、真实组件管理、原生通信、生产 BSP、BOM、许可证及社区实际发布、运行 CTS。ADR-015–020 为新增待决设计。
