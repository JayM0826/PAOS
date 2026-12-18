# Task handover / 任务交接模板

Fill in both languages. Replace every field, giving a reason where inapplicable. / 中英文填写各项，不适用时说明原因。

Example budget record · planned 3 tasks and 4 agents, used 2 tasks and 3 agents at peak, usage cost unknown, hardware checks inapplicable to a documentation change. / 预算记录示例 · 计划 3 项任务、4 个子 Agent，实际完成 2 项、峰值并发 3 个，额度消耗未知，纯文档变更无需实机检查。

- Date, owner, branch, reviewed SHA, PR or issue / 日期、负责人、分支、受测提交、PR 或任务
- Goal, non-goals, Gate, WP, REQ, CTS, ADR / 目标、非目标、阶段与规范关联
- Batch, session role, file ownership, task limit and stop condition / 批次、会话角色、文件归属、任务限额与停止条件
- User scenario, starting point, demonstration steps, expected change and negative case / 用户场景、起点、演示步骤、预期变化与反例
- Planned and actual budget, agent peak, investigation count and deferred scope / 计划与实际预算、并发峰值、排查次数与暂缓范围
- Architecture fit, evidence, reviewer role and conflicts or ADR / 架构一致性、证据、评审角色与冲突或 ADR
- Changed files, uncommitted work, dependencies / 变更文件、未提交工作与依赖
- Decisions, alternatives, migration, rollback / 决策、备选方案、迁移和回退
- Commands, platform, versions, exit codes, evidence links / 命令、平台、版本、退出码及证据链接
- Failed attempts, skipped checks, blockers, risks / 失败尝试、未测项、阻塞与风险
- Next command, expected result, pending owner decision / 下一条命令、预期结果及待决事项
- Demonstration verdict and evidence level, handover check and next owner / 演示结论与证据层级、交接检查和下一负责人

Specialists return this record on their PR or task. The integrator follows the [batch rules](BATCHES.md) and updates [HANDOVER](HANDOVER.md). Preserve the nine fields under Next batch for automatic generation. / 专项人员将本记录交回 PR 或任务，集成人按[批次规则](BATCHES.md)更新[集成交接](HANDOVER.md)，保留下一批九项字段以便自动生成摘要。
