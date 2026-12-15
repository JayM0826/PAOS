# WP-002 local method review | 本地方法评审

**Proposed for maintainer review.** This worksheet covers the local, deterministic read slice and the separate authority operations it depends on. Method names come from the [canonical catalog](../spec/contract.json). Request fields below identify the information each operation needs. Transport framing, field encodings and authorization decisions still need review. References are [English architecture §§6–9, 19, 21–23, 33](../spec/en/PAOS-Architecture-v0.3-en.md), [core schemas](../spec/schemas/paos-core.schema.json) and [ADR-021](../spec/adr/ADR-021-local-pilot.md).

## Proposed method and authority matrix

The server establishes the peer identity. The request selects domain and object references. The authority resolves current membership, consent, provider, version, epoch, term, and time. The request's sender, timestamp, grant ID and owner fields can only be checked against those trusted values.

| Method | Request and result candidates | Authority and failure handling |
| --- | --- | --- |
| `grant.issue` | Task, subject, audience/provider, capability/version, proposed validity, and quota. Return a managed grant reference and the effective scope. | Require the domain's authorized issuer and a decision from a trusted consent path or explicit standing rule. Bind the operation, actual inputs, resources, domain, provider, cost and validity. Require fresh consent for material changes. Reject absent consent, unsupported versions and invalid bounds using canonical errors. Decide how a timeout during issuance recovers the created grant without issuing another. |
| `grant.revoke` | Grant reference within the selected domain. Return its current revoked state. | Require the grant's authorized domain authority. Persist revocation before acknowledging it. An equivalent repeat within that authority scope should observe revoked state. Return indistinguishable responses for out-of-scope and absent references where distinguishing them would disclose object existence. Review the permitted mapping for objects inside the caller's scope. |
| `capability.invoke` | Invocation ID, a separate idempotency key, run reference, capability instance/version, grant reference and exact typed argument `unit=celsius`. Server derives the task from the run and computes the canonical argument digest. Return a bounded simulated receipt with invocation/run references and reading. | Core and the target executor enforce authorization. Check the subject, domain, run/task relationship, audience/provider, scope, version, epoch/term, time and revocation. Charge quota only for a new authorized call. Exact replay returns the stored receipt after current authorization succeeds. Reuse with a different authorized binding returns `CONFLICT`. |

Grant, message, and invocation have separate identities and lifecycles. Return canonical errors with `code`, `message`, `retryable`, and `correlation_id`. After reconnecting and reauthorizing, a deduplicated invocation retry carries a fresh transport message ID and the same logical idempotency key and binding. Review the proposed logical key scope, argument normalization, deadlines and cancel behavior before encoding. The pure mock records quota, result, and audit in one transaction. External effects require reviewed durable intent and reconciliation.

The canonical grant schema describes capabilities, versions, resources and constraints; decide where the durable task binding belongs because the record has no `task_id`. The local proposal uses a root grant from the online authority and an empty resource list with no resource-read permission. Delegation and offline grants need separate review. The envelope body is generic; method-specific validation needs its own IDL. If the run has a lease, the service must verify its current fencing state. Review the source of time independently of request timestamps.

## Draft payloads and recovery semantics

[Method payload schema](../spec/proposals/wp-002-local-methods.schema.json) · [Fictional examples](../spec/proposals/wp-002-local-method-examples.json) · [Local transport proposal](WP-002-LOCAL-TRANSPORT-PROPOSAL.md)

Run `python tools/verify_wp002_proposal.py` to check request, result and error shapes, including denial of fields that claim caller identity or duplicate an outer domain. The schema is for these inner payloads only. Parsing, version negotiation, correlation matching, byte limits and authorization must be enforced at their own boundaries. The review fixtures do not run a daemon.

- **Issue and lost reply.** A candidate key scope is authenticated issuer + domain + issue method + key. Persist the validated operation binding, grant reference and task restriction atomically with the new grant. A retry must recheck current issuer authority and return the same receipt for the same bounded request and still-valid grant. Return a scoped error if the grant is now expired or revoked. Different arguments under the same accessible key conflict. No retry implicitly rolls forward its grant or lengthens its validity. Retain the binding or a tombstone until an approved retention rule can prevent accidental reuse. Set a storage ceiling and fail closed when there is no capacity.
- **Task and invocation binding.** A local issuance record owns the task restriction because the shared grant record has no `task_id`. The request can name a run, but the service reads the authoritative run's task and domain. An absent binding denies the call. The candidate invocation key scope is authenticated subject + domain + invocation method + key. Persist that key separately from the invocation ID and bind the run, grant, capability instance/version and canonical arguments. Set the effective validity using server time. For this mock, `not_before` and `expires_at` are server-issued Unix seconds with an exclusive expiration. A meaningfully different request needs a new key and any required consent.
- **Revoke and replay order.** The existing [local pilot test](https://github.com/JayM0826/PAOS/pull/8) covers both commit orders and contention in SQLite. Replay that commits first returns the stored receipt without charging quota again, and revocation that commits first denies replay. Reopen preserves denial and the audit sequence stays ordered even when timestamps tie. The draft carries this rule forward for the pure mock. A reply can arrive after a later revocation even when its replay committed earlier. External effects need separate intent and reconciliation rules.

### Self-review: candidate `capability.invoke` error matrix

This is a review proposal against REQ-009, REQ-010, REQ-013, REQ-014, REQ-023, REQ-034 and REQ-036. It applies only to the pre-provisioned, pure temperature mock. It does not freeze the outer envelope or general RPC contract.

| Condition | Candidate response | State, audit and recovery |
| --- | --- | --- |
| Missing, unknown or wrongly typed method fields | `SCHEMA_MISMATCH` when a trusted correlation ID is available; malformed outer framing may close the connection. A well-shaped field with an invalid value (for example, a unit other than Celsius) is `INVALID_ARGUMENT`. | Reject before Core dispatch: no run/invocation transition and no quota charge. Current parsing collapses both cases to `INVALID_ARGUMENT`; it does not establish a structured error for every malformed frame. Resolve this gap before freezing the wire mapping. |
| Peer identity cannot be established | `UNAUTHENTICATED`. | Close before dispatch; no invocation, quota or Core audit. For an authenticated peer with a disallowed route/domain, use a generic `PERMISSION_DENIED` where a response can safely be returned. Today the daemon closes on peer/route rejection before Core, so that path has no structured method response or Core audit. Decide separately whether bounded transport security events need audit. |
| Grant, run, provider or instance is absent or outside the caller's visible scope | `PERMISSION_DENIED` unless policy permits disclosing absence as `NOT_FOUND`. | Keep inaccessible and absent objects indistinguishable when disclosure would reveal existence. A Core denial records `invocation.deny`; no invocation completion or quota charge. The fixed daemon currently maps missing grants and out-of-scope runs/instances to `PERMISSION_DENIED`. |
| A visible grant is revoked, expired or at a stale policy epoch/authority term | `REVOKED`, `EXPIRED` or `STALE_EPOCH`, respectively. | Deny before new invocation/quota mutation and append `invocation.deny` with the code. Reauthorize; never silently widen or replace the grant. On replay, current authorization still runs before the stored receipt is returned. |
| Unsupported method, inaccessible capability, or incompatible visible capability version | Use `UNSUPPORTED` for an unknown/disabled method or a visible, authorized capability version that this daemon/profile does not implement; use `PERMISSION_DENIED` for a capability outside the caller's visible scope; use `VERSION_MISMATCH` when the requested version differs from the visible grant/context binding. | No dispatch or quota charge. Unknown methods currently close the connection before Core and produce no Core audit; a grant/context version mismatch from Core is audited after grant lookup. This candidate follows REQ-006's `UNSUPPORTED` mapping for unsupported features and REQ-013's requirement to reject incompatible versions. It remains a proposed method mapping pending WP-002 review; it does not set the global error contract. The Core capability-ID guard is unreachable for a different ID under the current fixed context. |
| Same idempotency key and identical binding; or the same key rebound to different inputs | Return the stored receipt with `replayed=true`; otherwise return `CONFLICT`. | Recheck current authorization before replay. A committed replay appends `invocation.replay` and does not charge quota again. A binding conflict appends `invocation.deny`; no second invocation or charge. Revocation committed first denies even an exact replay. |
| Grant quota exhausted; temporary dispatcher capacity exhausted | `RESOURCE_EXHAUSTED`, with `retryable=false` for exhausted grant quota and `retryable=true` for temporary local contention. | Quota denial is audited by Core and does not increment calls. Dispatcher busy is rejected before Core and has no state/audit change. The caller must not treat both cases as the same retry policy. |
| Store/deadline failure before dispatch; reply lost after admission | Use `UNAVAILABLE` only when the operation is known not to have committed. If durable outcome cannot be established, use `OUTCOME_UNKNOWN` and query/reconcile; do not blindly retry an effectful capability. | For this pure mock, an identical retry on a fresh transport message ID with the same invocation, idempotency key and binding is the recovery path: it returns the committed receipt or completes once if no transaction committed. Today the local client maps socket I/O failure to retryable `UNAVAILABLE`, even if the daemon may have committed. That is safe only for this durably deduplicated pure mock; it must not generalize to effectful methods. The current type enum lacks `SCHEMA_MISMATCH`, `TIMEOUT` and `OUTCOME_UNKNOWN`. Add/adjust codes only with an explicit shared-contract and compatibility review. |
| Run uses a lease, or future risk policy requires fresh approval/interlocks | `STALE_LEASE`, `APPROVAL_REQUIRED` or `SAFETY_BLOCKED` only when that condition is implemented and checked. | These are not generic fallbacks for the current pre-provisioned read-only mock. The present run has no lease check and this method does not issue grants or perform physical effects. |

**Self-review finding — retryability is underspecified.** REQ-009 requires a `retryable` field, but this matrix assigns it only for the two `RESOURCE_EXHAUSTED` cases and describes recovery steps elsewhere. The cross-method matrix below proposes cause-based values; maintainers still need to review them before freezing the envelope. Corrected input, refreshed authority, a compatible version, trusted approval or conflict resolution requires a new decision, not automatic replay. Temporary capacity exhaustion or `UNAVAILABLE` after a known non-commit may be retryable with backoff. `OUTCOME_UNKNOWN` must lead to query/reconciliation and must never imply a generic blind retry. Do not derive retryability from an error code alone when it covers different causes. No runtime behavior changes.

#### Concrete cases for review

- **Positive, new call:** an admitted peer invokes the pre-existing queued run with the current scoped grant, expected instance/version and `unit=celsius`. Return a receipt with `simulated=true` and 25.3 °C. The run and invocation become `succeeded`; charge one call; commit `invocation.authorize` and `invocation.complete` atomically with the receipt.
- **Positive, lost reply:** the first call commits but the response is lost. After reconnecting, send a fresh transport message ID with the same logical invocation, key and binding. Recheck current authorization, return the same receipt with `replayed=true`, leave quota at one charge, and append `invocation.replay`.
- **Denial, revoked replay:** retry the exact binding after revocation committed. Return `REVOKED`; preserve the completed receipt and quota, do not return it over this call, and append `invocation.deny` with outcome `REVOKED`. This carries forward the local replay/revoke ordering exercised in [PR #8](https://github.com/JayM0826/PAOS/pull/8).
- **Denial, key rebinding:** reuse the key with a different invocation ID, run, instance or argument digest. Return `CONFLICT`; preserve the original receipt and quota, and append `invocation.deny` with outcome `CONFLICT`.

The Rust Core currently performs authorization before receipt lookup, writes successful state and audit in one SQLite transaction, and records Core denials in that transaction ([`paos-core`](../crates/paos-core/src/lib.rs)). The audit expectations above assume the transaction commits; if audit storage or commit fails, the state change rolls back and a denial row may not be durable. The Linux parser and session handler reject malformed frames and route/peer failures before Core ([`protocol.rs`](../crates/paos-local/src/protocol.rs), [`linux.rs`](../crates/paos-local/src/linux.rs)). Those paths need a decision on structured response and security-event audit; this worksheet does not claim they satisfy a full-system audit requirement. Applicable CTS remain `not_run`.

---

### Self-review: candidate `grant.issue` authority and recovery

This is a proposal for a future authority method under REQ-009/010/011/012/014/034/036/069/070/072. It does not enable issuance over the local daemon. The current CLI method `issue_demo_grant` is explicitly a trusted-operator simulation with fixed demo identities and no trusted consent UI; it is not evidence that production consent or the shared method contract exists.

#### Request fields and canonical grant mapping

| Candidate request field | Required authority-side check and canonical mapping |
| --- | --- |
| Outer domain and authenticated caller | Derive the issuer from the authenticated session and active domain authority; never accept `issuer_id` as a caller assertion. Check current membership, issuer role, epoch and authority term on every new issue and retry. |
| `task_id` | Resolve the task and its owner/domain from authoritative state; verify the subject and requested action are allowed for that task. The shared Grant record has no `task_id`, so persist a separate issuance-to-task binding and require invocation-time verification, or review a versioned canonical schema change. Do not discard the task binding after issue. |
| `subject_id`, `audience_id` | Resolve active members. Subject receives authority; audience is the target device/service principal. Cross-domain authority requires both domain policies and resource-owner approval. |
| `provider_id`, `capability_id`, `capability_version` | Resolve the capability instance and version from the registry. The canonical grant has capability ID/version collections but no `provider_id`; derive provider from the registered instance and verify its relationship to the audience. Do not assume provider and audience are always the same principal, as in the mock example. |
| `ttl_seconds`, `max_calls` | Treat as requested bounds, not authority. Bind the exact effective duration and call limit to trusted approval or a standing rule. An approved authority time source determines `not_before`/`expires_at`; encode canonical UTC date-time strings with consistent expiry semantics. The current pilot's host wall clock is not protected against tampering or rollback, so it is not production time evidence. Reject a request outside the approved scope or obtain fresh consent; never silently enlarge it or change parameters after approval. |
| Omitted canonical fields | Construct `capability_ids`/`capability_versions`, `resource_ids`, `constraints`, `policy_epoch`, `authority_term`, `parent_grant_id`, `delegation_depth` and `status` from authoritative policy. For this root-mock candidate: empty resources (no resource-read rights), offline disabled, current epoch/term, no parent, depth zero, active status; quotas/budgets and other scope must match the approval display. The current constraint schema has no argument predicate: the mock fixes `unit=celsius`, but general methods need reviewed argument constraints or per-invocation approval. A consent digest alone does not enforce argument scope. Delegation needs separate subset validation. |

#### Consent and durable issue transaction

The current proposal payload has no consent reference, and the method fixtures define no canonical consent-evidence record. REQ-010 and REQ-069 require trusted UI approval or an explicit standing rule bound to the actual action, arguments, resources, domain, provider, cost and validity. A candidate `approval_id` may only locate a server-owned approval record; it is not proof supplied by the caller. For one-time approval, Core verifies provenance, domain, actor, full effective-scope digest, expiry and unconsumed state. For a standing rule, it verifies the current rule and policy revision. For the mock, the approved argument is exactly `unit=celsius`; a broader method must either enforce approved argument constraints in its grant or ask for consent at invocation. Missing approval or a mismatch returns `APPROVAL_REQUIRED`; a self-asserted approval never issues authority.

For a new operation, the candidate atomic transaction is: recheck issuer authority and policy; validate task/registry references; resolve the exact effective grant; validate and consume the bound approval (or record the standing-rule version); persist the canonical grant, task binding and idempotency binding; append the grant decision audit; then commit. The audit should record issuer/actor, domain, task, actual capability version, grant decision, time, result and a scope/approval digest, but not raw consent text or credentials. Any failed insert, audit write or commit must roll back grant creation and approval consumption together. The result identifies the issued grant and effective scope; its ID is not a bearer credential.

Use a key scope of authenticated issuer + domain + `grant.issue` + idempotency key. Bind it to a canonical digest of every requested/effective field and approval or standing-rule reference. Same key with a different digest returns `CONFLICT`; concurrent identical requests create one grant. Keep a durable result/tombstone under an approved retention policy. If storage is full, fail closed with `RESOURCE_EXHAUSTED`; do not evict an unexpired binding.

- **Lost reply after commit:** an identical retry on a fresh transport message ID rechecks current issuer authority and returns the same issuance result; it does not consume approval again or create another grant. Record the replay decision in audit without duplicating the grant. If that grant has since expired or been revoked, return a scoped lifecycle result/error and never reactivate it. A new grant requires a new operation key and any fresh approval required by policy.
- **No commit / unknown commit:** an atomic transaction leaves the grant and idempotency result together or neither. Retry only with the same logical key and exact binding. If the service cannot establish durable outcome, return/query `OUTCOME_UNKNOWN`; never generate a replacement grant on a new key. Existing CLI retry by grant ID returns `CONFLICT` for a duplicate ID and has no operation-key receipt lookup, so it does not yet demonstrate this recovery behavior.

**Self-review finding — the response flag and approval-replay distinction were incomplete here.** The candidate `grant.issue` outcomes list errors for malformed input, bounds, authorization, consent, idempotency conflict and stale epoch, but do not assign `retryable`. A retry after a known non-commit must recheck current authority and confirm either that the same one-time approval remains valid and unconsumed, or that the same standing-rule ID and revision remain current, valid, and bound to the exact request. A committed lost-reply recovery is different: reconcile the durable operation key, recheck current issuer authority and grant lifecycle, and return the stored issuance result without requiring the one-time approval to remain unconsumed or consuming it again. If the result cannot be established, use `OUTCOME_UNKNOWN` and reconcile rather than blindly resubmitting. Correcting input, renewing consent or refreshing authority is not an automatic replay. No runtime behavior changes.

#### Candidate outcomes and cases

- Malformed shape → `SCHEMA_MISMATCH`; out-of-range TTL/quota → `INVALID_ARGUMENT`; unauthorized issuer or inaccessible task/subject/target → scoped `PERMISSION_DENIED`; missing or mismatched required approval → `APPROVAL_REQUIRED`; changed binding under a used key → `CONFLICT`; stale authority epoch → `STALE_EPOCH`. A visible but incompatible capability version needs a reviewed `VERSION_MISMATCH`/`UNSUPPORTED` mapping. Do not disclose whether an inaccessible task or principal exists. The current Rust `Code` enum lacks `SCHEMA_MISMATCH`, `APPROVAL_REQUIRED`, `TIMEOUT` and `OUTCOME_UNKNOWN`; adding these to a method contract needs explicit compatibility review.
- **Positive:** an authenticated domain issuer requests one call to the registered mock capability for the resolved task and target. Trusted consent displays and approves the exact subject, capability/version, provider, argument `unit=celsius`, one-call limit and expiry. Core creates one root grant with empty resources and bounded constraints, returns its effective scope, and commits one `grant.issue` allow audit. An exact retry returns the same grant reference, appends a replay decision, and does not issue again.
- **Denial:** approval binds `max_calls=1`, but the request changes it to 5. Return `APPROVAL_REQUIRED`; create no grant, do not consume the original approval, and record the denied decision when the caller is authenticated and audit storage commits. The changed request needs fresh trusted review. Also deny an issuer whose authority was revoked before retry, without returning stored grant details.

The current pilot grant row uses local Unix seconds and `task_id`; `issue_demo_grant` inserts a fixed operator-issued row and audits it, but does not model consent, general issuer roles, provider resolution or idempotent lost-reply recovery ([Core implementation](../crates/paos-core/src/lib.rs), [pilot schema](../pilot/schema.sql)). Its time input comes from the host wall clock, not a rollback-protected authority clock. The proposed `grant_scope` result also differs from the shared Grant schema. Keep this method disabled until field mapping, consent source, trusted-time basis, receipt/retry semantics and retention are reviewed. No grant wire format is frozen and applicable CTS remain `not_run`.

---

### Self-review: candidate `grant.revoke` authority, ordering and recovery

This proposal reviews `grant.revoke` against REQ-009/010/011/012/014/023/034/036. It does not enable the method on the daemon. The draft payload contains only `grant_id`; domain comes from the authenticated outer session, and the server derives the actor and current authority. A grant reference is an object selector, never a bearer credential. Revocation is an administrative change to future authority: it does not undo work already performed and does not replace the grantee's consent with issuer authority for unrelated actions.

#### Authorization, transition and response

- Resolve the grant inside the authenticated domain and current policy state. Require an active, authorized domain revoker on every request, including a retry after a lost reply. Never trust caller-provided actor, issuer, domain, status or timestamp fields. Whether the issuer, grant owner, or a distinct domain role may revoke another issuer's grant is a governance decision; the current pilot only permits its fixed operator and issuer scope.
- Atomically record the transition to `revoked` and the revocation decision audit, then acknowledge only after durable commit. A repeat for the same in-scope grant returns `{grant_id, status:"revoked"}` without reactivating it or performing another state transition. Expiration does not undo revocation. A failed write/audit/commit must not report success. The method must not claim that a remote or partitioned target has already received the change.
- A missing grant and a grant outside the caller's visible scope should have indistinguishable responses where disclosure would reveal existence, as required by REQ-009. Within the caller's scope, decide whether absent IDs return `NOT_FOUND` or a generic `PERMISSION_DENIED`; the current pilot audits `NOT_FOUND` for an absent in-scope ID. Unauthorized callers receive `PERMISSION_DENIED` without a grant-state disclosure. Malformed payloads need the reviewed structured schema error; storage or transport failure must not be reported as a confirmed revocation.
- Revoke authorization is a privileged domain action. It does not require the grantee to consent to loss of authority, but it must come from an authenticated, currently authorized actor and be auditable. A trusted interface may confirm the selected grant and its effective scope to reduce accidental revocation; a confirmation screen is not itself authority.

#### Retry, audit and concurrency semantics

The candidate request has no separate logical operation key. Since the intended change is the monotonic target state `revoked`, retry by the same stable grant reference can be state-idempotent: after re-authentication, the caller observes the revoked result and cannot issue a second transition. This depends on grant IDs never being recycled. The method still needs a decision on whether an authorized repeated request appends a bounded `grant.revoke.replay` audit event or whether audit records only the first state transition. Do not silently label a repeat as a new revocation decision without defining the event semantics. If operation-level receipts are later needed, add a versioned idempotency field and retain its binding/tombstone; do not infer one from `message_id`.

SQLite `BEGIN IMMEDIATE` currently serializes local revocation and invocation transactions. The existing test covers replay/revocation commit order and contention:

- If an invocation or exact replay commits first, it may return its prior receipt, and the later revoke prevents subsequent invocation/replay. A response arriving after the revocation does not mean the earlier committed work was undone.
- If revocation commits first, a new invocation and a replay of an old receipt are denied as `REVOKED` before returning a result.
- Concurrent requests must have one ordered audit history consistent with the committed state. Revocation cannot roll back quota already consumed or reverse an external effect.

This local ordering says nothing about disconnected devices. Under REQ-012, cached/offline grants can remain usable until the relevant target receives and validates the revocation or a newer policy epoch; do not promise immediate global effect. High-risk actions fail closed when current revocation/epoch status cannot be established. For delegated grants, the target must reject descendants whose parent is revoked, or validate an authoritative revocation chain; the current pilot has no parent/child grant model. Revoking one grant is also not member/device/key revocation: a compromised identity requires credential revocation, epoch advancement, key rotation and termination of later sessions. Previously disclosed data or completed effects cannot be recalled.

**Self-review finding — revoke needs an operation identity before automatic retry can be approved.** The proposal defines state-idempotent recovery after a lost reply, but `grant_id` identifies the target object, not this revoke operation. Repeated-audit behavior is also unresolved. The cross-method matrix therefore keeps revoke errors non-retryable until the contract defines either an operation key/receipt or a bounded, auditable repeat rule. Every recovery must reauthenticate and recheck current revoke authority, and must not imply that disconnected targets received the revocation. No runtime behavior changes.

#### Candidate cases and current evidence

- **First revoke:** an authenticated, in-scope revoker selects an active grant. The server rechecks current authority, atomically marks it revoked and commits one state-change audit before returning the revoked result.
- **Lost reply:** the commit succeeds but the response is lost. After reconnecting, the same actor reauthenticates and retries the same grant reference; if still authorized, the server returns the already-revoked state without another mutation. If the actor lost authority, return a scoped denial and do not reveal the grant's lifecycle state.
- **Out of scope / absent:** use the same response when needed to prevent object-existence disclosure. Append a denial audit only when identity and audit storage are available; do not mutate the grant.
- **Invoke/revoke race:** assert both transaction orders, including a stored-receipt replay, and verify that audit sequence, quota, grant status and returned result agree. Explicitly state that an already committed effect is not cancellable by revocation.
- **Partition / delegated grant:** deny a high-risk use when current epoch/revocation cannot be checked. On reconnection, reconcile the durable revocation before permitting a cached child grant; do not treat an offline acknowledgement as global propagation.

The pilot currently implements a narrower local behavior: `revoke_demo_grant` checks the fixed operator, updates a grant scoped by ID/domain/issuer in an immediate transaction, and records the state-changing allow audit atomically. An absent in-scope grant and a permission denial are audited. A second revoke returns success but adds no replay audit. Tests cover absent ID, disabled issuer, lost CLI response/retry, post-revoke denial, and replay-versus-revoke order. They do not prove multi-issuer governance, grant-lineage propagation, trusted confirmation, global/offline propagation, or the daemon method. Keep `grant.revoke` disabled on the daemon until role scope, response disclosure, replay-audit policy, delegation behavior, durable storage and propagation semantics are decided. Applicable CTS remain `not_run`.

---

## Candidate cross-method retryability matrix

This is a conservative review proposal, not a frozen error contract. Here, `retryable=true` means a client may resend the same logical operation after a temporary blocker clears, using bounded backoff, the same operation identity and exact binding, and a newly authenticated session with current authority rechecked. Before a method or transport profile is frozen, it must define both a finite attempt limit and an overall retry deadline; this worksheet selects no numeric values. A same-operation exact-key resend used for recovery or reconciliation counts against that same attempt and time budget, even if it is not a blind retry. Once either limit is reached, stop resending; continue only through a separately specified, non-effecting query with its own finite limits, or use operator/human resolution. If reconciliation is unavailable and a commit may have occurred, preserve `OUTCOME_UNKNOWN`; if the service has established no commit, report that known failure instead. Never create a fresh operation key just to evade the limit. `retryable=false` means no automatic resubmission; correct the request, obtain a new decision, or reconcile the prior outcome first.

**Timeout and internal-error classification.** Elapsed time alone does not prove non-commit, completion, or cancellation. A `TIMEOUT` may be marked retryable only when the service establishes that no commit occurred and the method supports bounded recovery with the same operation identity and exact binding. If the operation may have committed, return `OUTCOME_UNKNOWN` with `retryable=false` and reconcile first. An exact-key `capability.invoke` request can reconcile only the current durable-key-deduplicated pure mock. For `grant.issue`, a known-non-commit retry additionally requires a durable operation-key check and either the same valid, unconsumed one-time approval or the same current, valid standing-rule revision bound to the exact request. If the key instead maps to an already committed issuance, reconciliation returns that stored result after current issuer-authority and grant-lifecycle checks; the consumed approval must not block this replay or be consumed again. If the result cannot be established, retain `OUTCOME_UNKNOWN`. The current proposal does not yet implement the grant operation receipt or approval record. `grant.revoke` has no operation key or receipt, so a timeout cannot trigger automatic resubmission; first read the authorized grant state and transition audit, then make a new decision. This worksheet assigns no fixed retry flag to `INTERNAL`; use the same commit-knowledge rule and never imply that an ambiguous outcome is safe to repeat.

| Method | Candidate `retryable=true` cases | Candidate `retryable=false` cases and recovery rule |
| --- | --- | --- |
| `capability.invoke` | Temporary dispatcher/capacity failure, or `UNAVAILABLE`/`RESOURCE_EXHAUSTED` when the service establishes no commit or full rollback. For this pure mock only, the local profile may also expose retryable `UNAVAILABLE` after a request may have committed: socket loss, an expired/future response or unavailable client clock that prevents receipt validation, and failure to deliver the already-committed receipt. Recover using a new per-call transport message ID but the same invocation ID, idempotency key and canonical binding; reauthenticate and recheck current authorization. This profile-specific exact-key replay is reconciliation, not blind retry, and is safe only because the mock durably deduplicates and returns the stored receipt. The new message ID, same logical binding and authorization recheck follow the accepted [ADR-025](../spec/adr/ADR-025-local-message-freshness-and-replay.md); counting recovery resends against the same bounded attempt and total-time budget is this worksheet's candidate rule. The physical [PR #118](https://github.com/JayM0826/PAOS/pull/118) baseline demonstrates one database-path rollback case, not all failure causes. | Malformed/invalid input, unsupported or incompatible version, auth/scope/grant/lifecycle denial, hard quota exhaustion, `CONFLICT`, safety/security denial, or generic `OUTCOME_UNKNOWN` without a method-defined reconciliation path. After the retry budget is exhausted, do not send another exact-key request under the label “reconciliation”; use a separately specified bounded query or operator/human resolution. The local profile exception does not apply to other methods or effectful capabilities, which need provider-specific intent/idempotency and reconciliation. |
| `grant.issue` | A transient capacity/storage failure or `UNAVAILABLE` only when the atomic transaction is known not to have committed. Retry with the same issuer + domain + method + idempotency key and exact request/approval binding after capacity recovers; recheck current authority and confirm either that the same one-time approval remains valid and unconsumed, or that the same standing-rule ID and revision remain current, valid, and bound to the exact request. | Malformed/bounds, unauthorized issuer, missing or changed approval, stale authority, incompatible version, key-binding `CONFLICT`, expired/revoked lifecycle result, hard quota, or `OUTCOME_UNKNOWN`. Reconcile by the durable operation key; the contract must define whether this is a lookup or exact-key resend. If it identifies a committed issuance, recheck current issuer authority and grant lifecycle, then return the stored result without requiring the approval to remain unconsumed or consuming it again. If outcome cannot be established, retain `OUTCOME_UNKNOWN`; do not create a replacement grant. |
| `grant.revoke` | None under the current candidate. After adding an operation key/receipt and defining repeat-audit behavior, a known-no-commit transient failure may be `true` for the same key and binding after current authority is rechecked. | Validation, permission/scope/lifecycle errors and `OUTCOME_UNKNOWN` remain `false`. No error is automatically retryable under the current draft because it has no operation-level key/receipt and repeat-request audit semantics are unresolved. `grant_id` alone identifies the target, not this revoke operation. On an unknown outcome, first reconcile authoritative grant state and transition audit; always recheck current authority. |

Across all methods, a generic `OUTCOME_UNKNOWN` response has `retryable=false` and requires reconciliation. An exact-key request may itself serve as reconciliation for `capability.invoke` or `grant.issue` only if the method contract explicitly guarantees deduplication and returns the stored result; clients must treat it as operation recovery, not a blind retry. Every such resend counts against the same finite attempt and total-time budget. Once exhausted, continue only through a separately specified, non-effecting query with its own finite limits, or use operator/human resolution. The local `capability.invoke` post-send/post-dispatch `UNAVAILABLE` mappings are known pure-mock exceptions to the proposed generic error semantics, not a precedent for other methods. Never map one error code to a fixed flag if that code includes both permanent quota exhaustion and temporary capacity exhaustion. Each selected transport/profile must supply finite retry-attempt and total-time limits before the method contract is frozen. On budget exhaustion, stop automatic resubmission and all same-key resends. Reconcile only through the separately specified, bounded, non-effecting query; if it is unavailable and a commit may have occurred, retain `OUTCOME_UNKNOWN` for operator/human resolution; if the service has established that no commit occurred, retain the known failure instead. No new operation key may be created to bypass the budget. The error enum and wire compatibility still need maintainer review. No schema or runtime behavior changes in this worksheet.

---

## Normative minimums already fixed by the English architecture

These requirements are the baseline for every candidate method in this worksheet; they are not optional owner preferences. Values, wire details, and implementation evidence that the architecture does not specify remain open below.

- **REQ-009/010:** Default deny. Core and the target executor enforce authorization against the authenticated session, domain and grant. Errors must not disclose another principal's object existence and include `code`, `message`, `retryable`, and `correlation_id`. Natural language, model output and client-supplied claims cannot grant rights. Consent comes from a trusted UI or explicit standing rule and binds the actual action, arguments, resources, domain, provider, cost and validity; a material parameter change needs fresh consent.
- **REQ-011/012:** Child grants are verifiable subsets of parents, with target-side chain/revocation checks and atomic budget reservations. High-risk actions and new high-privilege grants fail closed. Offline revocation is not immediate; eligible low-risk offline grants must be short, count- and scope-limited, and reconciled after reconnect. Without trusted time, an offline grant must not be reused after reboot.
- **REQ-013:** Capabilities declare input/output JSON Schemas, execution mode, effects, data class, minimum security, resource/feature requirements, grants, timeout, idempotency, cancellation/recovery, events, provider and version. Validate inputs and outputs and bound size, resource count, traffic and recursion; reject unknown required fields and incompatible versions. Declarations are candidates, not proof of effects; installers and targets validate behavior.
- **REQ-014:** Pin capability instance/version, canonicalize and hash arguments, and bind task/domain/grant/idempotency key. An identical duplicate returns prior state; reuse of the same key with changed arguments is rejected. Replay still requires current authorization. Never blindly retry an effectful unknown outcome without provider idempotency.
- **REQ-023:** Bind sender identity to the authenticated session; check message replay and time; bound message size, chunk count, rate, outstanding work and retries; time out abandoned fragments. The architecture sets no numeric freshness window or retry count.
- **REQ-034:** Audit actor/domain/task/run/invocation, actual capability version, grant decision, argument digest, time, result and costs. Exclude sensitive bodies and raw credentials from ordinary logs; define access/retention controls. Sequence digests or signed receipts add tamper evidence (not absolute immutability), and users can export/review security events.
- **REQ-036/038:** Use stable fields, explicit states and error codes, major/minor compatibility rules, strict validation of security-critical records and explicit extensions. Progress through small end-to-end testable slices, tracking schemas/state machines/CTS and distinguishing mocks from real effects.
- **REQ-045:** Persist critical authority, transaction and lifecycle journals before acknowledgement. Define quotas, recovery reserve, encryption, failure recovery and user-asset tiers; storage exhaustion must not destroy critical state. The architecture sets no universal quota or retention period.

**Scope limit:** this worksheet's current invocation slice is a synchronous local temperature mock. It does not implement offline grants, real transactions or high-risk physical effects, or the asynchronous query/cancel and sequenced/backpressured streaming forms in REQ-014; those need separate method contracts and acceptance evidence.

## Maintainer decisions where details remain open

The following choices are not fully specified by the architecture and must not be silently inferred from the mock. They are not claims that the current implementation has completed the contract. Keep grant administration disabled on the daemon until its consent, identity and persistence rules are approved.

| Decision | Draft and canonical contract | Resolve before |
| --- | --- | --- |
| Grant record mapping | The proposal adds `task_id` and `provider_id`, uses one `capability_id`, and accepts `ttl_seconds`/Unix-second validity. The canonical grant record has no `task_id` or `provider_id`, supports capability/version sets, and stores `not_before`/`expires_at` as date-time strings. Decide where task binding lives, how provider relates to audience/registry state, how the remaining canonical fields are populated, and how time is converted without weakening bounds. | Persisting grants through a shared method or freezing its IDL/migration. REQ-036, REQ-070, REQ-072; CTS-079/081 remain `not_run`. |
| Trusted consent evidence | REQ-010 fixes what approval must bind, but the repository has no canonical consent-evidence record schema. Before implementation, define a server-owned record and how its trusted provenance is established. Candidate fields for review: approval ID/reference; approver and actor/domain; action, capability instance/version, canonical argument and resource digests; provider; cost/budget; validity; and either one-time nonce/consumption state or standing-rule ID/revision. Candidate transaction rule: commit grant creation and one-time approval consumption atomically; approve this behavior before enabling it. The proposed `approval_id` is only a lookup reference, never proof from the caller; this candidate field set does not create a new schema. | Enabling `grant.issue` or describing the consent path as implemented. |
| Identity and storage boundary | The optional two-account profile in [ADR-024](../spec/adr/ADR-024-separate-linux-accounts.md) and merged [PR #115](https://github.com/JayM0826/PAOS/pull/115) is implemented for the local mock; same-account remains the default. The service UID owns the daemon and database and remains trusted alongside root; processes sharing that UID share its filesystem authority. This does not establish production isolation. Review UID/GID provisioning and reuse, deployment trust, and the effect of admission changes on established sessions before broadening the threat model. CTS-079/080 remain `not_run`. | Expanding the daemon threat model or making isolation claims. REQ-009/071; CTS-079/080 remain `not_run`. |
| Time and retry semantics | The local method uses relative TTL and Unix seconds; the canonical record uses date-time values. The self-review proposes a durable issuer/domain/method/key binding and atomic grant-plus-receipt commit, but trusted-clock behavior, time conversion, retention, lifecycle changes after issue and reboot recovery remain open. The current CLI returns `CONFLICT` for a repeated grant ID rather than recovering its prior result. | Enabling grant administration or freezing retry behavior. REQ-012/014/036; CTS-012/014/023 remain `not_run`. |
| Revoke authority and descendants | The payload identifies only a grant. Decide whether authority follows the original issuer, grant owner or a domain revoker role; whether revoked parents immediately invalidate descendants at connected targets; and how offline targets reconcile revocation. A single-grant state change is not membership/device/key revocation. | Enabling `grant.revoke` or claiming global/instant revocation. REQ-009/011/012; CTS-009/012/079 remain `not_run`. |
| Revoke replay and audit | Retrying the same grant ID is state-idempotent, but the draft has no operation key and the pilot records only the first state transition. Decide whether a repeat creates a replay/security audit event, what the structured response reveals for absent/out-of-scope grants, and how receipt/tombstone retention works if operation IDs are added. | Freezing revoke response and audit semantics. REQ-014/023/034/036; CTS-014/034/082 remain `not_run`. |
| Method error mapping | The canonical 25-code vocabulary is already defined in `spec/contract.json:error_codes`; the current Rust pilot `Code` enum implements 13 of those codes. Maintainers still need to review the cause-based `retryable` proposal, per-method/profile code mappings, compatibility behavior where the selected runtime has no corresponding variant, and identity/object-existence disclosure. `SAFETY_BLOCKED` and `UNVERIFIED_SECURITY` may be mapped only to checks actually performed. This does not ask maintainers to redefine the global code vocabulary. | Freezing the wire contract. REQ-009/036/070; applicable CTS remain `not_run`. |

The existing `capability.invoke` mock slice remains limited to its pre-provisioned grant and simulated temperature operation. The proposal/schema verifiers check shapes and pairings only; they do not settle these decisions or prove runtime authority. After review, update the shared schema, migration/version rules and negative tests together.

## Review and evidence before WP-011

- ADR-004 and ADR-007 must settle local peer identity, consent, clock/epoch behavior and error disclosure. Exercise mismatched sender, nonmember, wrong provider and revoked/expired replay.
- ADR-005 must settle duplicate issue and commit/ack loss for each method. Exercise simultaneous replay/revoke and an interrupted write, and record the observed ordering.
- ADR-012 must settle schema mapping, limits, version negotiation, and canonical errors. Exercise unknown required fields, incompatible versions, and arguments outside the fixed input.
- ADR-009 must settle the isolation boundary before expanding beyond the built-in mock. ADR-020 remains the separate publication and governance decision.

Candidate traceability is REQ-009–014, REQ-017–019, REQ-023/034/036/038 and REQ-069–072. Relevant system-test candidates include CTS-009/013/014/023 and CTS-079–082. Use [the evidence mapping](TRACEABILITY.md) for pilot coverage. Full-system CTS status stays `not_run` until each canonical case has its own execution evidence.

## 中文

**维护者评审草案。** 从确定性的本地读数开始，先评审三个方法的权限与持久化语义。服务端确认对端身份，客户端提供域和对象引用，权威端从可信状态查询成员资格、同意记录、提供者、版本、epoch、term 与时间。请求里的发送者、时间戳、授权 ID 和所有者字段只用于与可信来源核对。

| 方法 | 候选输入和结果 | 授权与失败处理 |
| --- | --- | --- |
| `grant.issue` | 任务、主体、受众或提供者、能力及版本、期限和配额。返回授权引用及实际生效范围。 | 仅获准的域签发者可调用，并按可信确认渠道或明确的常设规则核对实际操作、参数、资源、域、提供者、费用及有效期。实质变更需重新确认。用规范错误处理缺少同意、版本不匹配和数值超界。评审签发后应答丢失怎样找回原授权，防止二次签发。 |
| `grant.revoke` | 域内授权引用。返回当前撤销状态。 | 仅对应域的授权管理者可调用。先持久化再确认。相同授权范围的重复请求应能确认已撤销。当差异会泄露对象是否存在时，对无权访问和不存在的引用返回无法区分的响应。调用者作用域内的错误码映射待评审。 |
| `capability.invoke` | 调用 ID、独立幂等键、执行引用、能力实例及版本、授权引用和固定参数 `unit=celsius`。服务端从执行记录查明任务并计算规范化参数摘要。返回调用及执行引用和模拟读数。 | Core 和目标执行器均须约束调用。每次核对身份、域、执行与任务关系、提供者、版本、epoch/term、期限与撤权。仅首次获准调用扣额。相同绑定且当前授权有效才返回已有回执。相同 ID 改绑到另一有效授权时返回 `CONFLICT`。 |

区分消息 ID、关联 ID、持久调用 ID 与逻辑幂等键。错误包含 `code`、`message`、`retryable` 和 `correlation_id`。重新认证后，仅对已经定义去重规则的调用用新消息 ID 发送同一业务绑定和幂等键。签发重试、键作用域、参数规范化、期限和取消仍待评审。纯模拟在同一事务内保存配额、结果和审计。外部副作用需评审持久意图与对账。

规范授权记录描述能力、版本、资源与约束，任务绑定的持久位置仍待评审，因为记录没有 `task_id`。本地拟从在线根授权开始，空资源列表不给予资源读取权限。委托及离线授权单独评审。通用消息体需由逐方法 IDL 补足验证。对存在租约的执行记录，服务端还需核对当前 fencing 状态。时间来源独立于请求时间戳。

## 候选载荷与恢复语义

[方法载荷 Schema](../spec/proposals/wp-002-local-methods.schema.json) · [虚构样例](../spec/proposals/wp-002-local-method-examples.json) · [本地传输提案](WP-002-LOCAL-TRANSPORT-PROPOSAL.md)

运行 `python tools/verify_wp002_proposal.py` 检查请求、结果和错误的结构，包括拒绝自报调用者身份及重复填写外层域字段。此 Schema 只约束内层载荷。解析、版本协商、关联 ID 一致性、字节限制和权限仍需在各自边界执行检查。评审样例没有运行后台服务。

- **签发与应答丢失。** 幂等键候选作用域为已认证签发者、域、签发方法及键。与新授权一并持久化校验后的操作绑定、授权引用和任务限制。重试先复查当前签发权限。请求绑定一致且授权有效时返回原回执，已过期或撤销则按作用域报错。同一可访问键绑定不同参数时返回冲突。重试不得推进或延长原授权。设定存储上限，容量不足时拒绝新操作。保留绑定或墓碑，直至获批的保留策略可阻止键被意外复用。
- **任务与调用绑定。** 共享授权记录没有 `task_id`，本地签发记录保存任务限制。请求可引用执行，服务端从可信执行记录查出任务及域。缺少绑定时拒绝。调用键的候选作用域为已认证主体、域、调用方法及键。幂等键与调用 ID 分开持久化，并绑定执行、授权、能力实例及版本、规范化参数。有效期由服务端时间确定。本地模拟中，`not_before` 和 `expires_at` 是服务端签发的 Unix 秒，达到截止秒即过期。实质不同的请求需要新键及适用的确认。
- **撤权与重放顺序。** [既有本地测试](https://github.com/JayM0826/PAOS/pull/8)覆盖 SQLite 两种提交顺序及实际竞争。重放先提交则用原回执且不重复扣额，撤权先提交则拒绝重放。重开后拒绝仍有效，时间戳相同也能核对审计序号。本提案仅为纯模拟沿用该规则。即使重放先提交，应答也可能在后续撤权后才到达。外部副作用需另行评审持久意图和对账。

### 自评审：候选 `capability.invoke` 错误映射

这是依据 REQ-009、REQ-010、REQ-013、REQ-014、REQ-023、REQ-034 和 REQ-036 写出的评审提案，仅适用于预先配置、无外部副作用的温度模拟能力；不冻结外层信封或通用 RPC 契约。

| 条件 | 候选响应 | 状态、审计与恢复 |
| --- | --- | --- |
| 方法字段缺失、未知或类型错误 | 能确认可信关联 ID 时返回 `SCHEMA_MISMATCH`；外层帧格式错误时可关闭连接。字段结构正确但值无效（如单位不是摄氏度）返回 `INVALID_ARGUMENT`。 | 在 Core 派发前拒绝：不改变执行/调用状态，不扣配额。当前解析器把两类情况都归为 `INVALID_ARGUMENT`，且并非每种坏帧都有结构化错误响应；冻结传输映射前需解决。 |
| 无法确认本机对端身份 | 返回 `UNAUTHENTICATED`。 | 在解析前关闭连接，不产生调用、配额或 Core 审计。对已认证但路由/域不允许的请求，在能安全返回响应时使用通用 `PERMISSION_DENIED`。当前后台在进入 Core 前即关闭身份或路由不符的连接，因此没有结构化方法响应或 Core 审计。是否记录有界传输安全事件需单独决定。 |
| 授权、执行、提供者或实例不存在，或超出调用者可见范围 | 返回 `PERMISSION_DENIED`；只有在策略允许披露不存在状态时才用 `NOT_FOUND`。 | 若披露会泄露对象是否存在，就让无权访问和不存在保持不可区分。Core 内的拒绝会记录 `invocation.deny`；不完成调用、不扣配额。当前固定后台将缺失授权及作用域外执行/实例映射为 `PERMISSION_DENIED`。 |
| 可见授权已撤销、过期或策略 epoch/authority term 过旧 | 分别返回 `REVOKED`、`EXPIRED` 或 `STALE_EPOCH`。 | 新调用拒绝且不改调用/配额，并以对应错误码写入 `invocation.deny`。需重新授权；不得静默扩大或替换授权。重放时仍先核验当前授权，再决定是否返回已存回执。 |
| 方法不支持、能力不可见，或可见能力版本不兼容 | 仅在披露安全时，未知/禁用方法，或本后台/profile 未实现的可见、已授权能力版本，使用 `UNSUPPORTED`；调用者无权查看的能力使用 `PERMISSION_DENIED`；请求版本与可见授权/上下文绑定不同时使用 `VERSION_MISMATCH`。 | 不派发、不扣额。未知方法当前在进入 Core 前关闭连接且没有 Core 审计；Core 查到授权后发现授权/上下文版本不符会写入拒绝审计。该候选区分遵循 REQ-006 对不支持功能返回 `UNSUPPORTED` 的要求及 REQ-013 对不兼容版本拒绝的要求。它仍是 WP-002 待评审的方法映射，不会设定全局错误契约。当前固定上下文下，Core 的能力 ID 检查不可能接受另一个 ID。 |
| 同一幂等键与绑定重试；同一键被改绑到不同输入 | 完整绑定相同则返回原回执并标记 `replayed=true`；否则返回 `CONFLICT`。 | 返回原回执前重新检查当前授权。已提交的重放写入 `invocation.replay`，不重复扣额。改绑冲突写入 `invocation.deny`，不创建第二次调用或扣额。若撤权先提交，即使精确重放也应拒绝。 |
| 授权配额耗尽；本地派发器暂时无容量 | 两者均返回 `RESOURCE_EXHAUSTED`，但前者 `retryable=false`，后者 `retryable=true`。 | 配额拒绝由 Core 审计且不增加调用数；派发器忙在 Core 之前拒绝，不改状态、不写 Core 审计。调用方不能对两种情况采用相同重试策略。 |
| 派发前存储/期限失败；受理后应答丢失 | 仅当确定操作未提交时返回 `UNAVAILABLE`。无法确认持久结果时用 `OUTCOME_UNKNOWN` 并查询/对账；有副作用的能力不得盲目重试。 | 对此纯模拟能力，恢复方式是换新的传输消息 ID，但保持相同调用、幂等键和绑定后重试：若已提交则返回存储回执，若未提交则只完成一次。当前本地客户端会把套接字 I/O 失败映射为可重试的 `UNAVAILABLE`，即使后台可能已提交；这仅因该纯模拟有持久幂等去重才安全，不能推广到有副作用的方法。当前类型枚举还缺少 `SCHEMA_MISMATCH`、`TIMEOUT` 和 `OUTCOME_UNKNOWN`。 |
| 执行带租约，或未来风险策略要求重新确认/安全联锁 | 只有对应检查真实实现后，才使用 `STALE_LEASE`、`APPROVAL_REQUIRED` 或 `SAFETY_BLOCKED`。 | 这些错误不能作为当前预配置只读模拟能力的通用兜底。当前执行没有租约检查；此方法也不签发授权、不操作真实硬件。 |

**自评审发现——重试语义尚未完整定义。** REQ-009 要求错误对象包含 `retryable`，但该矩阵只为两种 `RESOURCE_EXHAUSTED` 明确赋值，其余情况仅说明恢复动作。下方跨方法矩阵提出了按原因赋值的候选规则，冻结信封前仍须维护者评审。修正输入、刷新权威状态、选择兼容版本、取得可信确认或解决冲突都需要新的决定，不应自动重放。临时容量不足或确定未提交的 `UNAVAILABLE` 可以退避重试。`OUTCOME_UNKNOWN` 必须查询/对账，不能暗示通用的盲目重试。若同一错误码覆盖不同原因，不能只凭错误码决定是否可重试。不改变运行时。

#### 供评审的具体用例

- **成功：首次调用。** 已准入对端使用当前限域授权，调用预先存在且排队中的执行，并指定预期实例/版本及 `unit=celsius`。返回 `simulated=true`、读数 25.3 °C 的回执。执行与调用转为 `succeeded`，扣一次配额，并在同一事务中提交 `invocation.authorize`、`invocation.complete` 和回执。
- **成功：应答丢失。** 首次调用已提交但响应丢失。重连后使用新传输消息 ID，并保持原业务调用、幂等键及绑定。重新核验当前授权，返回同一回执并标记 `replayed=true`，配额仍只扣一次，新增 `invocation.replay`。
- **拒绝：撤权后的重放。** 撤权已提交后重试原样调用。返回 `REVOKED`；保留既有回执及配额，但本次不向调用方返回该回执；写入结果为 `REVOKED` 的 `invocation.deny`。该规则沿用 [PR #8](https://github.com/JayM0826/PAOS/pull/8) 覆盖的本地重放/撤权顺序。
- **拒绝：幂等键改绑。** 用原键换成不同调用 ID、执行、实例或参数摘要。返回 `CONFLICT`；保留原回执和配额，写入结果为 `CONFLICT` 的 `invocation.deny`。

当前 Rust Core 在查询回执前先核验授权；成功状态和审计在同一 SQLite 事务中写入；Core 内拒绝也在该事务记录（见 [paos-core](../crates/paos-core/src/lib.rs)）。以上审计预期以事务成功提交为前提；若审计写入或提交失败，状态变更会回滚，拒绝事件也可能无法持久化。Linux 解析器及会话处理器会在进入 Core 前拒绝坏帧、错误路由或对端（见 [protocol.rs](../crates/paos-local/src/protocol.rs)、[linux.rs](../crates/paos-local/src/linux.rs)）。这些路径还需决定结构化响应及安全事件审计；本评审表不声称它们已满足完整系统审计要求。适用 CTS 仍为 `not_run`。

---

### 自评审：候选 `grant.issue` 权限与恢复语义

这是依据 REQ-009/010/011/012/014/034/036/069/070/072 写出的未来权威方法提案，不会开放本地后台签发。当前 CLI 方法 `issue_demo_grant` 明确是使用固定模拟身份的可信操作者演示，没有可信同意界面；它不能证明生产同意流程或共享方法契约已经存在。

#### 请求字段与规范授权记录的映射

| 候选请求字段 | 权威端检查及规范映射 |
| --- | --- |
| 外层域与已认证调用者 | 从认证会话及当前域权威中取得签发者；不得接受调用者自报的 `issuer_id`。每次新签发和重试都核验当前成员资格、签发角色、epoch 和 authority term。 |
| `task_id` | 从权威状态解析任务、所有者及所属域，确认主体和请求动作适用于该任务。共享 Grant 记录没有 `task_id`；因此要单独持久化“签发记录到任务”的绑定，并在每次调用时核验，或评审带版本的规范 Schema 变更。签发后不能丢弃任务绑定。 |
| `subject_id`、`audience_id` | 解析当前有效成员。subject 是取得权限的主体；audience 是目标设备/服务主体。跨域授权需同时满足两个域的规则及资源所有者批准。 |
| `provider_id`、`capability_id`、`capability_version` | 从注册表解析能力实例及其公布版本。规范 Grant 有能力 ID/版本集合，但没有 `provider_id`；应从已注册实例解析提供者，并核验其与受众的关系。模拟样例里 provider 与 audience 相同，不应推广为通用假设。 |
| `ttl_seconds`、`max_calls` | 这是请求边界，不是权限本身。须将最终生效时长和调用上限绑定到可信确认或常设规则。经批准的权威时间源决定 `not_before`/`expires_at`；规范使用 UTC 日期时间字符串，过期边界语义须保持一致。当前 pilot 的宿主墙上时钟可被回拨或篡改，不能作为生产时间证据。超出已批准范围时拒绝或重新确认；审批后不得静默扩大范围或改变参数。 |
| 候选请求遗漏的规范字段 | 由权威策略生成 `capability_ids`/`capability_versions`、`resource_ids`、`constraints`、`policy_epoch`、`authority_term`、`parent_grant_id`、`delegation_depth` 和 `status`。本地根授权候选为：资源列表为空（不给资源读取权）、禁止离线、当前 epoch/term、无父授权、深度为零、状态 active；配额/预算及其他范围必须与审批展示一致。现有约束 Schema 没有参数谓词：模拟能力固定为 `unit=celsius`；通用方法需在授权中强制执行参数约束，或在每次调用时重新确认。仅保存同意摘要无法强制参数范围。委托需单独验证为父授权的子集。 |

#### 同意依据与持久签发事务

当前候选载荷没有同意引用；方法样例也没有规范的同意凭据记录。REQ-010 和 REQ-069 要求经可信 UI 确认或明确常设规则，并绑定实际动作、参数、资源、域、提供者、费用和有效期。候选 `approval_id` 只能作为服务器自有审批记录的索引，不能把调用者提交的字符串当成权威。一次性审批须核验来源、域、主体、完整生效范围摘要、有效期及尚未消费状态；常设规则则核验当前规则与策略版本。模拟能力的审批参数应精确为 `unit=celsius`；通用能力要么在授权中强制执行已批准的参数约束，要么在每次调用时重新确认。缺少所需审批或绑定不符时返回 `APPROVAL_REQUIRED`；调用者自称已经审批不得签发权限。

新操作的候选原子事务：重新核验签发者权限和策略；验证任务与注册表引用；确定最终生效范围；验证并消费绑定审批（或记录常设规则版本）；持久化规范 Grant、任务绑定和幂等记录；追加授权决策审计；最后提交。审计应记录签发者/actor、域、任务、实际能力版本、授权决策、时间、结果及范围/审批摘要，不记录原始同意文本或凭据。任一步插入、审计写入或提交失败，都要一并回滚授权创建和审批消费。返回结果应标识已签发授权及生效范围，同时明确授权 ID 本身不是 bearer 凭据。

幂等键作用域建议为“已认证签发者 + 域 + `grant.issue` + 幂等键”。以所有请求/生效字段及审批或常设规则引用的规范摘要绑定该键。同一键不同摘要返回 `CONFLICT`；并发相同请求只能生成一个授权。按获批保留策略持久保存结果/墓碑；存储容量不足时返回 `RESOURCE_EXHAUSTED` 并拒绝新签发，不能提前删除仍有效的幂等绑定。

- **提交后应答丢失：** 换新的传输消息 ID、用完全相同的逻辑键重试；服务端重新核验当前签发权限并返回同一签发结果，不重复消费审批或创建授权；审计记录此次重放决定。如果原授权期间已过期/撤销，返回有作用域的生命周期结果/错误，不得重新激活。新授权使用新操作键，并按策略重新确认。
- **未提交或提交状态未知：** 原子事务应保证授权和幂等结果同时存在或都不存在。仅按本幂等规则使用相同逻辑键及完全相同绑定重试。若服务端无法确认持久结果，应返回/查询 `OUTCOME_UNKNOWN`，不得换新键生成替代授权。当前 CLI 用授权 ID 重试时会返回 `CONFLICT`，也没有按操作键查询签发结果的功能，因此尚未证明这种恢复行为。

**自评审发现——本节遗漏了响应重试标志，也混淆了一次性审批重试与已提交结果重放。** 候选 `grant.issue` 结果列出格式错误、范围超限、权限、同意、幂等冲突和旧 epoch 等错误，却没有给出 `retryable`。确定未提交后的重试必须重新核验当前权限，并确认同一一次性审批仍有效且未消费，或同一常设规则 ID/版本仍为当前有效并绑定完全相同的请求。提交后回执丢失时则应对账持久操作键，核验当前签发权限及授权生命周期后返回原签发结果；不能要求一次性审批仍处于未消费状态，也不能再次消费。无法确认结果时保留 `OUTCOME_UNKNOWN` 并继续对账，不得盲目重发。修正输入、重新取得同意或刷新权限不应自动重放。不改变运行时。

#### 候选结果与用例

- 载荷结构错误 → `SCHEMA_MISMATCH`；TTL/配额超界 → `INVALID_ARGUMENT`；签发者未授权或任务/主体/目标不可见 → 限定信息的 `PERMISSION_DENIED`；缺少必要审批或审批绑定参数不同 → `APPROVAL_REQUIRED`；已用幂等键绑定不同请求 → `CONFLICT`；authority epoch 过期 → `STALE_EPOCH`。候选映射把请求版本与可见授权/上下文不符归为 `VERSION_MISMATCH`，把本后台/profile 不实现的可见授权版本归为 `UNSUPPORTED`；这只是基于 REQ-006/013 的方法提案，仍待 WP-002 评审。不得泄露调用者无权查看的任务或主体是否存在。当前 Rust `Code` 枚举缺少 `SCHEMA_MISMATCH`、`APPROVAL_REQUIRED`、`TIMEOUT`、`OUTCOME_UNKNOWN`；纳入方法契约前需明确兼容策略。
- **成功：** 已认证的域签发者请求对解析到的任务和目标执行一次注册模拟能力。可信同意界面展示并批准确切主体、能力/版本、提供者、参数 `unit=celsius`、单次上限和有效期。Core 创建资源列表为空、约束有界的根授权，返回实际生效范围，并以同一事务提交一条 `grant.issue` allow 审计。完全相同的重试返回同一授权引用，追加重放决定审计，不重复签发。
- **拒绝：** 审批只绑定 `max_calls=1`，请求却改为 5。返回 `APPROVAL_REQUIRED`；不创建授权、不消费原审批；若调用者已认证且审计存储成功，则记录拒绝决策。变更后的请求需重新走可信确认。若签发者在重试前已失去权限，也应拒绝且不泄露已存授权详情。

当前 pilot 授权行使用本地 Unix 秒和 `task_id`；`issue_demo_grant` 会插入固定的操作者授权并记审计，但不模拟同意、通用签发角色、提供者解析或丢失应答的幂等恢复（见 [Core 实现](../crates/paos-core/src/lib.rs)、[pilot 数据库结构](../pilot/schema.sql)）。它使用宿主墙上时钟，并非可防回拨的权威时钟。候选 `grant_scope` 结果也不同于共享 Grant Schema。字段映射、同意来源、可信时间依据、回执/重试语义与保留期限完成评审前，应继续禁用该后台方法。Grant 方法的 wire 格式尚未冻结，适用 CTS 仍为 `not_run`。

---

### 自评审：候选 `grant.revoke` 权限、顺序与恢复语义

本提案依据 REQ-009/010/011/012/014/023/034/036 评审 `grant.revoke`，不会开放后台方法。候选载荷只有 `grant_id`；域来自已认证的外层会话，服务端从当前权威状态确定操作者和权限。Grant 引用只用于选择对象，不能充当 bearer 凭据。撤权是对未来权限的管理变更：不能撤销已经完成的工作，也不能把签发者权限扩展为对其他行为的授权。

#### 授权、状态转换与响应

- 在已认证域和当前策略状态中解析 Grant。每次调用都要求当前操作者是有效且获准的域撤权者；丢失应答后的重试也必须重新核验。绝不信任调用者提交的 actor、issuer、domain、状态或时间戳。究竟由原签发者、Grant 所有者还是独立域角色撤销他人签发的 Grant，属于治理决策；当前 pilot 只允许固定操作者及其签发范围。
- 在一个原子事务中记录转为 `revoked` 的状态和撤权决策审计，持久提交后才确认。对同一个作用域内的 Grant 重复调用，应返回 `{grant_id, status:"revoked"}`，不重新激活，也不再执行一次状态转换。过期不会取消撤权。写入、审计或提交失败时不能报告成功。不得声称远端或分区中的目标已经收到撤权。
- 若披露会泄露对象是否存在，按 REQ-009 对不存在和调用者不可见的 Grant 返回无法区分的响应。对调用者可见作用域内的缺失 ID，需决定返回 `NOT_FOUND` 还是通用 `PERMISSION_DENIED`；当前 pilot 会对作用域内不存在的 ID 审计 `NOT_FOUND`。未获授权的调用者返回 `PERMISSION_DENIED`，不披露状态。载荷错误需使用评审后的结构化 Schema 错误；存储或传输故障不能伪装成已确认撤权。
- 撤权是有权限门槛的域管理操作。撤掉权限不需要被撤权者同意，但必须由经过认证且当前有权的操作者发起，并可供审计。可信界面可以展示所选 Grant 及其实际范围，减少误操作；确认界面本身不产生权限。

#### 重试、审计与并发语义

候选请求没有独立的逻辑操作键。由于目标是单调状态 `revoked`，同一个稳定 Grant 引用可实现状态幂等：重新认证后，调用者观察到已撤销状态，不会发生第二次状态转换。这依赖 Grant ID 永不回收。仍需决定有权的重复请求是否追加一条有界的 `grant.revoke.replay` 审计，还是只审计首次状态变更。不得把重试悄悄记成一次新的撤权决定而不定义事件语义。若将来需要操作级回执，应通过版本化字段增加幂等键并保留绑定/墓碑；不能拿 `message_id` 代替。

当前 SQLite `BEGIN IMMEDIATE` 会串行化本地撤权与调用事务。已有测试覆盖调用回执重放与撤权的两种提交顺序及竞争：

- 若调用或精确重放先提交，它可能返回原回执；之后提交的撤权阻止后续调用和重放。应答在撤权之后才到达，不代表已提交的工作被撤销。
- 若撤权先提交，新调用以及旧回执重放都必须在返回结果前被拒绝为 `REVOKED`。
- 并发请求的审计序列必须与提交状态一致。撤权不能退回已消耗配额，也不能逆转外部副作用。

本地顺序不能证明断网设备已同步。依据 REQ-012，缓存/离线 Grant 可能继续有效，直到相应目标收到并验证撤权或更新后的策略 epoch；不得承诺全局立即生效。无法确认当前撤权/epoch 状态时，高风险操作必须 fail closed。对委托 Grant，目标必须拒绝父授权已撤销的子授权，或核验权威撤销链；当前 pilot 没有父子 Grant 模型。撤销单个 Grant 也不等于撤销成员/设备/密钥：身份泄露时还须撤销凭据、推进 epoch、轮换密钥并终止后续会话。已经泄露的数据和已完成的副作用无法远程收回。

**自评审发现——批准自动重试前，撤权需要独立的操作标识。** 当前提案规定了应答丢失后的状态幂等恢复，但 `grant_id` 标识目标对象，不标识本次撤权操作；重复请求的审计语义也未决定。因此，下方矩阵暂将现有草案的撤权错误全部设为不可自动重试，直到契约增加操作键/回执或批准有界的重复请求规则。每次恢复都必须重新认证并核验当前撤权权限，且不能暗示断网目标已收到撤权。不改变运行时。

#### 候选用例与当前证据

- **首次撤权：** 已认证且在作用域内的撤权者选择有效 Grant。服务端重新核验权限，在原子事务中将其标记为已撤销并提交一条状态变更审计，然后返回撤销结果。
- **应答丢失：** 撤权已提交但应答丢失。重连后同一操作者重新认证，并对同一个 Grant 引用重试；如果当前权限仍有效，服务端返回已撤销状态，不再次修改。如果操作者已失去权限，则返回限定信息的拒绝，不泄露 Grant 生命周期状态。
- **越权或不存在：** 为避免泄露对象是否存在，必要时返回相同响应。可确认调用者身份且审计存储可用时记录拒绝；不改变 Grant。
- **调用/撤权竞争：** 核对两个事务顺序，包括已有回执重放；验证审计序号、配额、Grant 状态和返回结果彼此一致。明确撤权不能取消已提交的副作用。
- **分区/委托 Grant：** 无法查询当前 epoch/撤权状态时拒绝高风险使用。重连后先对账持久撤权，再允许缓存的子授权；离线确认不能当作全局传播完成。

当前 pilot 实现的是更窄的本地行为：`revoke_demo_grant` 检查固定操作者，在一个立即事务中按 ID/domain/issuer 更新 Grant，并原子记录状态变更的 allow 审计。作用域内的缺失 ID 和权限拒绝会写审计。第二次撤权会成功返回，但不会追加重放审计。现有测试覆盖缺失 ID、停用签发者、CLI 应答丢失后重试、撤权后的拒绝，以及重放与撤权顺序；它们不证明多签发者治理、Grant 继承链传播、可信确认、全局/离线传播或后台方法。域角色范围、响应信息披露、重放审计策略、委托行为、持久化与传播语义决定前，继续禁用后台 `grant.revoke`。适用 CTS 仍为 `not_run`。

---

## 候选跨方法重试矩阵

这是保守的评审提案，不是已冻结的错误契约。此处 `retryable=true` 表示临时阻碍消失后，客户端可以用有限退避重发同一逻辑操作；必须保持相同操作标识和精确绑定，并在新认证会话中重新核验当前权限。冻结方法或传输 profile 前，必须为重试定义有限的最大次数和总时限；本工作表不擅自确定数值。即使把同一操作的精确键重发称为恢复或对账，它仍计入同一次数和总时限预算。任一限额耗尽后停止重发；只有另行定义了有独立有限预算的非执行查询，才可继续查询，否则转由操作者或用户处理。若无法对账且操作可能已提交，则保留 `OUTCOME_UNKNOWN`；若服务已确认未提交，则返回该已知失败结果。不得新建操作键来绕过限额。它不保证请求一定成功。`retryable=false` 表示不得自动重发；应先修正请求、取得新的决定，或对账此前结果。

**TIMEOUT 与 INTERNAL 分类。** 仅仅超时不证明操作未提交、已完成或已取消。只有服务端确认没有提交，且方法支持使用相同操作标识和精确绑定进行有界恢复时，`TIMEOUT` 才可标记为可重试。如果操作可能已经提交，应返回 `OUTCOME_UNKNOWN` 且 `retryable=false`，先进行对账。只有当前具备持久键去重的纯模拟 `capability.invoke` 能通过精确键请求对账。对 `grant.issue`，确定未提交后的重试还须检查持久操作键，并确认同一一次性审批仍有效且未消费，或同一常设规则 ID/版本仍为当前有效并绑定完全相同的请求；若该键对应已提交的签发结果，则在重新核验当前签发权限和授权生命周期后返回已存结果，不要求审批保持未消费，也不再次消费。无法确认结果时继续保留 `OUTCOME_UNKNOWN`。当前提案尚未实现签发操作回执或审批记录。`grant.revoke` 没有操作键或回执，因此超时不得触发自动重发；须先读取有权查看的授权状态和状态转换审计，再作出新决定。本工作表不为 `INTERNAL` 固定指定重试标志；按实际提交结果采用同一规则，绝不暗示未知结果可以安全重复。

| 方法 | 候选 `retryable=true` 情况 | 候选 `retryable=false` 情况与恢复规则 |
| --- | --- | --- |
| `capability.invoke` | 临时调度器/容量故障；或服务端确认未提交/整笔回滚时的 `UNAVAILABLE`/`RESOURCE_EXHAUSTED`。仅对当前纯模拟配置，即使请求可能已经提交，本地配置也可在套接字丢失、响应过旧/超前或客户端时钟不可用导致无法核验回执，以及已提交回执无法交付时返回可重试的 `UNAVAILABLE`。恢复时为本次调用生成新的传输消息 ID，但保留相同调用 ID、幂等键和规范绑定；重新认证并核验当前授权。该配置特有的精确键重放属于对账恢复，不是盲重试；只有因为纯模拟能力会持久去重并返回已存回执才安全。新的单次调用消息 ID、相同逻辑绑定及重新核验授权的恢复方式依据已批准的 [ADR-025](../spec/adr/ADR-025-local-message-freshness-and-replay.md)；将这类恢复重发计入同一有限次数和总时限，则是本工作表提出的候选规则。真实 [PR #118](https://github.com/JayM0826/PAOS/pull/118) ext4 基线只证明一种数据库路径回滚，不覆盖所有失败原因。 | 格式/参数错误、不支持或版本不兼容、身份/范围/授权生命周期拒绝、硬配额耗尽、`CONFLICT`、安全拒绝，或没有方法定义对账路径的通用 `OUTCOME_UNKNOWN`。重试限额耗尽后，不得再以“对账”名义发送精确键请求；只能使用另行定义且有界的查询，或转由操作者/用户处理。本地配置例外不适用于其他方法或有副作用能力；它们还须依赖提供方专属的持久意图、幂等和对账。 |
| `grant.issue` | 仅当暂时的容量/存储故障或 `UNAVAILABLE` 且原子事务确定未提交时。容量恢复后，以相同的签发者 + 域 + 方法 + 幂等键及完全相同的请求/审批绑定重试；重新核验当前权限，并确认同一一次性审批仍有效且未消费，或同一常设规则 ID/版本仍为当前有效并绑定完全相同的请求。 | 格式/范围错误、签发者未授权、缺少或变更审批、authority epoch 过期、版本不兼容、幂等绑定 `CONFLICT`、已过期/撤销的生命周期结果、硬配额或 `OUTCOME_UNKNOWN`。通过持久操作键对账；契约须规定是查询还是精确键重发。如果它对应已提交签发，则重新核验当前签发权限及授权生命周期后返回已存结果，不要求审批保持未消费，也不再次消费。若无法确认结果，则保留 `OUTCOME_UNKNOWN`，不得创建替代授权。 |
| `grant.revoke` | 当前候选方案中没有可设为 `true` 的情况。增加操作键/回执并定义重复审计语义后，只有确定未提交的临时故障，才可能在重新核验权限后以同一键和绑定标记为 `true`。 | 参数、权限/范围/生命周期错误和 `OUTCOME_UNKNOWN` 始终为 `false`。当前草案没有任何错误可自动重试，因为它缺少操作级幂等键/回执，重复请求审计语义也未定。`grant_id` 只标识目标，不标识本次撤权操作。结果未知时先对账权威 Grant 状态及状态转换审计；始终重新核验当前权限。 |

所有方法的通用 `OUTCOME_UNKNOWN` 都设为 `retryable=false`，并要求先对账。只有当方法契约明确保证去重并返回已存结果时，`capability.invoke` 或 `grant.issue` 的精确键请求才可作为对账动作；客户端必须将其视为操作恢复，而非盲目重试。每次此类重发仍计入同一有限次数和总时限预算。限额耗尽后，只能通过另行定义且有独立有限预算的非执行查询继续，或转由操作者/用户处理。对 `grant.issue`，已提交结果的恢复不应再次消费一次性审批；只有在确认原操作未提交后才要求该审批仍未消费。后者未确认时继续保留 `OUTCOME_UNKNOWN` 并对账。本地 `capability.invoke` 在请求发送后或派发后的 `UNAVAILABLE` 映射是当前纯模拟能力的已知例外，不是其他方法可照搬的错误语义。若一个错误码既可能表示永久配额耗尽，也可能表示临时容量不足，绝不能给该错误码固定赋值。每种传输/profile 在契约冻结前都须明确有限的重试次数与总时限。限额耗尽后，停止自动重发和所有同键重发；只有通过另行定义且有界的非执行查询才能对账。若无法使用该查询且操作可能已提交，则保留 `OUTCOME_UNKNOWN` 并交由操作者/用户处理；若服务已确认未提交，则保留该已知失败结果。不得换新操作键绕过限额。错误枚举及 wire 兼容性仍需维护者评审。本评审表不改 Schema 或运行时行为。

---

## 英文架构已明确的规范最低要求

以下要求是本工作表所有方法候选都必须满足的基线，不是维护者可选择省略的偏好。架构尚未规定的具体数值、wire 细节与实现证据，仍由下方列出。

- **REQ-009/010：** 默认拒绝。Core 与目标执行器须根据认证会话、domain 和 grant 核验授权。错误不得泄露其他主体对象是否存在，并须包含 `code`、`message`、`retryable` 和 `correlation_id`。自然语言、模型输出和客户端自报不能授予权限。同意必须来自可信 UI 或明确常设规则，并绑定真实动作、参数、资源、域、提供者、费用和有效期；实质参数变化须重新同意。
- **REQ-011/012：** 子授权须可验证为父授权的权限子集，并由目标检查授权链/撤权，预算在权威端原子预留。高风险动作和新高权限授权必须 fail-closed。离线撤权不即时传播；允许的低风险离线授权必须短期、限制次数和范围，并在重连后对账。没有可信时间时，重启后不得复用离线授权。
- **REQ-013：** 能力须声明输入/输出 JSON Schema、执行模式、副作用、数据等级、最低安全等级、资源/特性要求、授权、期限、幂等性、取消/恢复支持、事件、provider 和版本。输入/输出均须校验，限制大小、资源数、流量和递归；拒绝未知必需字段及不兼容版本。声明只是候选信息而非效果证明，安装端和目标端须验证真实行为。
- **REQ-014：** 固定能力实例/版本，规范化并计算参数摘要，按 task/domain/grant/idempotency key 绑定调用。参数和键均相同的重复请求返回既有状态；同一键改参必须拒绝。重放仍须核验当前授权。结果未知的有副作用调用不得盲目重试，除非提供者具备幂等能力。
- **REQ-023：** 将消息发送者绑定到认证会话；检查重放和时间；限制消息大小、分片数、速率、未完成请求和重试，并为未完成分片设置超时。架构没有规定具体时效窗口或重试次数。
- **REQ-034：** 审计 actor/domain/task/run/invocation、实际能力版本、授权决定、参数摘要、时间、结果和费用。普通日志不得包含敏感正文或原始凭据，并须定义访问/保留控制。序列摘要或签名回执可增加防篡改证据（但不代表绝对不可篡改）；用户可导出/审阅安全事件。
- **REQ-036/038：** 使用稳定字段、明确状态/错误码、主次版本兼容规则，严格校验安全关键记录，并将扩展放入显式扩展字段。按小步端到端验收推进，跟踪 Schema/状态机/CTS，并区分模拟效果与真实效果。
- **REQ-045：** 关键权限、交易和生命周期日志必须在确认前持久化；须定义配额、恢复预留、加密、故障恢复和用户资产分层。存储耗尽不得破坏关键状态。架构没有规定通用配额或保留期限。

**范围限制：** 本工作表当前的调用切片是本地同步温度模拟，不实现离线授权、真实交易或高风险物理效果，也不实现 REQ-014 中异步查询/取消或有序且带背压的流式形式；这些能力还需单独的方法契约和验收证据。

## 仍需维护者决定的具体事项

以下选择未由架构完整规定，不得从模拟器行为中默默推断。它们不是当前实现已完成完整契约的证明。可信同意、身份和持久化规则获批前，后台继续禁用授权管理。

| 决策 | 草案与规范契约差异 | 编码前需解决 |
| --- | --- | --- |
| 授权记录映射 | 提案增加 `task_id` 和 `provider_id`，只用一个 `capability_id`，并接收 `ttl_seconds`/Unix 秒有效期。规范授权记录没有 `task_id` 或 `provider_id`，支持能力/版本集合，并以日期时间字符串保存 `not_before`/`expires_at`。需确定任务绑定位置、提供者与受众/注册表状态的关系、其余规范字段的填充方式，以及不放宽边界的时间转换。 | 通过共享方法持久化授权，或冻结 IDL/迁移前。REQ-036、070、072；CTS-079/081 仍为 `not_run`。 |
| 可信同意证据 | REQ-010 已规定同意必须绑定哪些实际内容，但仓库没有规范的同意凭据记录 Schema。实现前须定义服务器自有记录及可信来源的建立方式。待评审的候选字段：审批 ID/引用、审批者与 actor/domain、动作、能力实例/版本、规范化参数与资源摘要、提供者、费用/预算、有效期，以及一次性 nonce/消费状态或常设规则 ID/版本。候选事务规则是将授权创建与一次性审批消费原子提交，须在启用前获批。`approval_id` 仅是查找记录的引用，绝不是调用方提交的证明；上述候选字段集也没有创建新 Schema。 | 开放 `grant.issue` 或宣称同意流程已实现前。 |
| 身份与存储边界 | 可选双账户配置已按 [ADR-024](../spec/adr/ADR-024-separate-linux-accounts.md) 实现，并通过 [PR #115](https://github.com/JayM0826/PAOS/pull/115) 合入，仅用于本地模拟；单账户仍为默认。服务 UID 拥有后台和数据库，与 root 一样仍在信任边界内；共享该 UID 的进程共享其文件权限。这不构成生产级隔离。扩大威胁模型前，仍需审查 UID/GID 的配置与复用、部署信任，以及准入变化对已建立会话的影响。CTS-079/080 仍为 `not_run`。 | 扩大后台威胁模型或提出隔离承诺前。REQ-009/071；CTS-079/080 仍为 `not_run`。 |
| 时间与重试语义 | 本地方法使用相对 TTL 和 Unix 秒；规范记录使用日期时间。自评审建议以“签发者/域/方法/键”持久绑定，并原子提交授权和回执；可信时钟、时间转换、记录保留、签发后状态变化及重启恢复仍未解决。当前 CLI 重复使用授权 ID 会返回 `CONFLICT`，无法找回原结果。 | 开放授权管理或冻结重试行为前。REQ-012/014/036；CTS-012/014/023 仍为 `not_run`。 |
| 撤权权限与子授权 | 请求只携带 Grant ID。需决定权限属于原签发者、Grant 所有者还是域撤权角色；父授权撤销是否立即使连接目标上的子授权失效；离线目标如何对账。撤销单个 Grant 不等于撤销成员/设备/密钥。 | 开放 `grant.revoke` 或宣称已实现全局/即时撤权前。REQ-009/011/012；CTS-009/012/079 仍为 `not_run`。 |
| 撤权重放与审计 | 重试同一个 Grant ID 在状态上幂等，但草案没有操作键，pilot 只记录首次状态转换。需决定重复请求是否产生重放/安全审计、缺失与越权 Grant 的结构化响应透露哪些信息，以及增加操作 ID 后如何保留回执/墓碑。 | 冻结撤权响应和审计语义前。REQ-014/023/034/036；CTS-014/034/082 仍为 `not_run`。 |
| 方法错误映射 | `spec/contract.json:error_codes` 已定义 25 项规范错误码；当前 Rust pilot 的 `Code` enum 实现其中 13 项。维护者仍需评审上方按原因划分的 `retryable` 提案、逐方法/profile 的错误映射、所选运行时尚无对应枚举项时的兼容处理，以及身份/对象存在性披露规则。`SAFETY_BLOCKED` 和 `UNVERIFIED_SECURITY` 只能映射到实现确实执行的检查。这不是请求重新决定全局错误码词表。 | 冻结 wire 契约前。REQ-009/036/070；适用 CTS 仍为 `not_run`。 |

现有 `capability.invoke` 模拟切片仍只使用预置授权和模拟温度能力。提案及 Schema 校验器只检查结构和消息配对，不能决定上述问题或证明运行时权限。评审完成后，再同步更新共享 Schema、迁移/版本规则及负向测试。

WP-011 之前，按 ADR-004/007 评审对端、可信确认和错误披露，按 ADR-005 核对重复签发及写入和确认中断，按 ADR-012 核对字段、版本、大小及错误码。扩展原型前由 ADR-009 确立隔离边界，ADR-020 单独处理发布和治理。实际证据链接到相应 REQ 与 CTS，完整系统用例仍待执行。
