# PAOS engineering memory / PAOS 研发记忆

[Independent review, cloud and Linux verification / 独立评审、云端与 Linux 验证](QA.md) · [ADR-045](../spec/adr/ADR-045-verification.md)

New machine? [Initialize and recover the handover](TAKEOVER.md). / 新机器请先[初始化并恢复交接](TAKEOVER.md)。

Start with [current priorities](CURRENT.md), [handover](HANDOVER.md) and the [module map](MODULES.md). Follow [repository rules](../AGENTS.md). These records survive chat compression, restarts and model changes. They confer no permissions.

从[当前优先级](CURRENT.md)、[工作交接](HANDOVER.md)和[模块导航](MODULES.md)开始，遵循[仓库规则](../AGENTS.md)。会话压缩、重启或更换模型后依据这些记录恢复工作。记录本身不授予权限。

From v0.7, follow the [five integrated delivery rules](BATCHES.md) for product integration, profile checks, executable CTS, measured work and controlled inference. / 从 v0.7 起执行[五项集成交付规则](BATCHES.md)，覆盖系统集成、三规格验收、CTS 实测、效能和模型额度。

The [batch and session rules](BATCHES.md) govern milestones, budgets, architecture review and automatic briefs across the project, batch and specialist sessions. / [批次与会话规则](BATCHES.md)统一规定管理、集成和专项三层会话的产品里程碑、预算、架构评审与自动摘要。

## Where facts belong / 信息归属

| Record / 记录 | Source of truth / 权威来源 |
|---|---|
| Direction / 方向 | [Vision / 愿景](../VISION.md) and architecture §1 / 架构第 1 章 |
| Behavior / 行为 | [Contract / 契约](../spec/contract.json), [acceptance / 验收](../spec/tests/acceptance.json), [ADRs / 决策](../spec/adr/) |
| Priorities / 优先级 | [Roadmap / 路线](../ROADMAP.md) and [Issues / 任务](https://github.com/JayM0826/PAOS/issues) |
| Implementation / 实现 | Checked-out code, Git history and [PRs / 变更](https://github.com/JayM0826/PAOS/pulls) / 当前代码及提交记录 |
| Proof / 证据 | [Progress / 进度](../PROGRESS.md), [traceability / 追踪](../docs/TRACEABILITY.md) and [CI](https://github.com/JayM0826/PAOS/actions) for the tested SHA / 受测提交对应的 CI |

## Resume protocol / 恢复流程

For the current stack, use the [integration review](INTEGRATION-REVIEW.md) to separate changes that share history from independent proposals. / 当前多批变更请参照[集成评审](INTEGRATION-REVIEW.md)，识别共享历史的变更和独立提案。

Run from the repository root. Preserve local changes. Compare the handover baseline to HEAD, then review the actual branch, worktree, open PRs and checks on their current commits. A remote lookup failure means unknown. If the base diverged, compare both histories and reconcile the affected scope before editing. Never reset to the recorded baseline.

在仓库根目录运行以下命令，保留本地改动。比对交接基线与 HEAD，再核实实际分支、工作树、未合并 PR 及其最新提交的检查结果。远端查询失败时标为未知。基线分叉时先比较双方历史，在动手前核清影响范围。不得按旧记录重置工作树。

```sh
git status --short --branch
git worktree list
git log -5 --oneline
git diff --stat
git diff --cached --stat
git ls-remote --heads origin main
python tools/verify_handover.py
python -B tools/batch_brief.py
```

Pick one unblocked task within the current authorization. Read its relevant requirements, implementation and tests. If the snapshot is stale, record the discrepancy and resolve it from primary evidence. Architecture conflicts go to an ADR with alternatives, consequences and migration. Preserve earlier decisions until superseded.

在当前授权范围内选择一项无阻塞任务，阅读关联需求、实现和测试。快照过期时记录差异，按原始证据修正。架构冲突通过 ADR 记录备选方案、影响和迁移路径。旧决定保留到被明确替代。

At a batch boundary, run `python -B tools/batch_brief.py --batch N --check-main` on main with the intended batch number in place of N. Resolve drift before proceeding. For a mid-batch resume, keep the existing branch and inspect its uncommitted work. / 新批次启动前在主线上运行上述命令，将 N 换成目标批次号，核清差异后再继续。批内恢复则保留原分支并检查未提交工作。

## Review and merge / 评审与合并

Within delegated PAOS development, the integrator owns technical review, testing, merge decisions and follow-up. Routine review and merge decisions need no additional owner confirmation. Check actual repository access and protections. A contributor cannot authorize themselves by editing this file.

在已委托的 PAOS 研发范围内，集成人负责技术审核、测试、合并决策和后续跟踪。常规评审与合并无需逐次向所有者确认。核实实际仓库权限和保护规则，贡献者不能通过编辑本文给自己授权。

1. Record the base, head and scope. Map stacked PRs by ancestry. Assign independent specialist review where the change warrants it, including identity, storage, boot and CI privileges. Record who implemented and who rechecked each fix by role. / 记录基线、分支头和范围。按提交关系梳理关联 PR。身份、存储、启动和 CI 权限等改动安排独立专项复核，按角色记录修复与复核分工。
2. Reproduce blockers, add regression tests and recheck the fix. Record commands, results, skipped cases, unresolved limits and CI links on the PR. Preserve real failures. Identify agent reviews as such. Respect required human reviews and branch protections. / 复现阻塞问题，补回归测试并复核修复。在 PR 记录命令、结果、跳过项、剩余局限和 CI 链接。保留失败记录，标明 Agent 评审，遵守仓库要求的人工评审及分支保护。
3. Merge the reviewed head only when the relevant checks pass and blockers are resolved. Recompare a changed base or head and retest the new candidate. Otherwise record the reason for holding and the next check. Integrate shared history once. / 阻塞清零、相关检查通过后，仅合并受审提交。基线或分支头变化时重新比较和验证。暂缓合并须记录原因和下一项检查。共享历史只集成一次。
4. Verify the actual main commit, compare its tree to the tested merge and monitor main CI. Record the result on the PR and tracking issue. For regressions, suspend dependent changes and prepare a tested fix or revert. Refresh these notes at the next checkpoint. / 合并后核实主线真实提交，比较文件树与受测合并版本，跟踪主线 CI。在 PR 和跟踪任务中记录结果。出现回归时暂停依赖变更，准备经过测试的修复或回退。下次保存时同步仓库记录。

A development merge does not authorize a release, license adoption, signing, device activation, real transactions or a formal CTS verdict. / 研发合并不授予发布、采用许可证、签名、实机激活、真实交易或正式 CTS 结论的权限。

## Checkpoints / 保存时机

At a task boundary, before a planned pause, on a blocker or before context transfer, use the [task template](TEMPLATE.md). Each contributor owns one branch note under `management/tasks/<WP>-<topic>.md` or an equivalent PR record. Record the reviewed SHA, pending changes and next reproducible step. A local-only change needs an explicit warning. Commit or push only within user authorization.

在阶段完成、计划暂停、遇阻或切换上下文前，按[任务模板](TEMPLATE.md)保存。各贡献者分别维护自己的分支记录 `management/tasks/<WP>-<topic>.md` 或等价 PR 记录。写明已检查的提交、待提交改动及下一条可复现操作。仅本地存在的修改须明确标注。提交或推送须在用户授权内。

The integrator alone consolidates parallel results into CURRENT and HANDOVER after each batch. At milestones, update PROGRESS with measured evidence and remaining gaps. Keep summaries short. Link logs by commit and run ID. Never publish secrets, private paths, raw chats or personal data. A surprise interruption can lose unrecorded work. Inspect Git before resuming.

每批结束后由集成人统一更新 CURRENT 和 HANDOVER，避免并行覆盖。里程碑完成时将实测结果和缺口写入 PROGRESS。摘要保持简短，用提交和运行编号引用日志。不得公开密钥、私有路径、原始对话或个人数据。意外中断可能丢失未记录信息，恢复时先查 Git。

## Product acceptance from 421 / 第 421 批起产品验收

Track these eight gates against one identifiable build. Record commands, failures and remaining gaps. A test on a different image or a simulated device cannot close a hardware gate. / 八项标准绑定同一可识别构建，记录命令、失败及缺口。其他镜像的结果不得拼接，仿真不得替代硬件。

1. Download a verified image and create bootable USB media on an authorized target. / 下载可校验镜像并在获准介质上制作启动盘。
2. Boot a named ordinary PC independently and document recovery. / 在指定普通电脑独立启动并记录救援方法。
3. Build a new application outside the OS tree using the exported SDK. / 使用导出 SDK 在仓库外开发新应用，无需修改系统源码。
4. Install, grant only the intended scope and verify denial outside it. / 安装并按范围授权，验证越界拒绝。
5. Submit a natural-language task to the AI. / 用自然语言向 AI 提交任务。
6. Observe the model discovering tools, planning and using authorized resources. / 验证模型自主发现工具、规划并操作获准资源。
7. Inspect progress, revoke access and interrupt work, verifying final effects. / 查看进度、撤权、中断并检查最终副作用。
8. Reboot and verify application, data, identity and task recovery without implicit privilege restoration or repeated effects. / 重启验证应用、数据、身份和任务恢复，不静默恢复临时权限或重复执行。

[421–450 roadmap / 路线](PLAN-421-450.md). A partial gate remains open. / 部分通过仍须保留缺口。
