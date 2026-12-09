# Component disable and removal review

WP-013 proposal for G1. Review the method semantics and the storage transaction boundaries before freezing the IDL or implementing lifecycle changes. The source is architecture §26.1–26.5, especially REQ-046–050 and the durability rule in REQ-045. The first candidate uses built-in, code-free mock deployments. It exercises lifecycle state, discovery, grants, references and audit through the local Core.

## Proposed methods

| Method | Request and reply | Authority and failure behavior |
| --- | --- | --- |
| `component.plan_remove` | Takes an opaque deployment ID and `disable` or `uninstall`. Returns an expiring plan ID, scoped blockers and the changes the operator would approve. | Check the local operator and target domain before reading deployment details. The plan records the approved effects and the observed deployment revision. Preview leaves capability availability and grants untouched. |
| `component.disable` and `component.remove` | Take the matching plan ID and operation ID. Return a durable operation state and, at completion, its receipt. | Recheck current authority, action, revision and all safety conditions inside the write transaction. Bind the operation ID to the operator, domain, deployment and action. A retry with the same binding returns the existing operation, subject to current authority. A changed binding conflicts. |
| `component.status` | Takes the operation ID and returns the recorded phase and a scoped reason or receipt where applicable. | Apply the same domain and operator check before exposing the operation. Use the same denial behavior for absent and inaccessible targets. |

Apply plan expiry to new operations. Retry an accepted operation under its original binding even if the plan has expired, provided the operator still has authority.

The first candidate blocks disable and uninstall when an active dependent needs the deployment, the profile would lose its last working required provider, a scheduled job still references it, or a pending invocation still needs it. The operator can clear a blocker and request a fresh plan. Existing jobs keep their records. Simultaneous attempts to remove redundant providers must recompute the provider count under the same writer transaction, so at least one working provider survives. Shared content references are checked across domains by Core. Replies expose no other domain’s identifiers or reference counts.

## Durable phases

1. **Accept.** In one transaction revalidate the plan and current authority, persist the operation, mark the deployment unavailable for new work, remove its capabilities from discovery, and revoke its deployment-scoped grants. New grant issuance and dispatch must observe the same deployment state. A failed commit leaves the deployment eligible as before. A successful commit is the point at which the request can be acknowledged.
2. **Finalize.** A second transaction completes the accepted operation. For disable, keep the inactive deployment and its references. For uninstall, detach the deployment and its references, retaining package metadata needed by the audit record. Preserve user assets, job history, and essential journals. The mock candidate manages reference records and does not delete files. Persist the receipt and the audit event in the transaction.
3. **Resume.** Reopen the database and resume from a durable accepted operation. Recheck the invariants before finalization. If a blocker is found, persist a reason, keep new starts denied and expose the operation for retry after resolution. Recovery never reactivates the deployment or reissues revoked grants. A terminal receipt is stable across restarts. A blocked operation carries no completion receipt.

For a future implementation with real runtimes, §26.4 also requires draining or reconciling running work, termination, and cleanup. An unknown external outcome needs a component-independent query path. Filesystem reclamation needs a crash-recoverable phase and a shared-reference check at deletion time. These policies require their own review and tests.

## Evidence required before calling the first candidate ready

| Case | Observable result | System CTS it can inform |
| --- | --- | --- |
| Stale plan or mismatched operation binding | Current state is rechecked, the request fails without changing availability or revoking grants, and only the same authorized binding can recover a receipt. | CTS-054 |
| Kill before acceptance commits, after acceptance and before finalization, or after finalization and before replying | Before commit, no change. After acceptance, discovery and new starts stay denied after reopen, and recovery finishes once. After finalization, retry returns the stored receipt with one completion audit event. | CTS-049, CTS-054 |
| Disable and uninstall on separate fixtures | Neither permits a new invocation under the revoked grant. Disable retains deployment references. Uninstall detaches them and retains user assets, job records and audit history. | CTS-050, CTS-054 |
| Active dependents, pinned work or simultaneous removal of the final two eligible providers | The unsafe change is rejected. No job disappears and the profile retains a working provider. | CTS-054, CTS-056 |
| Two domains reference one artifact | Removal detaches only the authorized deployment. The remaining deployment and artifact reference survive. Other-domain requests receive no target details. | CTS-056 |

CTS-055 needs a real quarantine and provider reconciliation path. All referenced system CTS remain planned. Review is requested on the plan binding and expiry, transaction ordering, the local authority and error mapping, and which state must be observable before finalization. Freeze the method IDL and failure vectors after those decisions.

---

# 组件停用与卸载方案评审

这是 G1 的 WP-013 提案。先评审方法语义和存储事务边界，再冻结 IDL 或实现生命周期变更。依据架构第 26.1–26.5 节，尤其是 REQ-046–050 和 REQ-045 的持久化规则。首个候选实现只使用内置、无可执行代码的模拟部署，通过本地 Core 验证生命周期、能力发现、授权、引用和审计。

## 候选方法

| 方法 | 请求与回复 | 权限和失败行为 |
| --- | --- | --- |
| `component.plan_remove` | 接收不可解析的部署 ID 与停用或卸载动作。返回有时限的计划 ID、权限范围内的阻塞原因和待批准的影响。 | 读取详情前检查本机操作者及目标域。计划记录待批准的影响和当时的部署修订号。预览不改变能力可用性或授权。 |
| `component.disable` 与 `component.remove` | 接收对应的计划 ID 和操作 ID。返回持久化的操作状态，完成后附回执。 | 在写事务内重新核对当前权限、动作、修订号和全部安全条件。操作 ID 绑定操作者、域、部署和动作。相同绑定的重试仍须通过当前授权检查，才可取回原操作。变更绑定产生冲突。 |
| `component.status` | 接收操作 ID，返回记录的阶段，以及适用时的阻塞原因或回执。 | 先核对域和操作者。目标不存在或不可访问时返回相同的拒绝结果。 |

计划时限适用于新操作。对于已经受理的操作，只要操作者仍有权限，即使原计划过期，也可用原绑定重试。

如果仍有活跃的依赖部署、计划任务或待完成调用引用该部署，或者当前 Profile 会失去最后一个可用的必需能力提供者，首个候选实现将拒绝停用与卸载。操作者可解除阻塞后重新生成计划。已有任务记录保留。若并发卸载冗余提供者，必须在各自的写事务内重新计算可用提供者数量，确保至少保留一个。Core 跨域检查共享内容引用，回复中不暴露其他域的标识或引用数量。

## 持久化阶段

1. **受理。** 在同一事务中重新校验计划和当前权限，记录操作，阻止部署接收新任务，从发现结果中撤下其能力，并撤销绑定该部署的授权。签发新授权和派发调用时都要检查同一部署状态。提交失败时保持原先的可用状态。提交成功后才可确认受理。
2. **完成。** 在第二个事务中完成已受理的操作。停用保留非活跃部署及其引用。卸载解除部署及其引用，保留审计需要的包元数据。用户资产、任务历史和关键日志继续保留。模拟候选实现只管理引用记录，不删文件。回执和审计事件在该事务中一起提交。
3. **恢复。** 重开数据库后，从已持久化的受理记录继续。完成前重新校验安全条件。出现阻塞时持久化原因，继续拒绝新任务，并允许在解除阻塞后重试。恢复不会重新激活部署或签发已撤销的授权。完成回执在重启后保持一致。受阻操作不产生完成回执。

接入实际运行时后，第 26.4 节还要求处理运行中的任务、核对未决结果、终止进程并清理。外部结果不明时，要有独立于组件的查询路径。文件回收需要可在崩溃后继续的步骤，且删除时应重新检查共享引用。这些策略需要另行评审和测试。

## 首个候选实现所需的证据

| 场景 | 可观察结果 | 对应系统 CTS |
| --- | --- | --- |
| 计划过期或操作绑定不匹配 | 重新核对当前状态，拒绝请求且不改变可用性或撤销授权。只有通过当前授权的同一绑定可取回回执。 | CTS-054 |
| 受理提交前、受理后完成前、完成后回复前终止进程 | 提交前无变化。受理后重开，发现与新任务仍被拒绝，恢复只完成一次。完成后重试返回原回执，只有一条完成审计事件。 | CTS-049、CTS-054 |
| 分别停用和卸载模拟部署 | 两者都拒绝使用旧授权发起新调用。停用保留部署引用，卸载解除引用，继续保留用户资产、任务记录和审计历史。 | CTS-050、CTS-054 |
| 活跃依赖、固定到部署的任务或同时移除最后两个合格提供者 | 拒绝不安全的变更。任务记录保留，Profile 仍有可用提供者。 | CTS-054、CTS-056 |
| 两个域引用同一内容 | 仅解除获准卸载的部署，另一部署及其内容引用保留，跨域请求看不到目标详情。 | CTS-056 |

CTS-055 需要实际的隔离与提供方对账路径。此处提及的系统 CTS 均仍在计划中。请评审计划绑定与时限、事务顺序、本地授权与错误映射，以及完成前需要可查询的状态。决定后再冻结方法 IDL 和失败用例。
