# Contributing (proposed)

Start from `README.md`, `AGENTS.md`, `ROADMAP.md` and the relevant spec sections. Pick a scoped work package, open an issue, state which REQ and CTS it addresses, and submit a small PR. Changes to security, protocol, identity, ownership, persistence or compatibility require an ADR with migration and threat review. Both language versions and shared machine contract must remain consistent. No unreviewed expansion of authority, unsafe code, unbounded resources or fake feature flags.

Run static checks, format and compile the workspace, run Rust unit/integration tests and report exact environment/versions plus remaining failures. The 89 canonical acceptance cases stay `not_run` until their full behavior is demonstrated. AI-assisted contributions are welcome, but the contributor must review generated code, disclose relevant generated/third-party material, comply with licenses, and own test results.

Review and accept a formal contribution/rights policy after the project owner selects the license (ADR-020); do not presume DCO/CLA or patent commitments before adoption. Be respectful, avoid personal data in issues, and use the private security channel for vulnerabilities.

For v0.3 language choices, follow ADR-022 and the module matrix. A new language or runtime needs a scoped use case, equivalent compatibility/security, measured cost/resource evidence, independent lock/build/tests, and owner-reviewed ADR; do not treat language as an admission restriction for interoperable third-party components.

---

# 贡献指南（草案）

先阅读 README、AGENTS、ROADMAP 和相关规范。选择限定 WP，建 issue，说明 REQ/CTS 并提交小 PR。安全、协议、身份、所有权、持久化及兼容变更需 ADR、迁移及威胁审查；双语和共享契约一致。禁止未经审查扩权、不安全代码、无限资源或假特性。

执行静态校验、格式化、编译、Rust 单元/集成测试，报告环境/版本/剩余失败。89 项 CTS 仅实际证明完整行为才可修改 not_run。欢迎 AI 贡献，贡献者负责审查生成代码、披露相关生成/第三方材料、遵守许可及承担测试责任。

所有者选许可（ADR-020）后再审查采用正式贡献/权利政策；不得预设 DCO/CLA 或专利承诺。尊重他人、不在 issue 放个人信息，漏洞走私密渠道。

v0.3 遵循 ADR-022 和模块矩阵。新增语言/运行时需限定场景、等效兼容和安全、实际成本/资源、独立锁定/构建/测试、经批准的 ADR；第三方互操作不受语言限制。
