# ADR-023 | First Linux local daemon

Status — Maintainer authorized this mock-only implementation on 2026-12-09. The decision concerns the first WP-011 slice. [WP-002 proposal](../../docs/WP-002-LOCAL-TRANSPORT-PROPOSAL.md) · [ADR-021](ADR-021-local-pilot.md)

- The foreground daemon accepts the admitted unprivileged Linux UID on an owner-only pathname socket. It maps that single UID to the built-in demo agent/domain and verifies the submitted routing fields. All processes with that UID share the trust boundary.
- The `paos-local-mock` 0.1 handshake requires the single `capability.invoke` feature. The supported method consumes a pure mock, with grants issued and revoked by the separate local operator CLI. Negotiation, framing and request limits apply before dispatch. An authenticated connection gives access to the route, and current authorization is checked on each request.
- The operator preprovisions a queued run for the demo task and domain. Core resolves that binding and records the invocation ID, separate scoped idempotency key, instance and canonical argument hash with quota and receipt in one transaction. The clock is sampled after acquiring the SQLite writer. A replay after expiry or revocation is denied. The working storage is the existing local `pilot-1` format with an additive binding table. Legacy CLI invocations and daemon invocations have separate replay routes.
- Later decisions cover separated service/operator identities, storage isolation from same-UID processes, untrusted extension admission, production transport, external effects and distributed recovery. Full CTS status remains `not_run`. [Separate account proposal](ADR-024-separate-linux-accounts.md)

---

# ADR-023｜首个 Linux 本地后台

状态 — 维护者于 2026-12-09 批准实现仅含模拟能力的首个 WP-011 切片。[WP-002 提案](../../docs/WP-002-LOCAL-TRANSPORT-PROPOSAL.md) · [ADR-021](ADR-021-local-pilot.md)

- 后台以前台进程运行，用仅属主可访问的本地套接字接纳指定的普通 Linux UID。后台将该 UID 映射到内置演示智能体及域，并核对报文路由字段。同一 UID 下的进程共享信任边界。
- `paos-local-mock` 0.1 握手要求唯一特性 `capability.invoke`。调用执行纯模拟，授权签发和撤销仍通过独立的本机操作者 CLI。协商、帧和请求限制先于派发。通过连接核验后，每次请求仍须检查当前授权。
- 操作者为演示任务和域预置排队执行。Core 从持久状态核对绑定，在同一事务内保存调用 ID、独立限域幂等键、实例、规范化参数摘要、配额和回执。在获得 SQLite 写事务后才取时，过期或撤权后拒绝重放。存储沿用本地 `pilot-1` 格式并新增绑定表，旧 CLI 与后台分别重放各自的调用。
- 后续单独评审独立服务与操作者身份、同 UID 存储隔离、不可信扩展、生产传输、外部副作用及分布式恢复。完整 CTS 保持 `not_run`。[分账户提案](ADR-024-separate-linux-accounts.md)
