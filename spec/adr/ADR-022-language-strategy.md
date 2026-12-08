# ADR-022: Language and runtime strategy

- Status: proposed, pending maintainer approval and measured comparison; does not replace ADR-021 local mock.
- Related: ADR-001/006/007/009/012/017/020/021, REQ-064–078, CTS-074–089, G0–G7.

## Decision

Prefer Rust/SQL for trusted reference Full/Linux Edge Core, C for Micro, Python for first reference harness/data/evaluation, and TypeScript for second harness, SDK and ordinary transaction UI. Introduce C++/Go/Java/Dart and others on evidence. Security-sensitive consent uses an independent trusted path. Languages, runtimes and component installation/removal are decoupled; interfaces, states, authority and tests are shared. Any third-party language may integrate if it satisfies the same contracts, security and compatibility, without adopting the official toolchain.

## Rationale and alternatives

AI generation speed is not runtime performance, correctness or security. Rust types/ownership aid review but unsafe/FFI and business logic need rigorous tests. Go simplifies network development but measure GC/RSS/tail latency. Python and TypeScript support fast extension but require isolation. C reuses RTOS/drivers; Rust Micro depends on target support and CTS. Avoid all-Rust, all-Python/TS or introducing every language at once. Reuse mature interpreters, drivers and security libraries.

## Consequences and closure criteria

First execute WP-001 Rust compile/tests/lockfile; WP-002 finalizes IDL/authority matrix and SDK design; WP-003 preregisters experiments using `language-evaluation.json`. Results are not run. Approve baseline after functional, security, recovery, resource and maintenance evidence. Changes require separate ADR, migration, rollback and CTS. This revision does not freeze wire protocol, runtime schemas, prior authority, licensing or security certification. See §§31–35 and the complete matrix.

---

# ADR-022：语言与运行时战略

- 状态：proposed，待维护者批准及实际比较证据；不变更 ADR-021 本地模拟原型。
- 关联：ADR-001/006/007/009/012/017/020/021，REQ-064–078，CTS-074–089，G0–G7。

## 决策

官方参考实现以 Rust/SQL 为可信 Full/Linux Edge Core，C 为 Micro，Python 为首个参考 Harness、数据及评估，TypeScript 为第二 Harness、SDK 与普通事务 UI。C++/Go/Java/Dart 等按实际需要接入。安全关键确认使用独立可信路径。语言、运行时、组件的安装与卸载相互解耦；接口、状态、权限和测试统一。所有第三方语言均可在满足同一契约、安全及兼容性条件时接入，不强制使用官方工具链。

## 理由及替代

AI 生成速度不是运行时性能、正确性或安全性；Rust 类型/所有权有助审查，但 unsafe/FFI、业务逻辑仍需严格测试。Go 简化网络服务研发但须实测 GC/RSS/尾延迟；Python 与 TypeScript 适合快速扩展但必须隔离。C 复用 RTOS/驱动，Rust Micro 由目标支持和 CTS 决定。避免全 Rust、全 Python/TS 或一开始引入所有语言。复用已有解释器、驱动和安全库。

## 后果与关闭条件

先完成 WP-001 现有 Rust 实际编译、测试和锁定；WP-002 冻结 IDL/授权矩阵并设计 SDK；WP-003 按 `language-evaluation.json` 预注册实验。所有结果目前未运行。待功能、安全、恢复、资源和维护证据齐全后批准语言基线；如改变参考选型，另立 ADR、迁移、回滚与 CTS。协议、运行时 Schema、既有权限、许可证和安全认证均未因本次增补自动冻结。完整模块矩阵及细节见 §31–35。
