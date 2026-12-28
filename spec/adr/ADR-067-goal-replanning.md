# ADR-067 · Replan a changed document / 文档变更后的重规划

[Resident goals / 常驻目标](ADR-064-resident-goals.md) · [Review / 审核](ADR-066-plan-review.md) · [Plan / 计划](../../management/PLAN-381-390.md) · [Evidence rules / 证据规则](../../management/BATCHES.md)

Apply REQ-009, REQ-010, REQ-012 and REQ-019 in a trusted local Full domain. Keep the canonical contracts and formal CTS status unchanged. / 在可信本机 Full 域应用 REQ-009、REQ-010、REQ-012 与 REQ-019。规范契约和正式 CTS 状态保持不变。

## Decision / 决策

Use the existing durable goal, task receipts and domain writer. Session proposals from ADR-066 still expire on restart. For a durable goal, the operator chooses the actor, goal and document. Local rules derive the dependency order. No model call or automatic approval is required. / 复用持久目标、任务回执及域写入者。ADR-066 会话提案仍在重启时失效。持久目标由操作员选择主体、目标和文档，本地规则推导依赖顺序，无需模型调用或自动批准。

| Goal / 目标 | Ordered operations / 有序操作 | Fact retained on revision change / 换版时可保留的事实 |
|---|---|---|
| `audit` | Sample memory, inspect / 内存采样、检查 | Completed memory sample / 已完成的内存采样 |
| `guard` | Inspect, protect / 检查、保护 | None / 无 |
| `survey` | Sample memory, inspect, protect / 内存采样、检查、保护 | Completed memory sample / 已完成的内存采样 |

A retained sample means the goal obtained one measurement. It does not describe current free memory after a restart. A protection receipt describes the service-local lock at execution. / 保留采样表示目标已取得一次测量，无法代表重启后的当前可用内存。保护回执说明执行当时本服务的写保护状态。

1. **Step / 单步** · Under the domain lock, `goal step ID G` checks the next required action and the operator-supplied grant. Check actor, generation, scope, current revision, remaining uses, expiry and revocation. Commit intent and debit together. Advance only on a verified receipt. Reject competing queued execution. / 在域锁内，`goal step ID G` 核对下一步与操作员提供的授权，检查主体、代次、范围、当前版本、余次、有效期和撤销状态。意图和扣次一同提交，核实回执后再推进。拒绝与排队任务争用。
2. **Changed dependency / 依赖变化** · Stop the stale goal. The operator compares `goal show` with `resource list` and explicitly requests `goal replan ID VERSION`. Accept only the current, strictly newer revision of the same document for the same actor generation on an idle preview or paused goal. Reject stale requests, completed, cancelled or uncertain work. / 旧目标停止推进。操作员对照 `goal show` 和 `resource list` 后显式请求 `goal replan ID VERSION`。仅接受同一主体代次、同名文档当前且更高的版本，目标须是空闲的预览或暂停状态。拒绝过时请求、已完成、已取消及未决工作。
3. **Recompute / 重算** · Keep valid progress in `tasks`. Preserve superseded inspection IDs in the optional `superseded` list and keep their original task, revision, grant and debit. Derive remaining steps from the retained prefix. A new inspection must precede protection. Replanning issues no grants and consumes none. Existing file grants cannot follow a changed revision. / 在 `tasks` 保留有效进度。可选的 `superseded` 列表记录失效的检查任务号，保留原任务、版本、授权及扣次。根据保留的前缀推导剩余步骤，重新检查后才能保护。重规划不签发也不消耗授权，旧文件授权不能随版本迁移。
4. **Recover / 恢复** · On reopen validate task ownership, ordering, grant bindings and revision history. Reject inconsistent state. Reconcile receipts before resuming with matching grants. Preserve uncertainty on a lost acknowledgement. Never retry automatically. / 重开时校验任务归属、顺序、授权绑定和版本历史，拒绝不一致状态。核对回执后凭匹配授权恢复。确认丢失时保留未决状态，禁止自动重试。

## Compatibility and limits / 兼容与限制

Keep an offline private copy before writing new history. Existing goals without `superseded` must remain readable. An older reader that rejects extended goals requires the pre-change copy. Never strip history to force compatibility or roll back a live authorization ledger. / 写入新历史前保留离线私有副本。须兼容未含 `superseded` 的已有目标。旧读取器拒绝扩展目标时使用变更前副本。禁止删除历史强制兼容或回滚在用授权账本。

Only the trusted operator may query `resource status process`, `resource status network` and `resource status device`. Bound observations to this process and aggregate counts. Expose no process control, remote probes, device writes, identifiers or general filesystem access. An unavailable source must not imply zero resources. / 仅可信操作员可查询 `resource status process`、`resource status network` 和 `resource status device`。限定本进程与汇总计数，不开放进程控制、远端探测、设备写入、标识符或通用文件系统访问。数据源不可用时不得推断资源为零。

The external SDK may preview the next command. Only the operator issues grants and submits changes. Test package upgrade and isolation separately. A3 evidence must name the exact path, intervention and first missing proof. / 仓外 SDK 可预览下一条命令，由操作员签发授权并提交变更。另验应用包升级与隔离。A3 证据须列明具体路径、人工介入和首个证据缺口。
