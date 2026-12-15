# ADR-026 | Durable mock outbox and unknown-outcome recovery

Status — Proposed for maintainer review. This ADR records a design candidate; it does not authorize runtime changes or real effects. Related: English architecture §§10, 20, 21 and 25.3; REQ-014, 017–019, 034, 038 and 045; [ADR-021](ADR-021-local-pilot.md); the approved storage design [PR #83](https://github.com/JayM0826/PAOS/pull/83); ext4 implementation [PR #124](https://github.com/JayM0826/PAOS/pull/124); lifecycle-journal candidate [PR #125](https://github.com/JayM0826/PAOS/pull/125).

## Context

PILOT-001 currently commits a pure simulated invocation, quota and receipt in one SQLite transaction. It has no dispatch boundary, durable outbox or provider receipt protocol. Its atomicity therefore says nothing about a process stopping after an external provider acts but before PAOS records the receipt.

The English architecture requires intent and argument digest persistence before dispatch, an atomic journal/outbox commit, at-least-once events with deduplication, and outcome_unknown when a success receipt is missing. It requires querying provider state before retry and leaves an unresolved result for user handling. Provider-specific idempotency and status retention, the authorization/revocation race at dispatch, and quota reservation during an unknown outcome need a concrete decision before implementation.

## Proposed decision

1. Keep the first implementation opt-in and limited to the local Linux mock profile. The only dispatch target is a fixed deterministic mock provider. No user-configurable provider, network access, hardware call, payment, public RPC, or plugin loading is introduced.
2. Store the original actor ID and admission-authentication provenance (authenticated session or OS-verified peer), immutable invocation binding, the caller's REQ-014 idempotency key and its approved scope, a unique durable `(scope, caller_key) -> invocation + binding` mapping, a bounded/versioned canonical provider request that can be reconstructed byte-for-byte after restart, its argument digest, the separate durable provider idempotency key, quota reservation, lifecycle events and outbox intent in one SQLite transaction before any dispatch attempt. Authenticate the caller and establish visibility of the mapped scope before returning prior state or distinguishing a binding conflict; otherwise deny without revealing whether the mapping exists. An exact same-scope caller replay may return the existing invocation/state only after current authorization is rechecked; rebinding that key to a different complete invocation binding conflicts before dispatch. The exact caller-key scope and binding fields remain subject to WP-002 approval. The request must not contain raw credentials. Persist the dispatching transition and its event before handing the exact request and provider key to the provider.
3. Keep the provider boundary outside the Core database transaction. The test fixture uses a separate durable mock-provider ledger so process-abort tests can distinguish “intent committed”, “provider accepted”, and “receipt committed”. That ledger is test infrastructure; it is not a shipped adapter or evidence of real-provider behavior.
4. Keep the caller idempotency key and provider idempotency key as distinct identities. Bind the provider key to the one invocation and argument digest selected by the durable caller-key mapping. Reuse the same provider key and exact binding for a confirmed safe retry; never allocate a new invocation or provider key for a caller replay. A changed binding is a conflict. Providers lacking durable idempotency and authoritative status query cannot be retried automatically after an uncertain dispatch.
5. On restart, treat a durable intent with no dispatch marker as pending. A committed marker records `dispatching` while handoff is in progress; an authoritative provider status confirming acceptance/in-progress maps a not-yet-unknown invocation to `running` (and its run to `running`). If acceptance or a result cannot be established, map it to `outcome_unknown` and query status before considering a retry. If the run has already durably entered `outcome_unknown`, a later in-progress observation must not silently regress it; follow the separate state-mapping decision below. Record confirmed provider observations and the corresponding invocation/event/outbox state atomically. Keep unresolved outcomes visible and block unsafe retry or cancellation claims.
6. Treat event delivery and effect dispatch as separate concerns. Event consumers receive stable event IDs and may observe duplicates; consumers deduplicate. No event is a command or authorization.
7. Represent quota reservations as durable rows uniquely bound to an invocation, with reserved, consumed and released states. Under the writer transaction, admit a new invocation only when consumed calls plus active reservations remain below the grant limit. A confirmed successful receipt moves its reservation to consumed and increments the existing calls count atomically. A pre-dispatch denial or provider-confirmed no-effect terminal result moves it to released. An unresolved outcome retains the reservation and counts against the limit; never expire it automatically. Before dispatch, atomically revalidate the persisted actor's current membership/domain and the full durable authorization binding required by §7: grant issuer/subject/audience/scope/constraints/expiry, capability instance/provider/version, task, policy epoch/term, resource references/digests, approval/action digest, budget, and reservation. The actor ID must originate at admission from the authenticated local session or kernel-verified peer, never request JSON; worker/service identity remains separate and cannot replace the original actor. Whether the intent survives expiry/disconnect of the admission session while actor membership and grant remain valid is an approval question below. Any other mismatch denies dispatch and releases a reservation proven to be pre-dispatch in that transaction. The effect of revocation racing after the dispatch marker commits remains an approval question below.
8. Preserve invocation, outbox and reconciliation history across schema migration, snapshot export/inspection and component changes. Operational restore and automatic resume are outside this slice: WP-042 snapshots are inspection-only, and REQ-027 restore must replay revocations and cannot roll back policy epochs. Every schema upgrade must stop all older writers and keep the database offline until migration completes; a new binary cannot fence an already-open old writer. Outbox mode requires the healthy ext4 reserve profile; storage exhaustion must fail closed before dispatch and preserve measured headroom for bounded settlement. The first release allows at most one unsettled intent per database and denies new effectful admissions while it remains unresolved.

The candidate never claims exactly-once execution. It aims for durable intent, provider deduplication, queryable outcomes and safe stopping behavior. It does not modify the canonical wire contract or claim completion of G1, REQ-014, REQ-034, REQ-038 or CTS-049.

This proposal covers the invocation side-effect outbox only. It does not add event subscriptions or a durable event-notification delivery worker; the lifecycle journal continues to record events, while any future subscriber-delivery queue needs its own authorization, cursor, retention and deduplication review.

## Candidate state and crash behavior

| Durable point | Recovery action |
| --- | --- |
| Before intent transaction commits | No dispatch is allowed; no quota reservation or invocation is visible. |
| Intent committed, dispatch marker absent | Resolve caller replays through the unique approved-scope key mapping. Authenticate the caller and establish scope visibility before returning prior state or distinguishing a binding conflict; deny without revealing mapping existence when checks fail. Recheck current authorization and reservation atomically before returning prior state or dispatching. If still valid, the fixed mock may receive the same immutable request and provider key; if not, deny dispatch, release the reservation and record the denial. |
| Pre-dispatch cancellation, authorization denial, or storage denial, with durable proof that no dispatch marker exists | Do not call the provider; settle the invocation/run as failed or canceled according to the cause, record the denial/cancel event, and release the reservation atomically. |
| Dispatch marker committed, provider result not recorded | Mark outcome_unknown; query the provider by the same key before considering any retry. |
| Provider result recorded, PAOS receipt not committed | Query/replay by the same provider key; require the provider to return the original result without applying the effect again. |
| Result is still unknown or provider status is unsupported | Preserve the reservation and journal, expose unresolved state, and require operator/user review; no manual clear operation exists in this slice. |
| Confirmed final result committed | Return the stored result on an authorized, identical replay; never charge quota twice. |

### Candidate run/invocation/outbox state mapping

The architecture keeps run and invocation state machines distinct. The first slice must not infer one state from the other without a committed mapping. Here `dispatching` means the durable marker/handoff is in progress; `running` requires an authoritative provider status confirming acceptance/in-progress; an ambiguous or lost response is `outcome_unknown`. This candidate uses the following mapping for its existing one-invocation-per-run pilot; the mapping, its public visibility, and its migration remain review gates, not frozen policy.

| Provider evidence / durable point | Invocation | Run | Outbox | Reservation |
|---|---|---|---|---|
| Intent committed, dispatch marker absent | `authorized` | `running` | `pending` | `reserved` |
| Pre-dispatch cancellation, authorization denial, or storage denial, with durable proof that no dispatch marker exists | `failed` or `canceled` according to cause | `failed` or `canceled` according to cause | `suppressed` | `released` |
| Dispatch marker committed and handoff is in progress | `dispatching` | `running` | `dispatching` | `reserved` |
| Provider authoritatively confirms acceptance/in-progress before the run has entered `outcome_unknown`, with no terminal result | `running` | `running` | `reconciling` | `reserved` |
| Dispatch may have reached the provider, but acceptance/result cannot be established (including timeout, unavailable, rate limit, or non-authoritative `not found`) | `outcome_unknown` | `outcome_unknown` | `reconciling` | `reserved` |
| Provider later confirms accepted/in-progress after the run has entered `outcome_unknown` | `outcome_unknown` | `outcome_unknown` | `reconciling` | `reserved` |
| Verified provider success receipt | `succeeded` | `succeeded` | `settled` | `consumed` |
| Authoritative evidence of terminal failure with no effect | `failed` | `failed` | `settled` | `released` |
| Authoritative confirmation of cancellation with no unresolved effect | `canceled` | `canceled` | `settled` | `released` |

Each transition that changes these values, the audit/lifecycle record, provider result and quota reservation must commit atomically in PAOS. An authorized exact caller replay while the invocation is `outcome_unknown` returns that same unresolved invocation/status and does not itself redispatch; only the defined reconciliation path may query or retry under the approved safe-retry rule. A provider response that cannot prove a terminal outcome leaves the row in `outcome_unknown`; only the corresponding `run.outcome_unknown` safe-retry/reconciliation rules may move it onward. The provider contract must also guarantee that a delayed original request and a retry carrying the same provider key and identical request cannot both apply an effect. A `not found` response is not authoritative while such a request could still arrive, or after the provider may have expired its key/status record.

Migration must preserve the existing grant calls count as consumed usage and create no reservations for historical invocations; those invocations have no pending outbox work. Snapshot comparison must preserve caller-key mappings, provider-key mappings, reservation identity/binding/state and reject a restored or changed snapshot that silently releases an unresolved reservation. Caller-key mappings must live at least as long as their invocation/outbox history, including unresolved reconciliation.

The production implementation must additionally define bounded retry/backoff, deadline handling, provider receipt authenticity, lease/fencing consistent with the approved REQ-018 scope, and retention/compaction without deleting unsettled effects.

## Self-review recommendations for the unresolved decisions

These are conservative candidate defaults for maintainer review, not approved policy. Runtime implementation remains gated on explicit acceptance and matching failure-path evidence.

1. **Dispatch/revocation linearization:** the durable dispatch marker is the commit point for the exact, already revalidated effect. Recheck current membership, grant, approval, scope, expiry, task, provider/version, resources, budget and reservation in the same transaction that commits the marker. A revocation committed before that marker prevents dispatch. A revocation after it blocks new invocations but cannot claim to undo this in-flight effect; use the separate cancellation rule below.
2. **Session and admission identity:** the current WP-011 Linux mock checks the peer UID at handshake and maps an approved client to the fixed pilot actor; it has bounded sessions but no durable session ID or logout operation. Persist the original actor and peer-UID provenance. A committed intent survives disconnect or session expiry; before dispatch, revalidate current PAOS membership and grant. Do not claim that an OS group/account change after handshake or a logout cancels pending intent until WP-011 defines a durable session/revocation signal.
3. **Unknown quota:** once dispatch may have occurred, keep the reservation active and non-evictable indefinitely while the outcome is unresolved. Settle that outcome only from authoritative provider evidence; expose no manual “clear unknown” operation. A pre-marker rejection/cancellation may release the reservation only when the same transaction proves no dispatch marker exists. Restart and elapsed time never release an unknown reservation automatically. A human override needs a separate reviewed contract that distinguishes risk acceptance from proof that no effect occurred.
4. **Provider “not found”:** treat it as unknown unless the provider contract guarantees an authoritative query and retains the same idempotency binding for the full unsettled lifetime. The fixed mock ledger can provide that guarantee for this pilot; any provider that cannot must not be retried automatically.
5. **Cancellation:** before the dispatch marker, cancellation can prevent dispatch and release the proven pre-dispatch reservation. After the marker, cancellation is only a request. Mark canceled or release quota only after provider evidence proves no effect or confirms cancellation with no unresolved effect; otherwise retain `outcome_unknown`.
6. **Worker ownership:** permit exactly one dispatcher per database and at most one unsettled intent. Claim with an atomic compare-and-set under the stable storage lock and an immediate SQLite transaction; release the transaction before provider handoff. A competing/restarted worker that sees the dispatch marker must reconcile by the same key and never issue a second binding. Multiple workers require a separately reviewed fencing design.
7. **Retention/restore:** unresolved intents, idempotency bindings, reservations, provider keys and journal records are non-evictable and included in snapshots. Any future operational restore must stop or fence every prior worker before retrying intents and meet REQ-027 anti-rollback requirements. Set a separate reviewed retention period for settled history before compaction; the first slice does not restore, compact or manually release unresolved records.

### Conservative history-quota candidate for owner review

REQ-045 §25.3 classifies critical authority, transaction and lifecycle journals as D0: never evict them to make cache space; fail closed on storage failure. For the first fixed local mock pilot, a conservative candidate is to retain all settled outbox/lifecycle history for the lifetime of the database, with no automatic TTL, pruning, overwrite or compaction. Require an operator-provisioned hard cap per supported database/volume, derived from measured maximum serialized records and SQLite page, index, WAL and terminal-settlement growth while preserving the separately configured recovery reserve. The 128 KiB reserve and 1 MiB recovery headroom observed in one disposable CI fixture are not universal history limits.

Before admitting an effectful invocation, atomically reserve enough capacity for its intent, exact bounded request, audit and worst-case terminal settlement; enforce `retained_history_bytes + active_settlement_reservations <= configured_cap`. An unknown outcome retains its full reservation. If capacity cannot be reserved, reject new invocations with `RESOURCE_EXHAUSTED` before dispatch and record the durable admission-closed state using a separately reserved D0 latch/write allowance. Keep read/status/export available and use the existing reservation to settle previously admitted work. Increase a cap only through a separately reviewed offline operation after a verified backup and size check; never evict retained D0 history to reopen admission.

One contract decision remains: once admission is closed, how should repeated rejected requests be recorded without unboundedly growing the journal? Decide whether they are outside the invocation lifecycle journal or receive a separately bounded rejection/audit allowance. A finite no-pruning cap cannot durably append an unlimited number of rejection rows. This candidate sets no universal byte/event value and is not approved policy or evidence of production/G1 completion.
## Implementation-readiness self-review (2026-12-15)

The core failure model is sound, but this candidate is not yet ready for runtime implementation. Review against the currently implemented WP-011/WP-012 boundary found readiness conditions that must be explicit before code:

1. **Admission identity and session limits.** The current Linux mock verifies the kernel peer UID at connection setup, maps the approved client to the fixed pilot actor, and limits an established session to 30 seconds or 16 requests. It has no durable session ID or logout operation ([WP-011 guide](../../docs/WP-011-LINUX-MOCK.md)). Therefore the first outbox slice must persist the original actor and peer-UID provenance; it cannot promise per-session logout cancellation or immediate cancellation when an OS account/group changes after handshake. A committed intent survives disconnect/session expiry, while dispatch rechecks the PAOS membership and grant stored in the database. Add logout-aware cancellation only with a reviewed session contract.
2. **Reserve and unresolved-work bound.** Outbox mode must require the approved ext4 reserve profile to be initialized and healthy; otherwise the promised recovery headroom is absent. The first local pilot admits at most one nonterminal outbox intent per database and denies further effectful admissions until it is settled. An unknown outcome remains nonterminal indefinitely. It never auto-releases the reservation and exposes no manual “clear unknown” operation in this slice; only authoritative provider evidence can settle it. Measure the maximum intent/claim/settlement write against the configured reserve in the ext4 fixture and refuse activation if the reserve is insufficient. Keep settled records; compaction needs its own reviewed retention rule.
3. **Single-worker claim.** “One worker” means one dispatcher for a database. Under the existing stable storage lock, an immediate SQLite transaction revalidates the persisted actor/grant and atomically claims the exact pending intent with a compare-and-set dispatch marker. Release the transaction before calling the provider. A competing or restarted worker that observes the marker must reconcile by the same key, never dispatch a second binding.
4. **Mock-provider evidence boundary.** The shipped pilot remains fixed and effect-free. The separate durable provider ledger exists only in crash tests and demonstrates the protocol under injected acceptance/result cuts; it is not a shipped provider and cannot prove recovery from a real service. Keep all real provider, network, hardware and payment integrations out of this slice.
5. **Exact replay material.** A digest detects argument changes but cannot reconstruct the provider request after restart. Persist a bounded, versioned canonical request and the same durable provider key; persist only non-sensitive mock arguments and immutable resource versions/digests, never raw credentials or mutable host paths.
6. **Recovery trigger and query errors.** “Query on restart” does not define a recovery trigger, retry pace, timeout, unavailable/rate-limited response, or prolonged non-authoritative “not found.” The pilot needs a deterministic bounded trigger, such as one startup pass plus an explicit operator reconcile/status command. Transient or non-authoritative responses remain unknown, retain quota and never busy-loop or rotate keys.
7. **Runtime provider boundary and no bypass.** The current invocation path completes inline, while the separate provider ledger is test-only. A test-only ledger does not prove that a shipped daemon can query unknown outcomes. Decide whether a fixed durable mock ledger is an opt-in local runtime service. When outbox mode is enabled, every eligible invocation must use the reservation/outbox/marker path; fail closed if the selected provider/status contract is absent.
8. **Offline migration window.** A new database schema cannot fence an older writer that already has the database open. Stop every process that can write the old format and keep the database offline until migration completes; add migration and failure-rollback evidence. Do not rely on a new binary rejecting old writers only when they reopen.

These constraints make a conservative implementation candidate reviewable without inventing a logout API, assuming unavailable storage, or overstating what the mock proves. They do not replace the owner decisions below; runtime work remains gated on acceptance of the policy and these boundaries.

9. **Run/invocation separation.** English architecture §10 defines the invocation path `pending -> authorized -> dispatching -> running -> terminal/outcome_unknown` and requires run-level `outcome_unknown`; the current pilot `runs.status` constraint has no such value and the invocation table has no outbox states. Define how separate run, invocation, outbox, audit/event and reservation states move atomically, including restart and reconciliation. `running` requires authoritative provider acceptance/in-progress evidence and must remain distinct from `outcome_unknown`; the one-invocation-per-run mapping above is only a candidate. The architecture permits `outcome_unknown -> queued` only for a confirmed safe retry, not a direct return to `running`: approve how a later provider in-progress observation is recorded without regressing the run, or propose a separate canonical state-transition review. A schema migration, status/history/export behavior, and tests must preserve the distinction; never make `run` state an alias for provider state.
10. **Provider late arrival and `not found`.** A status query may race a delayed original delivery. Define authoritative `not found` evidence and require provider-side same-key/same-request deduplication to survive that race for the complete unsettled period. After provider status or key retention expires, keep the outcome unresolved; do not retry with a new key or release quota.
11. **Storage boundary and admission latch.** Specify the measured byte accounting (database pages, indexes, WAL and the worst-case settlement write), and recheck ext4 health/headroom in the transaction that commits the dispatch marker, not only at admission. Define the durable admission-closed latch, its reserved write allowance, and its relationship to the ext4 degraded-state sidecar; if the latch cannot be persisted, fail closed without acknowledging an invocation. The already-open question about repeated post-cap rejection auditing remains unresolved.
12. **Restore scope.** Operational restore and automatic resumed dispatch are unsupported in this first slice. Snapshot inspection must preserve unresolved bindings and reservations. Before a future restore can dispatch, define a restore generation or equivalent fencing mechanism that prevents an old worker from replaying already-settled work.
13. **Authority lease and worker fencing.** The stable storage lock and single-worker compare-and-set provide local mutual exclusion, not the authority lease and `fencing_token` required by REQ-018. Either implement and verify the lease/stale-worker check before dispatch, or explicitly scope this local pilot as partial REQ-018 coverage and prevent it from claiming canonical run ownership.
14. **Trusted time and rollback.** [WP-002's method review](../../docs/WP-002-LOCAL-METHOD-REVIEW.md) defines grant validity using server time and exclusive expiration; [PILOT-001](../../docs/PILOT-001.md) states its host wall clock is not rollback-protected. Define the first-slice trusted-time source and rollback/freshness signal. If current authorization freshness cannot be established, fail closed before dispatch and before disclosing replay state. Test the exact expiry boundary, reboot and backward-clock cases; do not treat wall-clock time alone as proof of current authority.
15. **REQ-045 encryption and key custody.** The architecture requires encryption for critical storage, while the current local pilot explicitly has no encrypted store. Before any outbox journal is enabled, define at-rest protection for the D0 invocation, caller/provider key mappings, provider request, authorization binding, lifecycle records and snapshots, including key provisioning/custody, rotation, loss/recovery and export behavior. If the first local mock slice defers encryption, mark REQ-045 unmet and keep the feature development-only; plaintext persistence is not evidence of satisfying this requirement.

## Decisions requested before runtime implementation

1. **Authorization linearization:** Does the committed dispatching transition authorize the exact bound effect if revocation commits before the provider receives it? If not, what mechanism closes that race without holding a database write transaction across an external call?
2. **Quota reservation:** Approve the first-slice default of one nonterminal intent per database, indefinite non-evictable reservation after dispatch may have occurred, no manual clear operation for unknown outcomes, and settlement only by authoritative provider evidence. A pre-marker rejection/cancellation may release only with durable proof that the marker was never committed. Any future human override needs its own contract.
3. **Provider runtime and status contract:** Decide whether the durable fixed-mock provider ledger is shipped as an opt-in local runtime component or remains test-only; a test-only ledger cannot establish that a shipped daemon can reconcile unknown outcomes. If shipped, it must remain fixed-mock/local-only, support durable same-key/same-request deduplication and authoritative status lookup for the entire unsettled lifetime, and fail closed when absent. Also define what proves “not found” means no effect occurred, including against delayed original delivery, the key scope and retention, status-query consistency, and behavior after provider-side data expiry.
4. **Terminal failures and cancellation:** Which provider results prove that no effect occurred? When does cancellation remain a request, and when may PAOS record canceled? Approve or revise the candidate terminal-state mapping above, including atomic run/invocation/outbox/event/reservation settlement.
5. **Worker ownership and concurrency:** Is a single local worker sufficient for this explicitly partial REQ-018 pilot, or must the first slice implement authority leases and fencing? A storage lock alone is not the canonical authority lease. If multiple workers or lease ownership are required, approve the lease clock, fencing token and stale-worker rejection before implementation.
6. **Retention and export:** Which unresolved records are non-evictable, how are completed records archived, and how should a future restore prevent an old worker from replaying already-settled intents? Operational restore and automatic resume are outside this first slice unless separately approved with worker fencing.
7. **Session lifetime and pending intent:** Approve the bounded first-slice behavior supported by current WP-011: persist the admitted actor and kernel peer UID; disconnect/session expiry do not cancel committed intent; current PAOS membership and grant are rechecked before the dispatch marker. No session-specific logout or post-handshake OS account/group revocation claim is made until WP-011 exposes a durable signal.

8. **Storage recovery bound:** Approve requiring the healthy ext4 reserve profile and at most one unsettled intent per database in the first slice. Define measured byte accounting and the admission-closed latch; check ext4 reserve health/headroom both at admission and at dispatch-marker commit. The exact worst-case settlement write must be measured in the physical ext4 fixture before enabling the feature.
9. **Caller idempotency identity:** Approve the caller-key scope and complete binding under WP-002. The caller key must remain distinct from the provider key; authenticate the caller and establish scope visibility before returning prior state or distinguishing a binding conflict. An exact same-scope replay returns the same invocation/outcome only after current authorization is rechecked; changed binding conflicts before dispatch. Preserve this mapping for at least the lifetime of its invocation/outbox history and across snapshots.
10. **Run state mapping:** Approve or revise the distinct run/invocation/outbox transition mapping above. Define public status/history and migration for adding run-level `outcome_unknown`. In particular, decide how a provider-confirmed in-progress observation after a run has entered `outcome_unknown` is represented without an unapproved transition back to `running`, or route a change to the canonical transition graph through separate review. An invocation result must not be silently substituted for the run state.
11. **Trusted time and rollback:** Approve a trusted time source, the exclusive expiry boundary, and the rollback/freshness failure behavior. If current authorization cannot be established, fail closed before dispatch and before disclosing replay state. Until rollback detection or protection is defined and tested, host wall-clock time alone does not establish current grant validity.
12. **REQ-045 encryption and key custody:** Define at-rest protection for the D0 invocation journal, caller/provider key mappings, provider request, authorization binding, lifecycle records and snapshots, including key provisioning/custody, rotation, loss/recovery and export behavior. If encryption is deferred for the first local-mock slice, explicitly leave REQ-045 unmet and keep that feature development-only; plaintext persistence does not satisfy the requirement.

## Required implementation evidence after approval

- Schema migration and rollback from the then-current pilot format; old writers must reject newer formats.
- Fault cuts before intent commit, after intent commit, after provider acceptance, and after provider-result persistence but before PAOS receipt persistence.
- Explicit cuts after the dispatch marker but before provider receipt, after provider acceptance with the response lost, after authoritative outcome discovery but before local settlement (including `ENOSPC`/process abort), and after final commit with acknowledgement lost. Verify one provider-ledger mutation and converged invocation, reservation, event and receipt state.
- Verify that an authoritative in-progress query is represented distinctly from an unknown provider observation, and that a later in-progress result after a run is already `outcome_unknown` does not take an unapproved transition back to `running`.
- Restart reconstructs the exact canonical request and identical provider key; a digest-only record is insufficient. Provider timeout, unavailability, rate limit and non-authoritative “not found” remain unresolved without busy retry or reservation release.
- An exact caller replay in its approved scope resolves to the same invocation and outcome only after caller authentication, scope visibility and current authorization checks; a changed complete binding conflicts before dispatch only after caller authentication and scope visibility are established. An unauthorized caller cannot distinguish an absent key from a stored mapping. Provider-side duplicate delivery with the same provider key returns one provider result; a changed argument digest conflicts.
- Concurrent invocations cannot exceed a grant limit; a crash or denial releases only a reservation proven never to have been dispatched, while unknown outcomes retain it.
- Migration preserves prior consumed-call counts and creates no fabricated historical reservations; snapshot export/inspection comparisons retain unsettled reservations. Operational restore is disabled in the first slice.
- Negative revalidation tests change the stored actor attribution, membership/domain, grant issuer/subject/audience/scope/epoch, task, provider/capability instance/version, resource binding, approval digest or budget before dispatch; dispatch is denied and only a proven pre-dispatch reservation is released. The worker/service identity never replaces the original actor. Test session expiry/disconnect and explicit logout/credential revocation according to the approved session-lifetime decision. Revocation after the dispatch marker follows the approved linearization decision. Recovery and status query never fabricate success or cancellation.
- Disk-full and ext4 reserve tests prove failure before dispatch and bounded reconciliation after intent commit.
- Measure the byte-accounting boundary, recheck ext4 reserve health/headroom at both admission and dispatch-marker commit, and inject failure of the admission-closed latch.
- Authority-time freshness, exclusive-expiry boundary and clock rollback tests deny dispatch/replay whenever current authorization cannot be established. If the pilot does not implement REQ-018 leases, label the coverage partial and test that no stale worker can dispatch under the chosen local-only boundary.
- Verify the approved D0 at-rest encryption and key lifecycle behavior, including unavailable/wrong keys, rotation, snapshots/export and failure handling. If the first slice defers encryption, prove outbox mode remains development-only and makes no REQ-045 or production-compliance claim.
- Snapshot tests cover export/inspection continuity only. Operational restore remains disabled until trusted restore watermark/epoch replay and worker fencing meet REQ-027.
- Event ordering, per-stream cursors, deduplication, snapshot continuity and incomplete legacy history remain verifiable.
- Linux x86_64 and ARM64 build/test evidence; full canonical CTS statuses stay unchanged unless those complete acceptance scenarios are run.

---

# ADR-026｜持久化模拟 outbox 与未知结果恢复

状态——提议，等待维护者评审。本文记录设计候选，不授权修改运行时代码或执行真实副作用。关联：英文架构第 10、20、21、25.3 节；REQ-014、017–019、034、038、045；[ADR-021](ADR-021-local-pilot.md)；已批准的存储设计 [PR #83](https://github.com/JayM0826/PAOS/pull/83)；ext4 实现 [PR #124](https://github.com/JayM0826/PAOS/pull/124)；生命周期日志候选 [PR #125](https://github.com/JayM0826/PAOS/pull/125)。

## 背景

PILOT-001 当前在一个 SQLite 事务中提交纯模拟调用、配额和回执。它没有派发边界、持久 outbox 或提供者回执协议。因此，这种事务原子性不能说明：外部提供者已执行操作、而 PAOS 尚未记录回执时，进程中止后会发生什么。

英文架构要求在派发前持久化意图和参数摘要，原子提交事务日志与 outbox，事件采用至少一次投递并去重；丢失成功回执时记录 outcome_unknown。重试前先查询提供者状态，仍无法确认时交由用户处理。提供者专属幂等与状态保留、派发时的授权/撤权竞争，以及未知结果期间的配额预留，仍需在实现前作出具体决定。

## 提议的决策

1. 首次实现保持为可选配置，且仅用于 Linux 本地模拟配置。唯一派发目标是固定、确定性的模拟提供者；不加入用户自定义提供者、网络、硬件调用、支付、公开 RPC 或插件加载。
2. 在任何派发尝试前，以一个 SQLite 事务持久化原始 actor ID 及其入场认证来源（认证会话或操作系统核验的对端）、不可变调用绑定、调用方 REQ-014 幂等键及其批准后的作用域、唯一的持久映射 `(scope, caller_key) -> invocation + binding`、可在重启后逐字节重建的有界/带版本规范提供者请求、参数摘要、与调用方密钥相互独立的持久化 provider 幂等键、配额预留、生命周期事件和 outbox 意图。返回既有状态或区分改绑冲突前，必须先认证调用方并确认其可见该映射作用域；否则应拒绝，且不得泄露映射是否存在。同一作用域、完整绑定相同的调用方重放，只有在重新核验当前授权后才可返回既有 invocation/state；同一密钥改绑到其他完整调用绑定时，必须在派发前冲突。调用方密钥的精确作用域和绑定字段仍由 WP-002 批准。请求中不得包含原始凭据。将完全相同的请求和 provider key 交给提供者前，先持久化 dispatching 状态迁移及其事件。
3. 提供者边界位于 Core 数据库事务之外。测试夹具使用独立、持久的模拟提供者账本，让进程中止测试可以区分“意图已提交”“提供者已接受”和“回执已提交”。该账本属于测试基础设施，不是随产品提供的适配器，也不能证明真实提供者行为。
4. 将调用方幂等键与 provider 幂等键视为两种不同标识。provider key 绑定到持久调用方密钥映射所选定的唯一 invocation 及其参数摘要。确认可以安全重试时，复用相同 provider key 和完全相同绑定；调用方重放绝不得新建 invocation 或 provider key。绑定变化必须冲突。若提供者缺少持久幂等能力和权威状态查询，派发结果不确定后不得自动重试。
5. 重启后，没有派发标记的持久意图保持待派发。派发标记已提交时，交付过程记为 `dispatching`；提供者以权威状态确认已接受/仍在执行时，尚未进入 `outcome_unknown` 的 invocation 才映射为 `running`（其 run 也为 `running`）。无法确认是否接受或无法确认结果时映射为 `outcome_unknown`，考虑重试前先查询状态。若 run 已持久进入 `outcome_unknown`，后续的执行中状态不得令其静默回退；按下方单独的状态映射决策处理。确认的提供者状态观察与对应的调用/事件/outbox 状态在同一事务中提交。未解决结果必须可见，禁止不安全重试或声称已取消。
6. 将事件投递与副作用派发分开处理。事件消费者收到稳定事件 ID，可能观察到重复，因此必须自行去重。事件不是命令，也不是授权。
7. 以调用 ID 为唯一绑定保存持久配额预留行，状态为 reserved、consumed 或 released。在写事务中，仅当已用调用数加活动预留数仍低于 Grant 限额时才接纳新调用。确认成功后，在同一事务中将预留改为 consumed 并增加现有 calls 计数；派发前拒绝，或提供者确认无副作用的终态结果，则将预留改为 released。结果未决时保留预留并计入限额；不得自动过期释放。派发前，须在同一个事务中复核持久化 actor 当前的 membership/domain，并按第 7 节完整核验持久授权绑定：grant issuer/subject/audience/scope/constraints/expiry、capability instance/provider/version、task、policy epoch/term、资源引用/摘要、approval/action digest、预算和预留。actor ID 必须在调用入场时来自认证本地会话或操作系统核验的对端，不能来自请求 JSON；worker/service identity 不得替代原 actor。若原会话已过期或断开，但 actor、membership 和 grant 仍有效，该意图是否继续有效仍待确认。其他任何字段不匹配都拒绝派发，并在同一事务中释放已证明尚未派发的预留。dispatch 标记提交后再发生撤权时的语义仍待确认。
8. 在 schema 迁移、快照导出/检查及组件变更期间保留调用、outbox 和对账历史。首版不支持实际恢复或自动续派：WP-042 快照目前仅供检查，REQ-027 要求恢复时重放撤权记录且不得回滚策略 epoch。每次升级格式都必须先停止所有旧版写入者，并保持数据库离线直到迁移完成；新版无法隔离已经打开的旧版写入进程。Outbox 模式必须要求健康的 ext4 预留配置；存储耗尽须在派发前 fail-closed，并为有界结算保留经实测的余量。首版每个数据库最多允许一条未结清意图；只要结果未决，就拒绝新的副作用调用。

本候选不声称恰好一次执行，而是要求持久意图、提供者去重、可查询结果和安全停止行为。它不修改规范 wire 契约，也不声称 G1、REQ-014、REQ-034、REQ-038 或 CTS-049 已完成。

本提案只覆盖调用副作用 outbox，不加入事件订阅或持久化事件通知 worker；生命周期日志继续记录事件。未来的订阅投递队列须另行评审授权、游标、保留及去重规则。

## 候选状态与崩溃恢复

| 持久化位置 | 恢复动作 |
| --- | --- |
| 意图事务提交前 | 不允许派发；不显示配额预留或调用。 |
| 意图已提交、派发标记未提交 | 调用方重放先经批准作用域下的唯一密钥映射解析；返回既有状态或区分改绑冲突前，先认证调用方并确认其可见映射作用域，否则拒绝且不泄露映射是否存在。精确重放仅在重新核验当前授权后返回此 invocation；改绑则冲突。在同一事务中重新核验当前授权与预留。仍有效时，固定模拟提供者可收到相同的不可变请求和 provider key；若授权失效，则拒绝派发、释放预留并记录拒绝。 |
| 派发标记已提交、提供者结果未记录 | 标记为 outcome_unknown；考虑重试前先使用相同密钥查询提供者。 |
| 已记录提供者结果、PAOS 回执尚未提交 | 使用相同提供者密钥查询/重放；要求提供者返回原结果且不再次执行副作用。 |
| 结果仍未知，或提供者不支持状态查询 | 保留配额预留和日志，公开未决状态，并供操作者/用户查看；首版不提供人工清除操作。 |
| 已提交确认的终态结果 | 在授权与请求绑定一致时返回已存结果；不得重复扣配额。 |

### 候选 run/invocation/outbox 状态映射

英文架构将 run 和 invocation 作为不同状态机。首版不得在没有已提交映射的情况下从一者推断另一者。此处 `dispatching` 表示派发标记已写入、交付仍在进行；只有提供者以权威状态确认接受/执行中时，才映射为 `running`；响应丢失或状态不明则为 `outcome_unknown`。下表针对当前每个 run 仅有一个 invocation 的 pilot 给出候选映射；映射规则、对外可见性及迁移均仍待评审，并非已冻结政策。

| 提供者证据/持久化位置 | Invocation | Run | Outbox | 预留 |
|---|---|---|---|---|
| 意图已提交，派发标记尚未提交 | `authorized` | `running` | `pending` | `reserved` |
| 派发前取消、授权拒绝或存储拒绝，且有持久证据证明派发标记从未提交 | 依原因标为 `failed` 或 `canceled` | 依原因标为 `failed` 或 `canceled` | `suppressed` | `released` |
| 派发标记已提交，交付给提供者的过程仍在进行 | `dispatching` | `running` | `dispatching` | `reserved` |
| 提供者以权威状态确认已接受/仍在执行，且 run 尚未进入 `outcome_unknown`，也没有终态结果 | `running` | `running` | `reconciling` | `reserved` |
| 请求可能已到达提供者，但无法确认其接受或结果（包括 timeout、unavailable、rate limit 或非权威 `not found`） | `outcome_unknown` | `outcome_unknown` | `reconciling` | `reserved` |
| run 已进入 `outcome_unknown` 后，提供者才确认已接受/仍在执行 | `outcome_unknown` | `outcome_unknown` | `reconciling` | `reserved` |
| 已验证的提供者成功回执 | `succeeded` | `succeeded` | `settled` | `consumed` |
| 权威证据确认终态失败且无副作用 | `failed` | `failed` | `settled` | `released` |
| 权威确认取消且没有未决副作用 | `canceled` | `canceled` | `settled` | `released` |

每项变更须在 PAOS 中原子提交 run、invocation、outbox、审计/生命周期记录、提供者结果和配额预留。调用方通过授权后以完全相同 key 重放处于 `outcome_unknown` 的 invocation 时，应返回同一个未决 invocation/status，本身不得再次派发；只有定义好的对账路径可按获批的安全重试规则查询或重试。不能证明终态的提供者响应保持 `outcome_unknown`；只有符合 `run.outcome_unknown` 安全重试/对账规则才能继续迁移。提供者契约还必须保证：原始请求延迟到达与携带相同 provider key、完全相同请求的重试不会同时造成两次副作用。当原请求仍可能到达，或提供者可能已清除密钥/状态记录时，`not found` 不能视为权威结论。

迁移应把既有 Grant calls 数原样保留为已用额度，且不为旧调用创建预留；旧调用没有待处理 outbox。快照比较必须保留调用方密钥映射、provider key 映射及预留的身份/绑定/状态，并拒绝静默释放未决预留的恢复或变更。调用方密钥映射的保留时间不得短于对应调用/outbox 历史，包括未决对账期间。

生产实现还须明确有界重试/退避、截止时间、提供者回执真实性、与获批 REQ-018 范围一致的租约/fencing，以及未决副作用不能删除前提下的保留/压缩规则。

## 自评审建议：未决问题的保守候选默认值

以下是供维护者评审的保守候选值，不是已批准政策。运行时代码仍须等明确批准，并补齐相应故障路径证据后才能实现。

1. **派发/撤权线性化：** 持久化派发标记是精确操作已通过复核后的提交点。提交该标记的同一事务中，重新核验当前 membership、grant、approval、scope、expiry、task、provider/version、资源、预算和预留。若撤权先于该标记提交，则禁止派发；标记提交后的撤权会阻止新调用，但不能声称它撤销了这项已进入派发阶段的操作；按下方取消规则处理。
2. **会话与入场身份：** 当前 WP-011 Linux 模拟仅在握手时核验 peer UID，并将获准客户端映射为固定 pilot actor；会话有时长/请求数上限，但没有持久会话 ID 或 logout 操作。必须保存原始 actor 和 peer-UID 入场凭据。已提交意图不因断连或会话过期而取消；派发前重新核验当前 PAOS membership 和 grant。在 WP-011 提供持久会话/撤权信号前，不得声称握手后的 OS 用户组/账户变更或 logout 会取消待处理意图。
3. **未知结果配额：** 一旦可能已派发，结果未决期间配额预留就保持有效且不可淘汰，只能依据提供者权威证据结算；不提供人工“清除未知”操作。只有在同一事务能证明派发标记尚未提交时，派发前拒绝/取消才可释放预留。重启和时间流逝均不得自动释放未知结果的预留。人工覆盖须另行审定，并区分风险接受与“已证明未产生副作用”。
4. **提供者“未找到”：** 除非提供者契约保证查询权威，且在未决记录的整个存续期保留同一幂等绑定，否则“未找到”仍视为未知。首版固定模拟账本可以为本试点提供该保证；不具备此保证的提供者不得自动重试。
5. **取消：** 派发标记提交前，取消可以阻止派发并释放已证明尚未派发的预留。标记提交后，取消只是请求。只有提供者证据证明没有副作用，或确认取消且没有未决副作用后，才能标记为 canceled 或释放配额；否则继续保留 `outcome_unknown`。
6. **worker 所有权：** 每个数据库只允许一个派发器，首版最多一条未结清意图。领取必须在稳定存储锁和立即 SQLite 事务内用 compare-and-set 原子完成，调用提供者前释放事务。竞争或重启后的 worker 看到派发标记时只能按相同密钥对账，不得使用不同绑定再次派发。多 worker 需另行评审 fencing 设计。
7. **保留/恢复：** 未决意图、幂等绑定、预留、提供者密钥和日志不可淘汰，并须包含在快照中。未来若支持实际恢复，重试前必须停止或隔离所有旧 worker，并满足 REQ-027 的防回滚要求。已结算历史的压缩期限须另行评审；首版不做实际恢复、不压缩，也不允许人工释放未决记录。

### 供所有者评审的保守历史配额候选

REQ-045 第 25.3 节把关键权限、交易和生命周期日志列为 D0：不得为腾出缓存空间而淘汰；存储故障时必须 fail-closed。首个固定本地 mock 试点可采用以下保守候选：在数据库生命周期内保留全部已结算 outbox/生命周期历史，不自动 TTL、裁剪、覆盖或压缩。每个受支持的数据库/存储卷由操作者显式配置硬上限；上限根据有界序列化记录、SQLite 页面/索引/WAL 增长及最坏终态结算写入的实测确定，同时保留单独配置的恢复预留。一次性 CI 夹具中观察到的 128 KiB 预留与 1 MiB 恢复余量，不是通用历史配额。

接纳可能产生副作用的调用前，在同一事务中为意图、精确且有界的请求、审计和最坏终态结算原子预留容量，并满足 `已保留历史字节数 + 活跃结算预留 <= 配置上限`。未知结果保留全部预留。容量无法预留时，必须在派发前以 `RESOURCE_EXHAUSTED` 拒绝新调用，并使用单独预留的 D0 锁存/写入余量持久记录停止接纳状态；只读状态查询/导出仍可用，已接纳的工作可使用其原有预留完成结算。提高上限须通过单独审定的离线操作，并先验证备份与实际占用；不得淘汰 D0 历史来重新开放接纳。

仍有一项契约待决定：接纳关闭后，如何记录不断重复的拒绝请求而不让日志无界增长？须明确这类请求是否不进入调用生命周期日志，或使用单独且有界的拒绝/审计预算。有限且禁止裁剪的上限无法为无限拒绝请求逐条持久追加。本候选没有设定通用字节/事件数值，尚非批准政策，也不能证明生产或 G1 已完成。
## 实施就绪度自审（2026-12-15）

核心故障模型合理，但该候选尚未达到运行时代码实施条件。对照当前 WP-011/WP-012 边界后，自审发现必须先明确以下条件：

1. **入场身份与会话限制。** 当前 Linux 模拟后台在连接时核验内核提供的 peer UID，将获准客户端映射到固定 pilot actor；已建立会话最长持续 30 秒或处理 16 个请求。它没有持久会话 ID 或 logout 操作（[WP-011 指南](../../docs/WP-011-LINUX-MOCK.md)）。因此首个 outbox 切片必须保存原始 actor 和 peer-UID 入场凭据；不能承诺按会话 logout 取消，也不能声称握手后 OS 账户/用户组变更会立即取消意图。已提交意图在断连/会话过期后继续存在，派发前重新核验数据库中的 PAOS membership 和 grant。只有另行审定会话契约后，才能加入感知 logout 的取消行为。
2. **预留空间与未决工作上限。** Outbox 模式必须要求已初始化且健康的批准版 ext4 预留配置，否则没有承诺的恢复余量。首个本地试点每个数据库最多接纳一条非终态 outbox 意图；结清前拒绝新的副作用调用。结果未知时该意图会无限期保持非终态。预留不得自动释放；该切片不提供人工“清除未知”操作，只有提供者权威证据才能结清。须在 ext4 夹具中实测意图/领取/结算写入的最大空间，并在预留不足时拒绝启用。已结清记录继续保留；压缩须有单独审定的保留规则。
3. **单 worker 领取。** “一个 worker”指每个数据库只有一个派发器。在现有稳定存储锁内，使用立即 SQLite 事务重新核验持久 actor/grant，并通过 compare-and-set 原子领取确切的待派发意图、提交派发标记。调用提供者前必须释放事务。竞争中的或重启后的 worker 若看到该标记，只能用同一密钥对账，不能重复派发不同绑定。
4. **模拟提供者证据边界。** 产品原型仍保持固定且无外部副作用。独立持久化的提供者账本仅存在于崩溃测试中，用注入的接受/结果切点验证协议；它不是随产品交付的提供者，也不能证明真实服务的恢复能力。该切片不接入真实服务、网络、硬件或支付。
5. **跨重启精确重放。** 当前说明只要求保存参数摘要和幂等键引用；摘要无法重建请求，易失引用也无法恢复原密钥。实现必须持久化有界、带版本的规范请求及可恢复的同一提供者密钥；只保存非敏感模拟参数，不存原始凭据或可变主机路径。
6. **恢复驱动与查询错误。** “重启后查询”尚未定义由谁触发、何时重试、遇到 provider timeout/unavailable/rate limit 或长期 not-found 时如何处理。首版须定义有界启动扫描或显式操作者对账命令；暂时错误保持未知并占额，不得忙循环或创建新密钥。只有冻结权威状态和幂等保留契约后才能启用自动重试。
7. **运行时路径一致性。** 当前产品模拟调用会内联完成，而独立 provider ledger 只用于测试。仅测试账本不能证明已部署后台可恢复未知结果。启用 outbox 的配置必须保证该模式下所有调用都经过 reservation/outbox/marker 路径，缺少指定提供者状态能力时 fail-closed；须先决定固定持久 mock ledger 是否属于可选运行时边界。
8. **离线迁移窗口。** 新数据库格式无法隔离已打开数据库的旧版写入进程。迁移前必须停止所有能写旧格式的进程，并保持数据库离线直到迁移完成；需补充迁移及失败回滚证据。不能只依赖新版程序在旧 writer 重新打开时拒绝它。

9. **run 与 invocation 状态分离。** 英文架构第 10 节定义 invocation 状态路径 `pending -> authorized -> dispatching -> running -> terminal/outcome_unknown`，并要求 run 级 `outcome_unknown`；但当前 pilot 的 `runs.status` 没有此值，invocation 表也没有 outbox 状态。必须定义 run、invocation、outbox、审计/事件和预留如何在崩溃及对账期间原子迁移，并明确 schema 迁移、未决重放/查询和历史导出行为。`running` 必须以提供者权威接受/执行中证据为准，并与 `outcome_unknown` 区分。架构只允许确认安全重试时 `outcome_unknown -> queued`，不允许直接回到 `running`：须决定后续查询确认执行中时如何记录且不使 run 状态回退，或另行评审规范状态图变更。上方每 run 对应一个 invocation 的映射仅为候选；不得把 run 状态当成 provider 状态的别名。
10. **提供者延迟到达。** 状态查询可能与原请求延迟送达发生竞争。必须定义 `not found` 的权威证据，并保证在整个未决期间，同 provider key + 同规范请求的提供者去重不失效。提供者状态或密钥保留期过后，继续保持未知；不得改用新密钥重试或释放额度。
11. **容量边界与停止接纳锁存。** 明确实测字节统计范围（数据库页、索引、WAL 和最坏终态结算写入），并在提交 dispatch marker 时再次检查 ext4 健康和余量，不能只在接纳时检查。定义持久化停止接纳锁存、单独预留的写入空间以及它和 ext4 降级 sidecar 的关系；若锁存无法持久化，则 fail-closed 且不得确认调用。超限后重复拒绝如何审计仍未解决。
12. **恢复范围。** 首版不支持实际恢复及自动续派。快照检查必须保留未决绑定和预留。未来恢复任务派发前，须定义恢复 generation 或等效 fencing，防止旧 worker 重放已结算工作；同时实现 REQ-027 的可信水位、撤权重放和策略 epoch 防回滚。
13. **Authority lease 与 worker fencing。** 稳定存储锁和单 worker compare-and-set 只提供本地互斥，并不等于 REQ-018 要求的 authority lease 与 `fencing_token`。必须选择：派发前实现并验证租约/旧 worker 检查，或明确标为 REQ-018 部分覆盖，并禁止宣称具备规范定义的 run 所有权。
14. **可信时间与时钟回拨。** [WP-002 方法评审](../../docs/WP-002-LOCAL-METHOD-REVIEW.md)规定以服务端时间判断授权有效期，且过期边界为排他；[PILOT-001](../../docs/PILOT-001.md)说明主机 wall clock 未防回拨。定义首版可信时间来源和 freshness/回拨信号。若无法建立当前授权时效，则派发前 fail-closed，且不得披露重放状态。启用 outbox 前测试精确过期边界、重启和时钟倒退；wall clock 单独不能证明授权仍有效。
15. **REQ-045 加密与密钥管理。** 英文架构要求关键存储加密，而现有本地 pilot 明确没有加密存储。启用任何 outbox 日志前，须定义 D0 调用记录、调用方/provider 密钥映射、提供者请求、授权绑定、生命周期记录及快照的静态加密保护，并明确密钥配置/保管、轮换、丢失/恢复和导出行为。若首个本地模拟切片暂缓加密，须标明 REQ-045 尚未满足，并将功能限制为开发用途；明文持久化不能作为满足该要求的证据。

这些限制让保守实现候选可以接受评审，而不虚构 logout API、不假设当前缺少的存储能力，也不夸大模拟结果的证明范围。但它们不能代替下方所有者决策；运行时代码仍须等候对政策和这些边界的明确接受。

## 运行时代码实现前请确认

1. **授权线性化：**若撤权事务在提供者收到请求前提交，已提交的 dispatching 状态是否仍授权执行这个精确绑定的副作用？如果不允许，如何在不跨外部调用持有数据库写锁的情况下消除竞争？
2. **配额预留：** 是否批准首版采用“每库最多一条非终态意图；可能已派发后无限期占额；未知结果不提供人工清除；仅提供者权威证据可以结算”的默认值？若事务能证明派发标记从未提交，派发前拒绝/取消可释放预留。未来人工覆盖须另有明确契约。
3. **提供者运行时与状态契约：**请决定持久固定模拟 provider ledger 是作为可选本地运行时组件交付，还是仅保留为测试设施；仅用于测试的 ledger 无法证明已交付后台能对账未知结果。若随运行时交付，它必须始终限定为固定本地模拟，支持未决记录整个存续期内的同 key/同请求持久去重与权威状态查询，并在能力缺失时 fail-closed。同时请定义什么证据能证明“未找到”代表没有副作用（包括原请求延迟送达时）、key 的作用域和保留期、状态查询一致性，以及 provider 数据过期后的行为。
4. **终态失败与取消：**哪些提供者结果能证明未发生副作用？取消何时仍只是请求，PAOS 何时可以记录 canceled？
5. **worker 所有权与并发：**此首版是否明确仅为 REQ-018 的部分实现，还是必须实现 authority lease 和 fencing？单独的存储锁不是规范要求的权威租约。若要求租约或多个 worker，实施前批准租约时钟、fencing token 和旧 worker 拒绝规则。
6. **保留与导出：**哪些未决记录不可淘汰、已完成记录如何归档，以及未来恢复后如何防止旧 worker 重放已结算意图？首版不支持实际恢复/自动续派，除非另行批准 worker fencing。
7. **会话时限与待处理意图：** 是否批准首版采用当前 WP-011 能支持的行为：保存入场 actor 与内核 peer UID；断连/会话过期不取消已提交意图；派发标记前重新核验当前 PAOS membership 和 grant。WP-011 暂无持久 logout 或 OS 账户/组撤权信号，因此首版不声称支持按会话登出或握手后撤权取消。

8. **存储恢复边界：** 是否批准首版强制要求健康的 ext4 预留配置，并把每库未结清意图限制为一条？明确字节测量范围与停止接纳锁存；在接纳和提交派发标记时均核验 ext4 预留健康/余量。启用前须在真实 ext4 夹具中测出最坏结算写入余量。
9. **调用方幂等身份：** 请在 WP-002 下批准调用方密钥作用域及完整绑定。调用方 key 必须与 provider key 分开；返回既有状态或区分改绑冲突前，先认证调用方并确认其可见对应作用域。同作用域完全相同的重放只有在重新核验当前授权后才可返回同一 invocation/outcome；改绑只在完成调用方认证和作用域可见性核验后才可于派发前冲突。未授权调用方不得区分密钥不存在还是已有映射。该映射至少保留到其 invocation/outbox 历史终止，并跨快照保存。
10. **运行状态映射：** 批准或修改上方 run/invocation/outbox 的分离状态映射；定义新增 run-level `outcome_unknown` 的公开查询、历史行为及迁移。特别决定 run 已进入 `outcome_unknown` 后，提供者查询又确认执行中时如何表示，避免未经批准直接回到 `running`；或将规范状态图变更另行评审。不得以 invocation 状态暗中替代 run 状态。
11. **可信时间：** 批准可信时间来源、排他过期边界及回拨/freshness 失败时不派发且不披露重放数据的规则；在能够检测或防止时钟回拨前，首版不得仅凭主机 wall clock 证明 grant 仍有效。
12. **REQ-045 加密与密钥管理：** 定义 D0 调用日志、调用方/provider 密钥映射、提供者请求、授权绑定、生命周期记录和快照的静态加密保护，以及密钥配置/保管、轮换、丢失/恢复和导出行为。若首个本地模拟切片暂缓加密，须明确 REQ-045 尚未满足，并将该功能限制为开发用途；明文持久化不满足该要求。

## 批准后实施所需证据

- 从当时最新 pilot 格式迁移并验证回滚；旧写入程序必须拒绝更新格式。新增 run 和 invocation 的 `outcome_unknown`，保留二者状态区别，定义未决重放/查询行为，并原子协调 run、invocation、outbox、event 与预留状态。
- 覆盖意图提交前、意图提交后、提供者接受后、提供者结果持久化但 PAOS 回执未持久化等崩溃切点。
- 明确测试派发标记提交后、提供者应答前；提供者接受但响应丢失；获知权威结果后、本地结算前遇到 `ENOSPC`/进程中止；以及最终提交后调用方未收到确认。核对提供者账本只变更一次，并验证调用、预留、事件和回执最终收敛。
- 验证权威“执行中”查询与提供者状态未知有明确区别；若 run 已是 `outcome_unknown` 后才收到执行中状态，不能未经批准迁移回 `running`。
- 跨重启后重建完全相同的规范请求与 provider key；只保存摘要不足以重放。provider timeout、unavailable、rate limit 和非权威 not-found 必须保持未决，不能忙循环或释放预留。测试原请求延迟送达和同 key 提供者去重竞争。
- 在批准的作用域中，相同调用方 key 和完整绑定只有在通过调用方认证、作用域可见性及当前授权核验后，才可解析到同一 invocation/outcome；改绑须在认证和作用域可见性核验后于派发前冲突。未授权调用方不得区分密钥不存在还是已有映射。provider ledger 收到相同 provider key 的重复派发时返回同一结果；参数摘要变化时冲突。
- 并发调用不得突破 Grant 限额；仅在能证明从未派发时，崩溃恢复或拒绝流程才释放预留，未知结果必须保留。
- 迁移须保留旧调用已用额度且不伪造历史预留；快照导出/检查比较须保留调用方/provider key 映射和所有未决预留。首版不支持实际恢复。
- 负向复核应在派发前分别改变持久化 actor 归属、membership/domain、grant issuer/subject/audience/scope/epoch、task、provider/capability instance/version、资源绑定、approval digest 或预算，并验证系统拒绝派发、仅释放可证明尚未派发的预留；worker/service identity 不得替代原 actor。按获批的会话时限决策测试会话过期/断开及显式登出/凭据撤销。dispatch 标记提交后的撤权按获批的线性化决策处理。恢复和状态查询不得伪造成功或取消。
- 磁盘写满及 ext4 预留测试证明派发前失败，并能在意图提交后完成有界对账。测量字节统计范围，在接纳与提交 dispatch marker 时复核预留健康/余量，并注入停止接纳锁存写入失败。
- 可信 authority time、排他过期边界和时钟回拨测试应在无法建立当前授权时拒绝派发/重放。若首版不实现 REQ-018 租约，须标明部分覆盖并测试本地边界不会让陈旧 worker 派发。
- 验证已批准的 D0 静态加密与密钥生命周期行为，包括密钥不可用/错误、轮换、快照/导出及失败处理。若首版暂缓加密，须证明 outbox 模式仅限开发用途，且不宣称满足 REQ-045 或生产合规。
- 快照测试仅覆盖导出/检查连续性。须等可信恢复水位、epoch 撤权重放和 worker fencing 满足 REQ-027 后，才能启用实际恢复。
- 事件顺序、逐流游标、去重、快照连续性和旧历史不完整标记仍可核验。
- 提供 Linux x86_64 与 ARM64 构建/测试证据；除非完整执行验收场景，不改变规范 CTS 状态。
