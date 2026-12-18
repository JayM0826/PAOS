# G0/G1 integration review / G0/G1 集成评审

[Batch 5 / 第五批 #142](https://github.com/JayM0826/PAOS/issues/142) · 2026-12-18 · [Evidence / 证据](../PROGRESS.md) · [Requirements / 需求](../docs/TRACEABILITY.md)

**Review the [whole candidate](https://github.com/JayM0826/PAOS/compare/6c895e7...codex/batch5-g1-integration) against main, then inspect the [batch 5 changes](https://github.com/JayM0826/PAOS/compare/85c5930...codex/batch5-g1-integration) separately.** The candidate descends from #141 and targets main directly. The four earlier PRs retain their bases. At intake all four were open drafts with no submitted reviews. Recheck the heads before any decision.

**先对照主线看[整体候选](https://github.com/JayM0826/PAOS/compare/6c895e7...codex/batch5-g1-integration)，再单独看[第五批增量](https://github.com/JayM0826/PAOS/compare/85c5930...codex/batch5-g1-integration)。** 候选继承 #141 的提交历史，评审直接面向主线。前四份 PR 的基线保持原样。接手时四份 PR 都是开放草稿，尚无正式评审。决策前请再次核对各分支的最新提交。

| Review in order / 评审顺序 | Compared revisions / 对比范围 | Decision / 待决内容 |
|---|---|---|
| [#132](https://github.com/JayM0826/PAOS/pull/132) | `6c895e7..8c01eed` | Confirm independent system targets, v0.5 intelligence requirements and the development role of hosted tests. / 确认独立系统目标、v0.5 智能需求和宿主测试的研发定位。 |
| [#137](https://github.com/JayM0826/PAOS/pull/137) | `8c01eed..3c294a3` | Review account admission, ordered plan authorization, journal migration and reserved capacity together. / 联合评审账户准入、计划顺序与授权、日志迁移和预留空间。 |
| [#139](https://github.com/JayM0826/PAOS/pull/139) | `3c294a3..5fa4120` | Review inherited sessions (`28cfaf8`), stream read integrity (`c74a95a`), image checks, offline selection and partial evidence. / 评审继承连接、日志读取完整性、镜像核验、离线选型和局部证据。 |
| [#141](https://github.com/JayM0826/PAOS/pull/141) | `5fa4120..85c5930` | Check writer rollback, plan isolation, proposed application identity, offline re-selection, directory visibility and image provenance. / 复核写入回滚、计划隔离、应用身份提案、离线重选、目录可见性与镜像来源。 |
| [Batch 5 / 第五批](https://github.com/JayM0826/PAOS/issues/142) | `85c5930..codex/batch5-g1-integration` | Recheck receipt ownership, skipped writes, the offline directory clock, ISO file contents and the blocked PC packet. / 检查回执归属、跳过写入、离线目录时钟、镜像内文件与仍阻塞的 PC 材料。 |

## Evidence at intake / 接手时的证据

Main `6c895e7` was an ancestor of `85c5930`. The complete difference was **338 commits and 126 files**. Counts below include merged history. File counts overlap. GitHub returned 15 completed workflows with 58 successful jobs at the four recorded heads. Each link shows passed jobs over jobs reported. The #132 push returned one workflow. Its PR ran both.

主线 `6c895e7` 是第四批提交 `85c5930` 的祖先，整体相差 **338 个提交、126 个文件**。下表提交数含合并历史，文件数有重叠。GitHub 在四个记录版本共返回 15 条已完成工作流，58 个作业全部通过。链接标注通过数与作业总数。#132 的推送只返回一条工作流，其 PR 有两条。

| PR | Commits / 提交 | Files / 文件 | Push / 推送 | PR / 合并测试 |
|---|---:|---:|---|---|
| #132 | 8 | 74 | [4/4](https://github.com/JayM0826/PAOS/actions/runs/50116452630) | [4/4](https://github.com/JayM0826/PAOS/actions/runs/50116472017) [2/2](https://github.com/JayM0826/PAOS/actions/runs/50116471504) |
| #137 | 308 | 47 | [6/6](https://github.com/JayM0826/PAOS/actions/runs/50124554212) [2/2](https://github.com/JayM0826/PAOS/actions/runs/50124554189) | [6/6](https://github.com/JayM0826/PAOS/actions/runs/50124625629) [2/2](https://github.com/JayM0826/PAOS/actions/runs/50124625623) |
| #139 | 10 | 29 | [6/6](https://github.com/JayM0826/PAOS/actions/runs/50177682594) [2/2](https://github.com/JayM0826/PAOS/actions/runs/50177682632) | [6/6](https://github.com/JayM0826/PAOS/actions/runs/50177690097) [2/2](https://github.com/JayM0826/PAOS/actions/runs/50177690203) |
| #141 | 12 | 44 | [6/6](https://github.com/JayM0826/PAOS/actions/runs/50185142910) [2/2](https://github.com/JayM0826/PAOS/actions/runs/50185142886) | [6/6](https://github.com/JayM0826/PAOS/actions/runs/50185258463) [2/2](https://github.com/JayM0826/PAOS/actions/runs/50185258403) |

- #137 adds `time` parsing for event timestamps and Linux `nix` features for ext4 allocation, locks, filesystem checks and effective UID. Inspect [Core dependencies](../crates/paos-core/Cargo.toml) and the [lockfile](../Cargo.lock) together. Batch 5 keeps the same dependencies and pilot schema. / 第二批加入事件时间解析及 Linux 文件预留、锁、文件系统和有效用户检查所需的依赖。结合依赖声明和锁文件评审。第五批沿用原依赖与试点数据库结构。
- [Linux](../.github/workflows/ci.yml) and [QEMU](../.github/workflows/qemu-boot.yml) jobs request read access to repository contents and disable persisted checkout credentials. Review the build scripts and upload paths with their workflows. Only the live job has ISO bytes. / 两条工作流仅申请仓库内容读取权限，检出时禁用凭据持久化。结合工作流评审构建脚本与归档路径，只有现场作业持有 ISO 字节。

## Overlapping changes / 重叠变更

These exact heads were ancestors of both `3c294a3` and `5fa4120`. Inspect the combined result in #137 before considering any separate action on older PRs. Reapplying changes may duplicate work or restore obsolete behavior.

以下提交均为第二批和第三批候选的祖先。处置较早 PR 前先审查第二批整合后的结果。重复移植可能造成重复变更或恢复过时行为。

| Earlier work / 早期工作 | Included heads / 已纳入提交 |
|---|---|
| G1 admission / 准入 | [#133](https://github.com/JayM0826/PAOS/pull/133) `3311a7e` |
| Reserved storage and preflight / 存储预留与预检 | [#124](https://github.com/JayM0826/PAOS/pull/124) `b334ad8` · [#134](https://github.com/JayM0826/PAOS/pull/134) `23e6100` |
| Event journal and preflight / 事件日志与预检 | [#125](https://github.com/JayM0826/PAOS/pull/125) `f79bbad` · [#135](https://github.com/JayM0826/PAOS/pull/135) `2ff63e7` |
| Paired ext4 runs / 配对挂载实验 | [#128](https://github.com/JayM0826/PAOS/pull/128) `c22b72b` |

[#126](https://github.com/JayM0826/PAOS/pull/126) at `99587da` and [#127](https://github.com/JayM0826/PAOS/pull/127) at `8fffc8f` were outside both histories. Review the outbox design separately. Compare the earlier documentation with current product and contributor guidance before reusing any part.

上述两份变更均不在第二、三批的祖先链内。外部执行意图与结果恢复方案须独立评审。旧文档的内容须与现行产品定位和贡献指南核对后再决定是否采用。

## Recheck / 重新核对

```sh
git ls-remote --heads origin main codex/v05-native-intelligence codex/batch2-g1-platform codex/batch3-g1-conformance codex/batch4-g1-readiness codex/batch5-g1-integration
git rev-list --left-right --count 6c895e7...85c5930
git diff --shortstat 6c895e7..85c5930
git log --first-parent --oneline 8c01eed..3c294a3
git diff 8c01eed..3c294a3 -- Cargo.lock crates/paos-core/Cargo.toml
git diff 6c895e7..HEAD -- .github/workflows
git diff --stat 85c5930..HEAD
git diff --check 6c895e7..HEAD
```

Use a full checkout of the candidate. Check each recorded SHA with `git merge-base --is-ancestor HEAD_TO_TEST 3c294a3` and repeat against `HEAD`. Exit 0 means included, 1 outside the history. Other errors require checking the checkout and object availability.

在完整检出的候选分支上，将每个记录的提交代入 `HEAD_TO_TEST`，分别核对第二批和当前候选。退出码 0 表示已纳入，1 表示不在祖先链内，其他错误须检查检出深度与提交是否存在。

## Integration decision / 集成决策

Use [#143](https://github.com/JayM0826/PAOS/pull/143) as the single integration path for #124, #125, #128, #132–135, #137, #139 and #141. The reviewed heads were ancestors of `84372f9`. Preserve history, recheck the final head against main and record the actual merge and CI on #143 and #142. Follow the [review procedure](README.md) if either side changes.

通过 [#143](https://github.com/JayM0826/PAOS/pull/143) 一次集成上述十份 PR。评审时各提交均为 `84372f9` 的祖先。保留历史，核对最终提交和主线，在 #143 与 #142 记录真实合并和 CI 结果。任一端变更时按[评审流程](README.md)复核。

### Independent changes / 独立变更

These twelve heads are outside the candidate. All require reconciliation with the current base before reuse. The table records a source review only. / 以下十二份变更均在候选历史之外。复用前须与最新主线核对差异。下表只记录源码评审。

| PR and head / 提交 | Disposition and next verification / 处置与后续验证 |
|---|---|
| #108 `6bab55f` | Port the action pins separately. Verify upstream commits and rerun Linux, Micro and QEMU after the major version changes. / 单独移植工作流依赖固定，核验上游提交，大版本升级后重跑三套工作流。 |
| #122 `3d1e2a8` | Keep the Micro rounding fix separate. Check values around ±0.005, rounding mode and common vectors on host and both emulators. / 单独验证 Micro 舍入修复，在宿主与两种仿真中核对临界值、舍入模式和共享向量。 |
| #120 `7d548e5`, #126 `99587da` | Align retry rules with current WP-002 and the pilot-3 journal. Resolve unknown outcomes, revocation, encryption, quotas and retention before runtime work. / 按当前 WP-002 与 pilot-3 日志核对重试矩阵。实现前明确结果不明、撤权、加密、配额和留存。 |
| #101 `41faaee`, #121 `f36fad4` | Reconcile overlapping evaluation designs, especially B02 cancellation and B04 pinned SQLite builds. Keep the trials unrun. / 合并整理重复的评估设计，重点核对 B02 取消与 B04 固定构建，保留未运行状态。 |
| #14 `edb170b`, #25 `8e7b3ac`, #57 `a495f41` | Preserve the design proposals. Check removal tombstones, sensor recovery and signed rollback against current interfaces before implementation. / 保留设计提案。实施前复核组件移除墓碑、传感器恢复与签名回退的现行接口。 |
| #83 `3a932a7`, #109 `36e8983`, #127 `8fffc8f` | Avoid applying earlier reserve and README text over current evidence. Reconcile any remaining design limits, diagram and contributor links individually. / 保留现有存储与 README 证据，逐项核对旧稿尚有价值的设计边界、示意图和贡献指南链接。 |

## Remaining technical decisions / 后续技术决策

1. **Runtime trust.** Review [ADR-030](../spec/adr/ADR-030-application-identity.md) against WP-002. Identify a trusted source for each sender and decide how to reject transfers or require fresh admission. Keep the current Linux account boundary limited to the mock. / **运行时信任**。结合 WP-002 评审应用身份的可信来源、转交拒绝与重新准入。现有 Linux 账户边界仅限模拟能力。
2. **Storage.** Require a stopped writer during migration. Review ambiguous outcomes, reconciliation ordering, quota and retention before approving #126. Use separate disposable stores for comparisons. Never use an exported snapshot as current authority. / **存储**。迁移期间停写。批准 #126 前先决定结果不明时的处置、核对顺序、额度与留存。比较版本时使用独立临时库。不得把导出快照当作当前授权。
3. **Deployment.** Review [board and recovery requirements](../hardware/ports/WP-062-first-board-review.md) before selecting physical equipment. Live evaluation, transfer, dispatch and settlement need independently verified identities and grants. / **部署**。选择实机前评审板卡与恢复要求。真实评价、传输、派发和结算须有独立核验的身份与授权。

A development merge leaves the above decisions open. Physical activation, release and system CTS require separate evidence. / 研发合并保留以上待决事项。实机激活、发布和系统验收各需单独证据。
