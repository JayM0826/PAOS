# Public repository release checklist (owner approval required)

This archive is prepared for a Git repository. It has not been pushed or published. Publishing the architecture may disclose IP and affect patent options. Confirm the project is yours to publish (including employer, collaborators, and third-party material); consult counsel as needed before disclosure. No legal determination is implied.

## 1. Decide name, license and governance

- Search GitHub, relevant package registries and trademark records for `PAOS` and the desired repo/org name. No name clearance has been performed. Choose brand/compatibility policy separately from code license.
- Review ADR-020 and ADR-021. Candidate: Apache-2.0 for original source, schemas, tests and architecture text. If choosing a separate documentation license instead, add precise SPDX/file scopes and implementation/patent policy. Review dependency and contributor rights; identify copyright holders without inventing names. Verify Apache patent implications and patent filing strategy. `licenses/Apache-2.0.proposed.txt` is a verbatim local distribution license text, not an applied public license. The manifest license field is a proposal. Before publishing, after approval, copy the approved text to root `LICENSE`, adjust `NOTICE` and docs, record decision and remove draft status as appropriate. Dependencies retain their own licenses. Do not publish with contradictory licensing statements.
- Add real maintainer/contact, security reporting channel, contribution policy and release approval owner. Proposed governance and conduct files are not yet an adopted legal agreement. Publish no private BP, fundraising, vendor quotations, employer data or keys.

## 2. Validate on your development machine

```sh
python -m pip install -r spec/requirements.txt
python spec/validate.py
python tools/verify_pilot.py
python tools/verify_layout.py
cargo generate-lockfile
cargo fmt --all
cargo test --workspace --locked
cargo build --workspace --locked
cargo clippy --workspace --all-targets --locked
```

Review lockfile licenses/vulnerabilities and dependency trust, record actual test outputs in PROGRESS, pin validated toolchain/actions. Check `git status`, all staged text, and scan for secrets and private data. Verify no real data in examples, no private BP, no build artifacts. Do not claim the full PAOS CTS passed. Release an architecture/developer preview only, not a production OS.

## 3. Create and push (after explicit approval)

Create an empty repository under your account/organization on GitHub (private first is reasonable if license, ownership, or tests are unresolved). Do not let GitHub create a competing README/LICENSE. The following commands are examples to run yourself, not an action already taken. Replace `YOUR_ORG` and `YOUR_REPO`.

```sh
# Only after deciding to adopt Apache-2.0 and updating license statements:
cp licenses/Apache-2.0.proposed.txt LICENSE
# From the extracted repository root:
git init -b main
git add .
git diff --cached --stat
git diff --cached --check
git commit -m "Initial PAOS specification and local developer pilot"
git remote add origin https://github.com/YOUR_ORG/YOUR_REPO.git
git push -u origin main
```

Set repo description: `An open, cross-kernel, distributed AI-native operating system built around personal agents, capabilities, tasks and user sovereignty.`

Topics: `operating-system`, `ai-native`, `agent-os`, `personal-agent`, `distributed-systems`, `local-first`, `rust`, `embedded`, `freertos`, `zephyr`.

Enable protected main, required CI, review, no force pushes, secret scanning/dependency alerts where available, private vulnerability reporting, least-privilege maintainers, issue/RFC templates and a documented release policy. Publish a pre-alpha tag only after reviews and real CI results. Keep the shared contract in one repository, not divergent Chinese/English code forks. An official marketplace or hardware purchase must not be required to implement the standard.

---

# 公开仓库发布清单（所有者审批，中文）

归档已准备为 Git 仓库，但未推送/发布。公开架构可能披露 IP、影响专利；确认自己有权公开（雇主、合作者、第三方材料），必要时咨询专业人员。本文件不构成法律判断。

## 1. 名称、许可、治理
- 搜索 GitHub、包注册表、商标记录中的 PAOS 和期望仓库/组织名称；未完成名称清查。品牌/兼容政策与代码许可分开。
- 审查 ADR-020/021：原创代码、Schema、测试、架构文本候选 Apache-2.0。若文档另用许可，明确 SPDX/文件范围及实现/专利政策。审查依赖/贡献者权利、真实权利人、Apache 专利含义及申请策略。`licenses/Apache-2.0.proposed.txt` 是候选原文，不是已授予许可；manifest 许可字段为提案。批准后复制获批原文为根 LICENSE，更新 NOTICE/文档、决策和草案状态。依赖许可独立，消除矛盾声明。
- 补真实维护者/联系人、私密漏洞渠道、贡献政策及发布负责人；治理/行为准则尚未正式采用。勿公开私人 BP、融资、报价、雇主资料或密钥。

## 2. 在开发机验证
执行英文部分完整命令，并额外运行 `python tools/verify_bilingual.py`。审查锁文件许可/漏洞/依赖信任，记录真实输出并锁定工具链/actions。检查 git status、暂存文本、秘密与隐私。示例无真实数据、无私人 BP、无构建产物；不声称完整 CTS 通过。仅发布架构/开发预览。

## 3. 获批后建立并推送
在 GitHub 建空仓库（权属/许可/测试未决时可先私有），不要生成冲突 README/LICENSE。英文部分 git 命令为自行执行的示例，未实际推送；替换 YOUR_ORG/YOUR_REPO，许可批准后才复制 LICENSE。项目简介：以个人 Agent、能力、任务及用户主权为核心的开放、跨内核、分布式 AI 原生操作系统。Topics 使用英文部分所列标识。

保护 main、强制 CI/审查、禁止强推、启用可用的秘密扫描/依赖告警、私密漏洞报告、最小维护权限、issue/RFC 和发布政策。真实 CI/审查后才发布 pre-alpha tag。共享契约单仓维护，不建分叉语言代码库；兼容实现不要求官方商店或硬件。
