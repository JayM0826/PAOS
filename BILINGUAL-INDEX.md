# PAOS 完整双语研发包 | Complete bilingual developer package

Architecture v0.3 + Developer Starter Kit v0.2.0-docsync. 本次仅双语整理，不是新协议版本或新系统实现。This is a bilingual packaging/localization release, not a new protocol or implementation version.

| 内容 / Content | 中文 / Chinese | English |
|---|---|---|
| 完整架构 / Architecture (35 chapters) | [中文](spec/zh/PAOS-Architecture-v0.3-zh.md) | [EN](spec/en/PAOS-Architecture-v0.3-en.md) |
| 入口 / README | [中文](README.zh-CN.md) | [EN](README.md) |
| 规范说明 / Spec guide | [中文](spec/zh/README.md) | [EN](spec/en/README.md) |
| AI 规则 / AI instructions | [同文件双语 / bilingual](AGENTS.md) | [spec EN](spec/en/AGENTS.md) / [规范中文](spec/zh/AGENTS.md) |
| 变更 / Change logs | [双语](CHANGELOG.md) / [规范中文](spec/zh/CHANGELOG.md) | [bilingual](CHANGELOG.md) / [spec EN](spec/en/CHANGELOG.md) |
| 研发 / Development | [路线图 / Roadmap](ROADMAP.md) | [进展 / Evidence](PROGRESS.md) |
| Codex | [中英文指令 / bilingual](docs/CODEX-START.md) | [Pilot / 原型](docs/PILOT-001.md) |
| 追踪 / Traceability | [中英文](docs/TRACEABILITY.md) | [ADR-021](spec/adr/ADR-021-local-pilot.md) / [ADR-022](spec/adr/ADR-022-language-strategy.md) |
| GitHub & community | [发布 / Publish](docs/GITHUB-PUBLISH.md) · [招募 / Call for contributors](docs/CALL-FOR-CONTRIBUTORS.md) | [贡献 / Contributing](CONTRIBUTING.md) / [治理 / Governance](GOVERNANCE.md) / [安全 / Security](SECURITY.md) / [准则 / Conduct](CODE_OF_CONDUCT.md) |
| 验收 / Acceptance | [89 项中文逐条对照](localization/acceptance.zh-CN.md) | [Canonical test JSON](spec/tests/acceptance.json) |
| 机器契约 / Machine-readable contracts | [双语阅读参考 / bilingual reference](localization/MACHINE-REFERENCE.md) | [contract](spec/contract.json) / [matrix](spec/language-matrix.json) / [evaluation](spec/language-evaluation.json) |
| 代码 / Code | [双语源码及构建说明 / code guide](localization/CODE-GUIDE.md) | [Rust workspace](Cargo.toml) |
| 许可 / Licensing | [中文说明及候选原文 / bilingual guide](licenses/README.md) | [original candidate text](licenses/Apache-2.0.proposed.txt) |
| 校验 / Verification | [双语证据 / bilingual evidence](VALIDATION.txt) | [双语校验 / localization check](tools/verify_bilingual.py) |

所有说明性文档使用中英文成对或同文双语。代码、API 标识、JSON 键、枚举、哈希、命令、版本和官方候选许可证原文不翻译、不复制成两套实现。中文参考与 canonical JSON 的 ID 对应；中文不是独立 wire schema 或可执行授权。All explanatory documents are paired or bilingual; source, commands, machine fields and the original legal text remain single-source. Localized readings never override the machine contracts.

不包含私人商业计划/路演、融资参数、真实凭据、用户数据。No private investor kit, fundraising parameters, credentials or user data is included. License, patent/name clearance and public release await the owner's approval. Rust and full CTS remain unverified/not run. Rust 和完整 CTS 仍未验证/运行。
