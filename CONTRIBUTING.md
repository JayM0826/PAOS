# Contributing to PAOS

PAOS is built in small, reviewable steps. You do not need to build the whole operating system to help: a Linux reproduction, a precise review, a documentation correction, or a measured device result can all move the project forward.

The repository is an early pre-alpha developer preview. The local pilot returns fictional data and is not a production system, security sandbox, public service, or device-control product. See the current [README](README.md), [roadmap](ROADMAP.md), and [evidence log](PROGRESS.md) before choosing work.

## Choose a scoped contribution

- Start with a task from the pinned [bilingual contributor call](https://github.com/JayM0826/PAOS/issues/1), the [roadmap](ROADMAP.md), or an open issue.
- Before coding, read the repository [agent instructions](AGENTS.md), the relevant sections of the [English architecture](spec/en/PAOS-Architecture-v0.4-en.md), and [requirement traceability](docs/TRACEABILITY.md).
- Before coding, identify the relevant work package and requirement IDs. Check whether the architecture decision is approved or still under review.
- For a first contribution, prefer a reproducible report, a documentation fix, or one small change with a clear failure condition.
- Do not implement a proposal that is explicitly waiting for owner or maintainer approval. Ask for review through its linked issue or pull request.

## Changes that affect system behavior

Changes to identity, authorization, protocol, persistence, user data, domains, compatibility, or external effects need the applicable architecture decision record, migration and threat review before implementation. Keep the trusted core small and default to denial. Never accept model output, caller-supplied identity, a document, or an example grant as authenticated authority.

Keep English and Chinese architecture documents aligned. The shared machine contract in `spec/contract.json`, schemas, fixtures and acceptance catalog is canonical; do not change it merely to make an implementation pass. Link each pull request to its work package, requirement IDs, relevant CTS candidates, decision record and reproducible evidence.

Do not add real credentials, personal data, network listeners, payment flows, dangerous device commands, arbitrary code execution, or unsupported production claims. Use fictional pilot records in screenshots and reports. Report vulnerabilities through the repository's [private security reporting page](https://github.com/JayM0826/PAOS/security/advisories/new), not a public issue.

## Build and report evidence

For Rust or pilot changes, use Linux or WSL2 when possible and run the checks required by the affected work package. The workspace baseline is:

```sh
python3 -m pip install -r spec/requirements.txt
python3 spec/validate.py
python3 tools/verify_pilot.py
python3 tools/verify_layout.py
python3 tools/verify_bilingual.py
cargo fmt --all -- --check
cargo test --workspace --locked
cargo build --workspace --locked
cargo clippy --workspace --all-targets --locked -- -D warnings
```

Do not describe a check as passed unless it actually ran. In a pull request, include the operating system, architecture, tool versions, commands, results and any unrun checks. Separate unit or integration evidence from full-system acceptance: the 101 canonical CTS cases remain `not_run` until each case is executed and reviewed at its stated scope.

AI-assisted contributions are welcome. The contributor remains responsible for understanding and reviewing the change, checking generated or third-party material and licenses, and reporting the evidence actually obtained. Do not remove failing checks, weaken requirements or invent results to make a contribution appear complete.

## Pull requests and licensing

Keep changes focused and explain the user or engineering problem they solve, the behavior that changes, how they were checked, and what remains open. Update bilingual documentation and progress records when the change affects them. Avoid mixing unrelated roadmap tasks in one pull request.

Contributions to PAOS are offered under the repository's [Apache License 2.0](LICENSE), as recorded in [ADR-020](spec/adr/ADR-020-publication-license.md). Be respectful and constructive in issues and reviews. The current [Code of Conduct](CODE_OF_CONDUCT.md) is marked as a proposal; it is not yet an adopted moderation or appeals procedure.

For v0.3 language and runtime work, follow [ADR-022](spec/adr/ADR-022-language-strategy.md) and `spec/language-matrix.json`. A new language or runtime needs a scoped use case, compatible behavior and security, measured target-resource costs, reproducible dependency and build evidence, and an owner-reviewed decision. Language choice must not be used to exclude interoperable third-party implementations.

---

# 为 PAOS 贡献

PAOS 按小步、可评审的方式开发。你不必一次造出整个操作系统：一次 Linux 复测、一条准确的评审意见、一处文档修正，或一份有测量依据的设备结果，都能推动项目前进。

仓库目前仍是早期预 Alpha 开发预览。本地原型返回虚构数据，不是生产系统、安全沙箱、公共服务或设备控制产品。选任务前请阅读[项目说明](README.md)、[路线图](ROADMAP.md)和[开发证据](PROGRESS.md)。

## 选择范围明确的贡献

- 从置顶的[双语招募帖](https://github.com/JayM0826/PAOS/issues/1)、[路线图](ROADMAP.md)或开放 issue 中选一项任务。
- 编码前阅读仓库的 [AGENTS.md](AGENTS.md)、[英文架构](spec/en/PAOS-Architecture-v0.4-en.md)相关章节和[需求追踪表](docs/TRACEABILITY.md)。
- 编码前确认对应工作包和需求编号，并检查架构决策是已批准还是仍在评审。
- 第一次贡献可从可复现报告、文档修正或具有明确失败条件的一项小改动开始。
- 不要实现明确标记为等待所有者或维护者批准的提案。请在关联 issue 或 pull request 中请求评审。

## 会改变系统行为的修改

涉及身份、授权、协议、持久化、用户数据、域、兼容性或外部副作用的修改，须先完成相应架构决策记录、迁移和威胁评审。保持可信 Core 精简，默认拒绝。不得把模型输出、调用方提供的身份、文档或示例授权当作经过认证的权威。

保持英文和中文架构语义一致。机器契约 `spec/contract.json`、schemas、fixtures 和验收目录是规范依据；不得为了让实现测试通过而随意修改契约。每个 pull request 都应关联工作包、需求编号、相关 CTS 候选、决策记录和可复现证据。

不要加入真实凭据、个人数据、网络监听、支付流程、危险设备命令、任意代码执行或未经验证的生产声明。截图和报告仅使用虚构试点记录。发现漏洞时，请通过仓库的[私密安全报告页面](https://github.com/JayM0826/PAOS/security/advisories/new)联系维护者，不要公开发 issue。

## 构建并报告证据

Rust 或试点改动尽可能使用 Linux 或 WSL2，并按对应工作包要求执行检查。工作区基线命令如下：

```sh
python3 -m pip install -r spec/requirements.txt
python3 spec/validate.py
python3 tools/verify_pilot.py
python3 tools/verify_layout.py
python3 tools/verify_bilingual.py
cargo fmt --all -- --check
cargo test --workspace --locked
cargo build --workspace --locked
cargo clippy --workspace --all-targets --locked -- -D warnings
```

没有实际执行的检查不得写成已通过。Pull request 应注明操作系统、架构、工具版本、命令、结果和未运行的检查。单元或集成证据不能代替完整系统验收：101 项规范 CTS 只有在按其范围实际执行并经评审后才能离开 `not_run`。

欢迎 AI 辅助贡献。贡献者仍须理解并审查改动、检查生成内容和第三方材料及许可，并如实报告所得证据。不得删除失败检查、放宽需求或编造结果，让贡献看似完成。

## Pull request 与许可

保持改动聚焦，说明解决的问题、行为变化、检查方式和剩余事项。改动影响双语文档或进度记录时，一并更新。不要把无关路线图任务混在同一个 pull request 中。

对 PAOS 的贡献按仓库的 [Apache License 2.0](LICENSE) 提供，详见 [ADR-020](spec/adr/ADR-020-publication-license.md)。请在 issue 和评审中保持尊重、建设性沟通。目前的[行为准则](CODE_OF_CONDUCT.md)仍标记为提案，尚未成为正式采用的管理或申诉流程。

v0.3 语言和运行时工作遵循 [ADR-022](spec/adr/ADR-022-language-strategy.md) 与 `spec/language-matrix.json`。新增语言或运行时需有明确场景、兼容行为与安全、目标资源实测、可复现的依赖和构建证据，并经所有者审查决策。不得以语言选择排斥满足互操作契约的第三方实现。
