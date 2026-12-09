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

WP-011 之前，按 ADR-004/007 评审对端、可信确认和错误披露，按 ADR-005 核对重复签发及写入和确认中断，按 ADR-012 核对字段、版本、大小及错误码。扩展原型前由 ADR-009 确立隔离边界，ADR-020 单独处理发布和治理。实际证据链接到相应 REQ 与 CTS，完整系统用例仍待执行。
