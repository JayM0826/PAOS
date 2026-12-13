# Component disable and removal review

WP-013 proposal for G1. Review the method semantics and the storage transaction boundaries before freezing the IDL or implementing lifecycle changes. The source is architecture §26.1–26.5, especially REQ-046–050 and the durability rule in REQ-045. The first candidate uses built-in, code-free mock deployments. It exercises lifecycle state, discovery, grants, references and audit through the local Core.

## Proposed methods

| Method | Request and reply | Authority and failure behavior |
| --- | --- | --- |
| `component.plan_remove` | Takes an opaque deployment ID, `disable` or `uninstall`, and a plan-request idempotency ID. Returns an expiring plan ID, scoped blockers and the changes the operator would approve. | Derive operator and target domain from authenticated call context; do not accept them as authority-bearing request fields. Resolve the deployment within that context before reading details. Bind the request ID to operator/domain/deployment/action; an exact retry returns the same plan only after current authority succeeds, and a changed binding conflicts within that scope. Persist the plan and its creation audit before returning it. Preview leaves capability availability and grants untouched. |
| `component.disable` and `component.remove` | Take the matching plan ID and operation ID. Return a durable operation state and, at completion, its receipt. | Resolve the plan within authenticated operator/domain scope. Bind the operation ID to that scope, deployment, action, plan ID, observed revision and digest of the canonical approved effects. Persist this immutable binding with the operation. A retry with the same binding returns the existing operation, subject to current authority, even after plan expiry. A changed binding conflicts only inside the caller's own scope. For a new operation, check plan expiry, revision, effect digest, current authority and all safety conditions inside the write transaction. Atomically consume each plan for at most one operation; competing operation IDs for an already consumed plan conflict. |
| `component.status` | Takes the operation ID and returns the recorded phase and a scoped reason or receipt where applicable. | Resolve the operation under the authenticated operator/domain namespace before exposing it. Use the same denial behavior for absent and inaccessible targets. |

## Candidate method contract (review draft, not canonical IDL)

All methods use the existing §19 envelope. Its `domain_id` selects the requested domain but is not proof of authority; Core derives the operator from the authenticated peer and checks that operator's membership and removal authority before resolving any target. The request body has no `operator_id` or authority-bearing `domain_id` field. The first local candidate inherits WP-011's kernel-verified local peer boundary; it does not add independent service accounts.

| Method | Request body | Success body |
| --- | --- | --- |
| `component.plan_remove` | `{deployment_id, action, plan_request_id}` where `action` is `disable` or `uninstall`. `plan_request_id` is a separate idempotency key, distinct from the transport message ID and from `operation_id`. | `{plan_id, action, observed_revision, approved_effects[], blockers[], expires_at}`. `approved_effects[]` is a bounded list of `{code, target_refs[]}` using only `deny_new_starts`, `unpublish_capability`, `revoke_deployment_grants`, `detach_scoped_references` (uninstall only) and `retain_user_assets`. `blockers[]` is `{code, scoped_target_refs[]}` using existing `DEPENDENCY_CONFLICT`, `REQUIRED_PROVIDER`, `ACTIVE_DEPENDENTS` or `REMOVAL_BLOCKED`. References are limited to the caller's domain; no arbitrary command/hook or cross-domain identifiers/counts are represented. |
| `component.disable` / `component.remove` | `{plan_id, operation_id}`. The method name fixes the requested action and must match the plan. | `{operation_id, plan_id, deployment_id, action, state, blocked_reason?, receipt?}`. `state` is `accepted`, `blocked` or `completed`; a post-acceptance blocked operation is returned as state, not as a rejected request. |
| `component.status` | `{operation_id}`. | The same scoped operation view as above. An absent or inaccessible operation returns the common `NOT_FOUND` error. |

`observed_revision` is an unsigned 64-bit value encoded as a canonical decimal string (0–18446744073709551615, at most 20 digits, no leading zero except `"0"`) so JavaScript clients do not lose integer precision; `expires_at` and `completed_at` use RFC 3339 UTC. All strings/lists have explicit shared-IDL bounds and reject unknown fields. `blocked_reason` uses one of the stable blocker codes above. `receipt` is absent until `state=completed`, then contains `{receipt_id, operation_id, deployment_id, action, completed_at}` and is stable across retries/restarts. Receipt and blocker data contain no cross-domain identifiers/counts.

Plan, plan-request and operation IDs are opaque stable IDs (the existing envelope/schema bound is 128 characters) and are looked up only in the authenticated `(operator, domain)` namespace. Repeating `plan_remove` with the same `plan_request_id` and exact operator/domain/deployment/action binding returns the original plan, even if it has since expired; use a new request ID to preview again. Reusing that ID with another binding conflicts within the caller's namespace. `plan_request_id` is never an authority token and is distinct from the envelope `message_id`, which is only unique within a transport session under ADR-025. If plan-creation commit status is uncertain, retry with the same `plan_request_id`; the service returns the committed plan or creates it once if no record exists. The operation record binds the caller's operation ID to the exact plan ID, action, deployment revision and immutable approved-effects snapshot stored by Core. A server-side digest may index/check that snapshot, but is not a client-supplied authority field and does not replace the plan binding. A new additive component-schema revision must represent the plan request binding, plan expiry/revision/effects, creation audit and durable operation/receipt records; the current `removal_plan` schema 0.2 does not contain those fields. Do not silently treat this sketch as an update to the current schema or wire contract.

The plan reply's `expires_at` is for display. Core enforces expiry with its local monotonic deadline; if the deadline's boot/clock epoch cannot be established after reboot, an unaccepted plan is expired and must be regenerated. An accepted operation remains recoverable independently of the original plan's expiry. The first mock exposes only disable/uninstall; it does not expose file GC or `uninstall_and_gc`.

Errors use the §19 shape `code, message, retryable, correlation_id`:

| Candidate code | Meaning and caller action | Retryable |
| --- | --- | --- |
| `UNAUTHENTICATED` / `INVALID_ARGUMENT` | No authenticated peer, or malformed/out-of-bounds request; fix authentication/input. Do not resolve target IDs before peer authentication. | No |
| `NOT_FOUND` | Target is absent or inaccessible in the caller's namespace. Return the same code, fixed generic message and `retryable=false` in both cases (only the per-request correlation ID varies); disclose no target details. | No |
| `EXPIRED` | A new operation used an expired plan; obtain a fresh plan. An exact retry of an already accepted operation is handled by its existing operation record. | No |
| `CONFLICT` | A plan is stale/consumed, a plan-request ID or operation ID is rebound inside the caller's namespace; read status or create a fresh plan/request ID/operation ID as appropriate. | No |
| `REMOVAL_BLOCKED` | A newly checked blocker prevents acceptance; no operation/lifecycle state/grant change occurred. Resolve it and request a fresh plan. After acceptance, a blocked phase is returned as operation state. | No |
| `UNAVAILABLE` | A denial-audit write failed, or an admission/plan write is confirmed rolled back; fail closed, disclose no target details, and retry only with the same applicable idempotency ID (`plan_request_id` or `operation_id`). A repeated denial may create a separately correlated audit attempt, but cannot mutate lifecycle/grant state. | Yes for an audit-only failure or confirmed transaction rollback |
| `OUTCOME_UNKNOWN` | The acceptance commit outcome cannot be established; query status in the same namespace with the same operation ID. If no operation record exists, retry that same ID; never switch to a new ID. | No; query first |

Create the plan record and a `component.plan_created` audit event atomically before acknowledging a new plan. A same-binding `plan_request_id` retry returns that persisted plan without adding a duplicate plan-created event. Every authenticated mutating lifecycle denial (`plan_remove`, `disable` or `remove`) is written as a REQ-034 security-audit decision before its response. If that audit cannot commit, return only the generic fail-closed persistence error; do not mutate lifecycle/grant state or claim that the denial was recorded. Each denied attempt may have its own audit correlation ID, but it must not create a lifecycle transition. Status-read access auditing follows a separate policy. These codes and retry rules are proposed for maintainer review and do not alter `spec/contract.json` or canonical CTS.

Use the authenticated `(operator, target domain)` as the namespace for plan-request, plan and operation lookups; never use a caller-supplied ID as a global key. Thus another operator or domain cannot cause a conflict response that confirms a record exists elsewhere. For deployment, plan and status lookups, absent and inaccessible targets return the same externally observable structured denial. Within the caller's own namespace, a reused operation ID with a changed binding returns a binding conflict.

For an operation ID with no existing record in that namespace, enforce plan expiry and verify that the current deployment revision and canonical effects still match the persisted plan. Reject an expired or stale plan without changing deployment availability or grants. Claim/consume the plan in the same transaction that accepts the operation, so a concurrent request with a different operation ID cannot accept the same plan twice. For an existing operation ID, first verify current authority and the complete immutable binding: the exact original binding may retrieve the recorded operation after plan expiry, while any changed field conflicts. Recovery of already accepted operations is driven by the durable recovery worker and does not depend on the original operator remaining authorized. The IDL must define the canonical effect encoding/digest and stable conflict, expiry and stale-plan errors without exposing cross-scope records.

The first candidate blocks disable and uninstall when an active dependent needs the deployment, the profile would lose its last working required provider, a scheduled job still references it, or a pending invocation still needs it. The operator can clear a blocker and request a fresh plan. Existing jobs keep their records. Simultaneous attempts to remove redundant providers must recompute the provider count under the same writer transaction, so at least one working provider survives. Shared content references are checked across domains by Core. Replies expose no other domain’s identifiers or reference counts.

## Durable phases

1. **Accept.** In one transaction revalidate the plan and current authority, persist the operation and its immutable binding, mark the deployment unavailable for new work, remove its capabilities from discovery, revoke its deployment-scoped grants, and append the acceptance lifecycle audit event. New grant issuance and dispatch must observe the same deployment state. A failed commit leaves the deployment eligible as before. A successful commit is the point at which the request can be acknowledged; no acceptance acknowledgement may precede the audit record.
2. **Finalize.** A second transaction completes the accepted operation. For disable, keep the inactive deployment and its references. For uninstall, detach the deployment and its references, retaining package metadata needed by the audit record. Preserve user assets, job history, and essential journals. The mock candidate manages reference records and does not delete files. Persist the receipt and the audit event in the transaction.
3. **Resume.** Reopen the database and resume from a durable accepted operation. Recheck the invariants before finalization. If a blocker is found, persist the blocked phase and reason together with an audit event before acknowledging the changed state; keep new starts denied and expose the operation for retry after resolution. Recovery never reactivates the deployment or reissues revoked grants. A terminal receipt is stable across restarts. A blocked operation carries no completion receipt. Record lifecycle audit events for durable phase/reason changes, but do not append duplicate lifecycle events for a same-state retry or a status read. Persist the REQ-034 security-audit decision for a denied lifecycle request before returning the denial; it must not create an operation or change lifecycle state. If the denial audit cannot be committed, return a generic fail-closed persistence error with no target details and no lifecycle/grant changes; do not claim that the denial was durably recorded. Any status-access audit is governed separately by the audit policy.

For a future implementation with real runtimes, §26.4 also requires draining or reconciling running work, termination, and cleanup. An unknown external outcome needs a component-independent query path. Filesystem reclamation needs a crash-recoverable phase and a shared-reference check at deletion time. These policies require their own review and tests.

## Scope against the canonical requirements

| Requirement | First mock candidate | Explicitly outside this slice |
| --- | --- | --- |
| REQ-045 | Persist plan request binding, plan/creation audit, acceptance, phase changes, finalization, operation receipt and corresponding lifecycle audit in SQLite before each acknowledgement; resume an accepted operation after reopen. | Physical disk-full handling, reserve capacity and general storage recovery remain WP-012 / PR #83. This candidate does not prove CTS-049. |
| REQ-046 | Treat the fixture as one optional, code-free demo deployment; leave profile requirements separate from install state. | No product default policy or profile downgrade flow. |
| REQ-047 | Keep the demo artifact reference distinct from its per-domain deployment ID and references. | General manifests, signatures, SBOM/license verification, artifact publication and dependency resolution are not implemented. |
| REQ-048 | None. | Install, update, staging, migration and rollback are outside this removal slice. |
| REQ-049 | Exercise lifecycle state, new-start denial, deployment-grant revocation, dependency/last-provider blockers, reference detachment, and user-asset/history retention for code-free fixtures. | A fixture is not a dynamic executable component. No process termination, real job draining, external-effect reconciliation or filesystem reclamation is implemented; this evidence cannot satisfy REQ-049 for production components. |
| REQ-050 | Record the durable operation phases, audit and stable retry receipt; preserve cross-domain artifact references and required providers. | Quarantine and unknown-provider reconciliation, reinstall with a fresh deployment identity/grants, subscription cancellation, data erasure and device unpairing remain separate work. |

The candidate can inform CTS-049, CTS-050, CTS-054 and CTS-056 only for its mock state transitions. All canonical CTS remain `not_run`; CTS-055 requires a separate quarantine/reconciliation design. Passing this slice would not complete WP-013 or the component requirements.

## Evidence required before calling the first candidate ready

| Case | Observable result | System CTS it can inform |
| --- | --- | --- |
| Lost plan reply and same-key retry; cross-domain/operator ID collision; expired or stale plan; changed operation binding; duplicate plan claim; same-binding retry after expiry | A `plan_request_id` retry returns exactly one persisted plan and one plan-created audit event. A caller cannot learn whether an inaccessible plan/operation exists: cross-scope and absent lookups produce the same denial. A new operation with an expired plan, changed revision or changed effects is rejected without changing availability or grants. Reusing a plan-request or operation ID with any changed binding inside the caller's own namespace conflicts; competing operation IDs cannot consume one plan twice. An authorized retry with the exact original operation binding returns the existing operation after expiry, while recovery continues independently. Denial-audit write failure returns a generic persistence error with no lifecycle/grant changes. | CTS-054 |
| Kill before acceptance commits, after acceptance and before finalization, or after finalization and before replying | Before commit, no change. After acceptance, operation, denial of new starts, grant revocation and acceptance audit all survive reopen; recovery finishes once. After finalization, retry returns the stored receipt with one completion audit event. | CTS-049, CTS-054 |
| Disable and uninstall on separate fixtures | Neither permits a new invocation under the revoked grant. Disable retains deployment references. Uninstall detaches them and retains user assets, job records and audit history. | CTS-050, CTS-054 |
| Active dependents, pinned work or simultaneous removal of the final two eligible providers | The unsafe change is rejected. No job disappears and the profile retains a working provider. | CTS-054, CTS-056 |
| Two domains reference one artifact | Removal detaches only the authorized deployment. The remaining deployment and artifact reference survive. Other-domain requests receive no target details. | CTS-056 |

CTS-055 needs a real quarantine and provider reconciliation path. All referenced system CTS remain planned. Review is requested on the plan binding and expiry, transaction ordering, the local authority and error mapping, and which state must be observable before finalization. Freeze the method IDL and failure vectors after those decisions.

Independent self-review against REQ-004/009, REQ-034/045 and CTS-054 found two more IDL gaps. First, a globally keyed operation or plan ID could reveal another operator/domain's record through a conflict response; all plan/operation lookups must use the authenticated operator/domain namespace, with a uniform denial for absent and inaccessible targets across mutation and status methods. Second, denied lifecycle attempts require a durable security-audit decision before the denial reply. If that audit commit fails, fail closed with a generic persistence error and no lifecycle or grant mutation. Together with the earlier finding, operation-ID binding must include the exact approved plan, observed revision and canonical effect set; each plan is claimed by at most one operation in the acceptance transaction; acceptance and blocked-state changes are audited in the same transaction as their durable state; same-state retries and status reads do not duplicate lifecycle events. A deployment, plan or operation ID in the request is only a lookup key, never proof of authority. Exact error codes, retryability, canonical effect encoding and audit event fields remain for IDL review. These findings harden the design only; no runtime behavior is approved by this review.

---

# 组件停用与卸载方案评审

这是 G1 的 WP-013 提案。先评审方法语义和存储事务边界，再冻结 IDL 或实现生命周期变更。依据架构第 26.1–26.5 节，尤其是 REQ-046–050 和 REQ-045 的持久化规则。首个候选实现只使用内置、无可执行代码的模拟部署，通过本地 Core 验证生命周期、能力发现、授权、引用和审计。

## 候选方法

| 方法 | 请求与回复 | 权限和失败行为 |
| --- | --- | --- |
| `component.plan_remove` | 接收不可解析的部署 ID、停用或卸载动作，以及计划请求幂等 ID。返回有时限的计划 ID、权限范围内的阻塞原因和待批准的影响。 | 操作者和目标域从认证调用上下文取得，不接受请求字段作为权限证明。先在该上下文中解析部署，再读取详情。请求 ID 绑定操作者/域/部署/动作；完全相同的重试须在当前授权仍有效时才返回同一计划，绑定变化仅在该权限范围内产生冲突。返回前持久化计划及其创建审计。预览不改变能力可用性或授权。 |
| `component.disable` 与 `component.remove` | 接收对应的计划 ID 和操作 ID。返回持久化的操作状态，完成后附回执。 | 在认证的操作者/域范围内解析计划。操作 ID 绑定该权限范围、部署、动作、计划 ID、观察到的修订号和规范化批准影响集合的摘要，并与操作记录一并持久化且不可变。相同绑定的重试仍须通过当前授权检查，才可取回原操作，即使计划已过期。只有在调用者自己的范围内，变更绑定才产生冲突。对于新操作，在写事务内核验计划时限、修订号、影响摘要、当前权限和全部安全条件；每个计划最多由一个操作原子地消耗，其他操作 ID 竞争同一计划时产生冲突。 |
| `component.status` | 接收操作 ID，返回记录的阶段，以及适用时的阻塞原因或回执。 | 先在认证的操作者/域命名空间内解析操作，再返回详情。目标不存在或不可访问时返回相同的拒绝结果。 |

## 候选方法契约（供评审的草案，不是规范 IDL）

所有方法使用第 19 节现有 envelope。其中 `domain_id` 用于选择目标域，但不能证明调用者有权访问该域；Core 从认证对端取得操作者，并在解析目标前检查其成员关系和卸载权限。请求正文不包含 `operator_id` 或可充当权限证明的 `domain_id`。首个本地候选沿用 WP-011 的内核核验对端边界，不增加独立服务账户。

| 方法 | 请求正文 | 成功回复正文 |
| --- | --- | --- |
| `component.plan_remove` | `{deployment_id, action, plan_request_id}`，其中 `action` 为 `disable` 或 `uninstall`。`plan_request_id` 是独立的幂等键，与传输 message ID 和 `operation_id` 分开。 | `{plan_id, action, observed_revision, approved_effects[], blockers[], expires_at}`。`approved_effects[]` 是有界的 `{code, target_refs[]}` 列表，只允许 `deny_new_starts`、`unpublish_capability`、`revoke_deployment_grants`、`detach_scoped_references`（仅卸载）和 `retain_user_assets`。`blockers[]` 是 `{code, scoped_target_refs[]}`，原因码使用现有的 `DEPENDENCY_CONFLICT`、`REQUIRED_PROVIDER`、`ACTIVE_DEPENDENTS` 或 `REMOVAL_BLOCKED`。引用仅限调用者所在域；不得表示任意命令/hook，也不得含跨域标识/数量。 |
| `component.disable` / `component.remove` | `{plan_id, operation_id}`。方法名确定动作，且必须与计划匹配。 | `{operation_id, plan_id, deployment_id, action, state, blocked_reason?, receipt?}`。`state` 为 `accepted`、`blocked` 或 `completed`；受理后受阻以操作状态返回，不作为请求拒绝。 |
| `component.status` | `{operation_id}`。 | 同上，返回当前权限范围内的操作状态。操作不存在或不可访问时返回统一 `NOT_FOUND` 错误。 |

`observed_revision` 是无符号 64 位值，以规范十进制字符串编码（0–18446744073709551615，最多 20 位，除 `"0"` 外不允许前导零），避免 JavaScript 客户端丢失整数精度；`expires_at` 和 `completed_at` 使用 RFC 3339 UTC。所有字符串/列表遵循共享 IDL 的明确长度限制并拒绝未知字段。`blocked_reason` 使用上述稳定阻塞码。仅当 `state=completed` 时才返回 `receipt`，字段为 `{receipt_id, operation_id, deployment_id, action, completed_at}`，且在重试/重启后保持一致。回执和阻塞信息不得包含跨域标识/数量。

计划、计划请求和操作 ID 均为不透明、稳定的标识符（沿用现有 envelope/schema 的 128 字符上限），且只能在认证的“操作者、域”命名空间中查询。`plan_request_id` 与绑定完全一致的重试须先通过当前授权检查，之后才返回原计划，即使计划后来过期也如此；若要重新预览，须生成新的请求 ID。相同请求 ID 绑定到不同目标/动作时，仅在调用者自身命名空间中产生冲突。`plan_request_id` 不是授权凭据，且与 ADR-025 下仅在单一传输会话内唯一的 envelope `message_id` 不同。若计划创建事务提交结果不明，使用相同 `plan_request_id` 重试；服务端返回已提交的计划，若记录不存在则只创建一次。操作记录将调用方的操作 ID 绑定到确切计划 ID、动作、部署修订号和 Core 保存的不可变批准影响集合。服务端可用摘要索引/校验该集合，但摘要不是客户端权限字段，也不能替代计划绑定。新的增量组件 schema 版本须加入计划请求绑定、计划时限/修订号/影响集合、创建审计以及持久化操作/回执；当前 `removal_plan` schema 0.2 尚无这些字段。不得把本草案误当成当前 schema 或 wire 契约的修改。

计划回复中的 `expires_at` 仅供显示。Core 用本地 monotonic deadline 判断时限；重启后若无法确认 deadline 所属的启动/时钟 epoch，则将尚未受理的计划视为过期，要求重新生成。已受理操作仍可恢复，不受原计划时限影响。首个模拟仅支持停用/卸载，不提供文件 GC 或 `uninstall_and_gc`。

错误使用第 19 节的 `code, message, retryable, correlation_id` 结构：

| 候选码 | 含义与调用方处理 | 可重试 |
| --- | --- | --- |
| `UNAUTHENTICATED` / `INVALID_ARGUMENT` | 对端未认证，或请求格式/边界错误；修复认证或输入。对端认证前不得解析目标 ID。 | 否 |
| `NOT_FOUND` | 目标在调用方命名空间中不存在或不可访问；两者返回相同错误码、固定通用消息和 `retryable=false`（仅每次请求的关联 ID 不同），不泄露目标详情。 | 否 |
| `EXPIRED` | 新操作使用已过期计划；重新生成计划。已受理操作的精确重试由原操作记录处理。 | 否 |
| `CONFLICT` | 计划已过时/被认领，或计划请求 ID/操作 ID 在调用方命名空间中被改绑；按需查状态或创建新的计划/请求 ID/操作 ID。 | 否 |
| `REMOVAL_BLOCKED` | 新发现的阻塞项阻止受理；没有创建操作、改变生命周期状态或授权。解除阻塞后重新生成计划。受理后进入的受阻阶段以操作状态返回。 | 否 |
| `UNAVAILABLE` | 拒绝审计写入失败，或受理/计划写入已确认回滚；fail closed，不披露目标详情，只能使用相同的适用幂等 ID（`plan_request_id` 或 `operation_id`）重试。重复的拒绝尝试可各自留下审计记录，但不会改变生命周期/授权状态。 | 审计单独失败或事务确定回滚时为是 |
| `OUTCOME_UNKNOWN` | 无法确认受理事务是否提交；先在同一命名空间内用同一操作 ID 查询状态。若无操作记录，只能重试原 ID，不得换新 ID。 | 否；先查询 |

新计划须与 `component.plan_created` 审计事件在确认前原子提交。相同绑定的 `plan_request_id` 重试返回已持久化计划，不重复追加计划创建事件。每个已认证的变更型生命周期拒绝（`plan_remove`、`disable`、`remove`）都须在回复前作为 REQ-034 安全审计决策持久化。若审计无法提交，只返回通用 fail-closed 持久化错误；不得改变生命周期/授权状态，也不得声称拒绝已被记录。每次拒绝可有独立审计关联 ID，但不能因此创建生命周期转换。状态读取访问审计另行规定。以上错误码和重试语义是供维护者评审的提案，不修改 `spec/contract.json` 或规范 CTS。

计划请求、计划和操作查询使用认证的“操作者、目标域”作为命名空间，不得把调用者提供的 ID 当成全局键。其他操作者或域不能通过冲突响应探测其记录是否存在。部署、计划和状态查询中，目标不存在与无权访问必须返回相同、对外可观察的结构化拒绝。在调用者自身命名空间内，若复用操作 ID 但绑定不同，则返回绑定冲突。

在该命名空间中，对于尚无操作记录的操作 ID，必须检查计划时限，并验证当前部署修订号和规范化影响仍与已持久化计划一致。计划过期或过时则拒绝请求，不改变部署可用性或授权。受理操作时须在同一事务中认领并消耗计划，避免并发请求用不同操作 ID 重复受理同一计划。对于已有操作 ID，先核对当前权限和完整不可变绑定：精确复用原绑定可在计划过期后取回原操作；任一字段变化则冲突。已受理操作由持久化恢复工作器继续推进，不依赖原操作者持续保有权限。IDL 须定义规范化影响的编码与摘要，以及不泄露其他权限范围记录的稳定冲突、过期和计划过时错误。

如果仍有活跃的依赖部署、计划任务或待完成调用引用该部署，或者当前 Profile 会失去最后一个可用的必需能力提供者，首个候选实现将拒绝停用与卸载。操作者可解除阻塞后重新生成计划。已有任务记录保留。若并发卸载冗余提供者，必须在各自的写事务内重新计算可用提供者数量，确保至少保留一个。Core 跨域检查共享内容引用，回复中不暴露其他域的标识或引用数量。

## 持久化阶段

1. **受理。** 在同一事务中重新校验计划和当前权限，持久化操作及其不可变绑定，阻止部署接收新任务，从发现结果中撤下其能力，撤销绑定该部署的授权，并追加受理生命周期审计事件。签发新授权和派发调用时都要检查同一部署状态。提交失败时保持原先的可用状态。只有操作状态和审计记录一并提交后，才能确认受理。
2. **完成。** 在第二个事务中完成已受理的操作。停用保留非活跃部署及其引用。卸载解除部署及其引用，保留审计需要的包元数据。用户资产、任务历史和关键日志继续保留。模拟候选实现只管理引用记录，不删文件。回执和审计事件在该事务中一起提交。
3. **恢复。** 重开数据库后，从已持久化的受理记录继续。完成前重新校验安全条件。出现阻塞时，在确认状态变化前，将受阻阶段、原因与审计事件一并持久化；继续拒绝新任务，并允许在解除阻塞后重试。恢复不会重新激活部署或签发已撤销的授权。完成回执在重启后保持一致。受阻操作不产生完成回执。持久阶段或原因变化时记录生命周期审计；同状态重试和状态读取不重复追加生命周期事件。遭拒的生命周期请求依据 REQ-034 须在返回拒绝前持久化安全审计决策；审计无法提交时，返回不含目标详情的通用持久化错误并 fail closed，不改变生命周期或授权状态，也不得声称拒绝结果已被持久记录。状态读取访问审计另按审计策略处理。

接入实际运行时后，第 26.4 节还要求处理运行中的任务、核对未决结果、终止进程并清理。外部结果不明时，要有独立于组件的查询路径。文件回收需要可在崩溃后继续的步骤，且删除时应重新检查共享引用。这些策略需要另行评审和测试。

## 与规范需求的范围对应

| 需求 | 首个模拟候选覆盖 | 明确不属于此切片 |
| --- | --- | --- |
| REQ-045 | 在每次确认前将计划请求绑定、计划/创建审计、受理、阶段变化、完成、操作回执及对应生命周期审计写入 SQLite；重开后继续已受理操作。 | 真实满盘处理、预留空间和通用存储恢复属于 WP-012 / PR #83。本候选不证明 CTS-049。 |
| REQ-046 | 将固定样例归类为可选、无代码的演示部署；将 Profile 必需能力与安装状态分开。 | 不涵盖产品默认策略或 Profile 降级流程。 |
| REQ-047 | 将演示 artifact 引用与各域独立的 deployment ID 和引用关系分开。 | 不实现通用 manifest、签名、SBOM/许可校验、artifact 发布和依赖解析。 |
| REQ-048 | 无。 | 安装、更新、暂存、迁移和回滚不属于本卸载切片。 |
| REQ-049 | 对无代码样例验证生命周期状态、拒绝新任务、撤销部署授权、依赖/最后提供者阻塞、解除引用及保留用户资产/历史。 | 样例不是真正动态可执行组件。未实现进程终止、真实任务排空、外部副作用对账或文件回收；此证据不能满足生产组件的 REQ-049。 |
| REQ-050 | 记录持久操作阶段、审计和稳定重试回执；保留跨域 artifact 引用及必要提供者。 | 隔离/未知提供者对账、使用新部署身份和新授权重装、取消订阅、删除用户数据和设备解绑仍是独立工作。 |

本候选仅能为模拟状态转换提供 CTS-049、CTS-050、CTS-054、CTS-056 的部分证据。所有规范 CTS 仍为 `not_run`；CTS-055 需要单独设计隔离与对账。即使此切片通过，也不代表 WP-013 或组件需求已完成。

## 首个候选实现所需的证据

| 场景 | 可观察结果 | 对应系统 CTS |
| --- | --- | --- |
| 计划回复丢失后同键重试；跨域/跨操作者 ID 冲突；计划过期或过时；操作绑定变化；重复认领计划；计划过期后按原绑定重试 | 用 `plan_request_id` 重试只返回唯一已持久计划和一条计划创建审计。调用者不能探测不可访问计划/操作是否存在：跨范围目标与不存在目标返回相同拒绝。新操作使用过期计划、变化的修订号或变化的影响集合时被拒绝，且不改变可用性或授权。只在调用者自身命名空间中，复用计划请求 ID 或操作 ID 并改变绑定字段才冲突；不同操作 ID 不可重复消耗同一计划。通过当前授权的精确原操作绑定可在计划过期后取回原操作，恢复工作器独立继续处理。拒绝审计写入失败时，返回通用持久化错误且不改变生命周期或授权。 | CTS-054 |
| 受理提交前、受理后完成前、完成后回复前终止进程 | 提交前无变化。受理后重开，操作、拒绝新任务、撤销授权及受理审计记录均仍在，恢复只完成一次。完成后重试返回原回执，只有一条完成审计事件。 | CTS-049、CTS-054 |
| 分别停用和卸载模拟部署 | 两者都拒绝使用旧授权发起新调用。停用保留部署引用，卸载解除引用，继续保留用户资产、任务记录和审计历史。 | CTS-050、CTS-054 |
| 活跃依赖、固定到部署的任务或同时移除最后两个合格提供者 | 拒绝不安全的变更。任务记录保留，Profile 仍有可用提供者。 | CTS-054、CTS-056 |
| 两个域引用同一内容 | 仅解除获准卸载的部署，另一部署及其内容引用保留，跨域请求看不到目标详情。 | CTS-056 |

CTS-055 需要实际的隔离与提供方对账路径。此处提及的系统 CTS 均仍在计划中。请评审计划绑定与时限、事务顺序、本地授权与错误映射，以及完成前需要可查询的状态。决定后再冻结方法 IDL 和失败用例。

对照 REQ-004/009、REQ-034/045 和 CTS-054 的独立自审又发现两个 IDL 缺口。第一，若操作 ID 或计划 ID 全局唯一索引，仅凭冲突回复就可能泄露其他操作者/域的记录是否存在；所有计划/操作查找必须采用认证的操作者/域命名空间，方法调用中不存在与不可访问目标必须统一拒绝。第二，遭拒的生命周期请求须在回复拒绝前持久写入安全审计决策；审计提交失败时 fail closed，返回通用持久化错误且不改变生命周期或授权。结合此前结论：操作 ID 须绑定确切批准计划、观察到的修订号和规范化影响集合；每个计划在受理事务中最多由一个操作认领；受理和受阻阶段变化须与持久状态同事务审计；同状态重试和状态读取不得重复产生生命周期事件。请求中的部署、计划或操作 ID 只是查找键，不能作为授权证明。具体错误码、可重试属性、规范化影响编码和审计事件字段仍待 IDL 评审。本次仅加固设计，不批准任何运行时代码变更。
