# G0/G1 integration review / G0/G1 集成评审

2026-12-18 · [Batch 4 / 第四批 #140](https://github.com/JayM0826/PAOS/issues/140) · [Evidence / 证据](../PROGRESS.md) · [Requirement map / 需求映射](../docs/TRACEABILITY.md)

Review the branches in dependency order. The recorded main commit was [6c895e7](https://github.com/JayM0826/PAOS/commit/6c895e7). All three earlier integration PRs were open drafts without submitted GitHub reviews at intake. Confirm their current heads and reviews before deciding. Git ancestry describes included commits. A later edit can still alter their behavior.

按依赖顺序评审各分支。接手时主线为上述提交，前三份集成 PR 均为开放草稿，尚无正式 GitHub 评审。决策前重新核对各分支当前提交和评审记录。Git 祖先关系说明已纳入哪些提交，后续改动仍可能改变其行为。

| Review in order / 评审顺序 | Compared revisions / 对比范围 | Decision / 待决内容 |
|---|---|---|
| [#132](https://github.com/JayM0826/PAOS/pull/132) | `6c895e7..8c01eed` | Confirm independent system targets, v0.5 intelligence requirements and the development role of hosted tests. / 确认独立系统目标、v0.5 智能需求和宿主测试的研发定位。 |
| [#137](https://github.com/JayM0826/PAOS/pull/137) | `8c01eed..3c294a3` | Review account admission, ordered plan authorization, journal migration and reserved capacity together. / 联合评审账户准入、计划顺序与授权、日志迁移和预留空间。 |
| [#139](https://github.com/JayM0826/PAOS/pull/139) | `3c294a3..5fa4120` | Review inherited sessions (`28cfaf8`), stream read integrity (`c74a95a`), image checks, offline selection and partial evidence. / 评审继承连接、日志读取完整性、镜像核验、离线选型和局部证据。 |
| [Fourth batch / 第四批](HANDOVER.md) | `5fa4120..codex/batch4-g1-readiness` | Check writer rollback, plan isolation, proposed application identity, offline re-selection, directory visibility and image provenance. / 复核写入回滚、计划隔离、应用身份提案、离线重选、目录可见性与镜像来源。 |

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
git ls-remote --heads origin main codex/v05-native-intelligence codex/batch2-g1-platform codex/batch3-g1-conformance codex/batch4-g1-readiness
git merge-base --is-ancestor 3c294a3 5fa4120
git diff --stat 3c294a3..5fa4120
git diff --stat 31d23e2..5fa4120
git diff --stat 5fa4120..codex/batch4-g1-readiness
git log --first-parent --oneline 8c01eed..3c294a3
```

Use `git merge-base --is-ancestor HEAD_TO_TEST 3c294a3` with each recorded SHA. Exit 0 means included, 1 means outside the history. Other errors require checking repository depth and object availability. The full third batch changed 29 files. Its final checkpoint after `31d23e2` changed only three records.

将每个记录的提交代入 `HEAD_TO_TEST` 核对。退出码 0 表示已纳入，1 表示不在祖先链内，其他错误须排查检出深度和提交是否存在。第三批完整差异涉及 29 个文件，其中最后一次交接仅涉及三份记录。

## Owner decisions / 负责人决策

1. **Runtime trust.** Review [ADR-030](../spec/adr/ADR-030-application-identity.md) against WP-002. Identify a trusted source for each sender and decide how to reject transfers or require fresh admission. Keep the current Linux account boundary limited to the mock. / **运行时信任**。结合 WP-002 评审应用身份的可信来源、转交拒绝与重新准入。现有 Linux 账户边界仅限模拟能力。
2. **Storage.** Require a stopped writer during migration. Review ambiguous outcomes, reconciliation ordering, quota and retention before approving #126. Use separate disposable stores for comparisons. Never use an exported snapshot as current authority. / **存储**。迁移期间停写。批准 #126 前先决定结果不明时的处置、核对顺序、额度与留存。比较版本时使用独立临时库。不得把导出快照当作当前授权。
3. **Deployment.** Review [board and recovery requirements](../hardware/ports/WP-062-first-board-review.md) before selecting physical equipment. Live evaluation, transfer, dispatch and settlement need independently verified identities and grants. / **部署**。选择实机前评审板卡与恢复要求。真实评价、传输、派发和结算须有独立核验的身份与授权。

A changed base, squash or rebase requires a fresh comparison and CI on the new revision. Owner review is still pending. No merge, release, physical activation or system CTS verdict follows from this record.

基线变更、压缩提交或变基后须重新比较并在新提交上运行 CI。负责人评审仍待完成。本文不授予合并、发布、实机激活或系统验收通过的权限。
