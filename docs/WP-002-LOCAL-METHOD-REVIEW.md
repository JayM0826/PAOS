# WP-002 local method review | 本地方法评审

**Proposed for maintainer review.** This worksheet covers the local, deterministic read slice and the separate authority operations it depends on. Method names come from the [canonical catalog](../spec/contract.json). Request fields below identify the information each operation needs. Transport framing, field encodings and authorization decisions still need review. References are [English architecture §§6–9, 19, 21–23, 33](../spec/en/PAOS-Architecture-v0.3-en.md), [core schemas](../spec/schemas/paos-core.schema.json) and [ADR-021](../spec/adr/ADR-021-local-pilot.md).

## Proposed method and authority matrix

The server establishes the peer identity. The request selects domain and object references. The authority resolves current membership, consent, provider, version, epoch, term, and time. The request's sender, timestamp, grant ID and owner fields can only be checked against those trusted values.

| Method | Request and result candidates | Authority and failure handling |
| --- | --- | --- |
| `grant.issue` | Task, subject, audience/provider, capability/version, proposed validity, and quota. Return a managed grant reference and the effective scope. | Require the domain's authorized issuer and a valid trusted-consent decision where policy calls for it. Reject absent consent, unsupported versions and invalid bounds using canonical errors. Decide how a timeout during issuance recovers the created grant without issuing another. |
| `grant.revoke` | Grant reference within the selected domain. Return its current revoked state. | Require the grant's authorized domain authority. Persist revocation before acknowledging it. An equivalent repeat within that authority scope should observe revoked state. Decide whether inaccessible IDs share a response with missing IDs. |
| `capability.invoke` | Invocation ID, task/run context, capability/version, grant reference and exact typed argument `unit=celsius`. Return a bounded simulated receipt with invocation/run references and reading. | Recheck authenticated subject, domain, task, audience/provider, scope, version, epoch/term, time and revocation. Charge quota only for a new authorized call. Exact replay returns the stored receipt after current authorization succeeds. Reuse with a different authorized binding returns `CONFLICT`. |

Grant and invocation have separate identities and lifecycles. Use the envelope ID for the message, the correlation ID to locate the conversation, and the invocation ID to find the durable result under the authorized scope. Freeze replay key scope and normalization before defining the wire contract. For the pure mock, record quota, result and audit in one transaction. On connection loss, retry the identical request after reconnecting and reauthorizing. Any future external effect needs its own reviewed durable intent and reconciliation.

## Review and evidence before WP-011

- ADR-004 and ADR-007 must settle local peer identity, consent, clock/epoch behavior and error disclosure. Exercise mismatched sender, nonmember, wrong provider and revoked/expired replay.
- ADR-005 must settle duplicate issue and commit/ack loss for each method. Exercise simultaneous replay/revoke and an interrupted write, and record the observed ordering.
- ADR-012 must settle schema mapping, limits, version negotiation, and canonical errors. Exercise unknown required fields, incompatible versions, and arguments outside the fixed input.
- ADR-009 must settle the isolation boundary before expanding beyond the built-in mock. ADR-020 remains the separate publication and governance decision.

Candidate traceability is REQ-009–014, REQ-017–019, REQ-034/036/038 and REQ-070–072. Use [the evidence mapping](TRACEABILITY.md) for pilot coverage. Full-system CTS status stays `not_run` until each canonical case has its own execution evidence.

## 中文

**维护者评审草案。** 从确定性的本地读数开始，先评审三个方法的权限与持久化语义。服务端确认对端身份，客户端提供域和对象引用，权威端从可信状态查询成员资格、同意记录、提供者、版本、epoch、term 与时间。请求里的发送者、时间戳、授权 ID 和所有者字段只用于与可信来源核对。

| 方法 | 候选输入和结果 | 授权与失败处理 |
| --- | --- | --- |
| `grant.issue` | 任务、主体、受众或提供者、能力及版本、期限和配额。返回授权引用及实际生效范围。 | 仅获准的域签发者可调用，策略要求时核对可信同意。用规范错误处理缺少同意、版本不匹配和数值超界。评审签发后应答丢失怎样找回原授权，防止二次签发。 |
| `grant.revoke` | 域内授权引用。返回当前撤销状态。 | 仅对应域的授权管理者可调用。先持久化再确认。相同授权范围的重复请求应能确认已撤销。评审不可访问与不存在的记录是否共用响应。 |
| `capability.invoke` | 调用 ID、任务与执行上下文、能力版本、授权引用及固定参数 `unit=celsius`。返回调用及执行引用和模拟读数。 | 每次核对身份、域、任务、提供者、版本、epoch/term、期限与撤权。仅首次获准调用扣额。相同绑定且当前授权有效才返回已有回执。相同 ID 改绑到另一有效授权时返回 `CONFLICT`。 |

区分消息 ID、关联 ID 和持久调用 ID。先评审重放键的作用域及规范化规则，再冻结编码。纯模拟在同一事务内保存配额、结果和审计。连接断开后，重新建立身份并原样重试。将来的外部副作用需要单独评审持久执行意图与对账。

WP-011 之前，按 ADR-004/007 评审对端、可信确认和错误披露，按 ADR-005 核对重复签发及写入和确认中断，按 ADR-012 核对字段、版本、大小及错误码。扩展原型前由 ADR-009 确立隔离边界，ADR-020 单独处理发布和治理。实际证据链接到相应 REQ 与 CTS，完整系统用例仍待执行。
