# ADR-068 · Remember how to respond to a document edit / 记住文档修改时的处理偏好

[Reviewed proposals / 提案审核](ADR-066-plan-review.md) · [Replanning / 重规划](ADR-067-goal-replanning.md) · [Plan / 计划](../../management/PLAN-391-400.md) · [Evidence rules / 证据规则](../../management/BATCHES.md)

Apply REQ-009, REQ-010, REQ-012 and REQ-019 in the trusted local Full domain. Preserve the existing canonical contracts and formal CTS status. / 在可信本地 Full 域应用 REQ-009、REQ-010、REQ-012 与 REQ-019。保持现有规范契约与正式 CTS 状态。

## Decision / 决策

Separate what the user wants remembered, what may run now and what has already happened. For example, a user can ask for a survey when a document changes, allow one memory reading and later remove the preference while retaining the receipt.

分别处理用户希望记住的偏好、当前获准执行的动作和已经发生的事实。例如，用户可以要求在文档变化时巡检，允许一次内存采样，随后删除偏好并保留操作回执。

| State / 状态 | Scope / 范围 | After restarting / 重启后 |
|---|---|---|
| Preference / 偏好 | Actor, generation, existing document, goal type, enabled state, revision and goal reference / 主体、代次、已有文档、目标类型、启用状态、版本与目标引用 | Validate and recover from the same domain volume / 在同一域卷校验并恢复 |
| Armed action / 待触发动作 | One session, one explicit grant, one eligible observation / 当前会话，一项显式授权，一次符合条件的观测 | Clear the trigger even if the grant has uses left / 即使授权有余次也清除待触发动作 |
| Goal, grants and receipts / 目标、授权和回执 | Existing domain rules and task history / 既有域规则与任务历史 | Reconcile separately, never retry uncertain work / 分别核对，未决不重试 |

### Lifecycle / 生命周期

1. **Remember / 记住** · Only the operator can set, inspect or remove the preference. Use an existing file and a supported goal. Keep document contents, model transcripts and credentials out of this record. The rule cannot confer authority. / 仅操作员可设置、查看或移除偏好。必须选择已有文件与受支持的目标。偏好记录不保存文档正文、模型对话或凭据。规则不能授权。
2. **Observe / 观测** · A successful edit of a watched file can create a goal preview. Use the same domain writer. When an unfinished goal becomes stale, expose the changed revision for review. Never silently transfer a file grant to a new revision. / 受关注文件成功修改后可创建目标预览。复用域写入者。未完成目标过时时展示变更版本供复核，禁止将文件授权悄然转给新版本。
3. **Act once / 单次执行** · With `memory arm`, allow at most the initial `memory.read` of an audit or survey. Check the actor, generation, grant scope, validity and balance at execution. Use the existing Core intent, debit and receipt path. No automatic inspection, protection, online call or repeated execution. / 通过 `memory arm` 最多允许一次审计或巡检的首步内存采样。派发时核对主体、代次、授权范围、有效性与余次，复用 Core 意图、扣次及回执路径。不自动检查文件、加锁、联网或重复执行。
4. **Review / 复核** · Treat `memory suggest` as advice about a particular revision. A `recheck` proposal calls for retaining a valid sample and checking the new revision. A `stop` proposal advises halting. Neither label issues commands or grants. For a changed survey the operator must review the revision, explicitly replan and supply fresh file grants. / `memory suggest` 仅提供指定版本的建议。`recheck` 建议保留有效采样并重查新版，`stop` 建议停止。标签不执行命令、不授权。巡检输入变化后，操作员须核对版本，显式重规划，再提供新版文件授权。
5. **Control / 控制** · Pause to stop future triggers. Resume without rearming. Forget removes the preference. Actor rotation clears preferences tied to the old generation. Use explicit goal cancellation and grant revocation for outstanding work and access. Removing a preference neither erases past receipts nor guarantees physical erasure of older journal slots or backups. / 暂停可停止后续触发。恢复时不重新预置动作。遗忘删除偏好，主体轮换时清除旧代次的偏好。已有任务与权限须另行取消目标和撤权。删除偏好不会抹去历史回执，也不保证物理擦除旧日志槽或备份。

## Recovery and evidence / 恢复与证据

Read pre-extension volumes without requiring preferences. Keep a private offline backup before writing new fields. An older reader may reject the extended record. Do not strip records or roll back live grants to force compatibility. On interruption, inspect saved state, bindings and receipts before any further step. / 允许读取没有偏好的旧卷。写入扩展字段前保留私有离线副本。旧版可能拒绝扩展记录。不得删除记录或回滚在用授权以强行兼容。中断后先检查保存状态、绑定和回执，再决定是否继续。

Use a fixed public scenario for approved model trials. No document or live inventory leaves the domain through this feature. A relayed suggestion cannot prove its source. Keep offline replay, an independent model session, a provider trial and guest activity distinct. Report three-profile reconnect tests separately. They cannot establish that the preference or its grant moved to another device.

获准的模型试验采用固定公开场景。本功能不向外传输文档或实时清单。转交建议无法自证来源。隔离复现、独立模型会话、供应商试验及来宾行为分别记录。三规格重连测试单列，不能据此断言偏好或授权已转移到其他设备。
