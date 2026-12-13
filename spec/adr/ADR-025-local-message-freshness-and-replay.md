# ADR-025 | Local message freshness and replay

Status — Accepted for the first `paos-local-mock` Linux profile. This decision is limited to the pure simulated capability in the owner-local daemon; it does not complete CTS-023 or authorize other transports, external effects or administrative methods. Related: [ADR-023](ADR-023-first-local-daemon.md), [REQ-014/023](../en/PAOS-Architecture-v0.3-en.md), [CTS-023](../tests/acceptance.json), [WP-002 transport proposal](../../docs/WP-002-LOCAL-TRANSPORT-PROPOSAL.md).

## Decision

- A request or response envelope must use an RFC 3339 UTC `sent_at` ending in `Z`. At each receiving endpoint, accept the message exactly when `now - 30 seconds <= sent_at <= now + 2 seconds`. Both limits are inclusive. The receiver samples its own UTC wall clock; the sender's timestamp never sets grant validity or proves consent. Monotonic time remains the clock for connection, idle and frame deadlines.
- The daemon checks a fully decoded request after peer/session and routing checks and before Core dispatch. A stale or future request returns `INVALID_ARGUMENT`; it is not dispatched, audited as an invocation, or charged quota. The client applies the same window to daemon responses before interpreting a receipt. A stale or future response is `UNAVAILABLE` because the invocation outcome cannot be trusted; the client may retry with the same logical invocation binding.
- UTC comes from the local operating-system wall clock. A pre-epoch reading or conversion/range failure is unavailable. The daemon then fails closed before dispatch and closes the session; the client reports `UNAVAILABLE` for the missing reply. If the client cannot read its clock before sending, it reports `UNAVAILABLE` without sending. If the client cannot validate a received reply because its clock is unavailable, it reports `UNAVAILABLE` and treats the outcome as unknown. Arithmetic overflow while forming the window also fails closed as `UNAVAILABLE`.
- A transport `message_id` must be unique within one session; a duplicate in that session is rejected. This profile does not promise global or cross-session message-ID uniqueness and stores no durable transport-ID replay ledger. On a reconnect after an uncertain pure-mock call, the client uses a fresh message ID and retains the invocation ID, scoped idempotency key and exact instance/argument binding. Core rechecks current authorization before returning a stored receipt; a changed binding conflicts, and quota is not charged twice. No blind replay rule is extended to effectful methods, grant issuance/revocation or other transports.
- The 30-second age and 2-second future allowance are profile limits, not evidence of a secure, synchronized or reboot-resistant clock. This same-host prototype assumes the host clock is usable and does not claim resistance to clock manipulation by a process in the admitted UID trust boundary.
- A request rejected before Core dispatch does not create a Core invocation-audit row. That remains partial REQ-034 coverage; add a transport security-event audit before broadening caller exposure.

## Test vectors and evidence

At `2023-11-14T22:14:00Z`, the oldest accepted timestamp is `2023-11-14T22:13:30Z`, and the newest is `2023-11-14T22:14:02Z`. One nanosecond outside either bound is rejected. Tests also cover malformed UTC, stale/future requests with no dispatch or quota change, stale/future responses, clock-conversion failure before dispatch, and fresh-ID reconnect after a committed reply is lost. These are implementation tests for this local profile; canonical CTS-023 remains `not_run` until its complete acceptance scenario is executed.

---

# ADR-025｜本地消息时效与重放

状态——批准用于首个 `paos-local-mock` Linux 配置。本决策仅适用于属主本机后台中的纯模拟能力；不代表 CTS-023 已完成，也不授权其他传输、外部副作用或管理方法。关联：[ADR-023](ADR-023-first-local-daemon.md)、[REQ-014/023](../zh/PAOS-Architecture-v0.3-zh.md)、[CTS-023](../tests/acceptance.json)、[WP-002 传输提案](../../docs/WP-002-LOCAL-TRANSPORT-PROPOSAL.md)。

## 决策

- 请求和响应信封的 `sent_at` 必须是以 `Z` 结尾的 RFC 3339 UTC 时间。接收端仅在 `now - 30 秒 <= sent_at <= now + 2 秒` 时接受；两个边界均包含在内。接收端读取本机 UTC 墙上时钟；发送端时间戳不能确定授权有效期，也不能证明用户同意。连接、空闲和帧期限继续使用单调时钟。
- 后台在完整解码请求、核验对端/会话与路由后，并在调用 Core 前检查时效。过旧或超前的请求返回 `INVALID_ARGUMENT`，不派发、不作为调用写入审计，也不扣配额。客户端在解释后台回执前，对响应执行相同窗口校验。过旧或超前的响应返回 `UNAVAILABLE`，因为无法信任该调用结果；客户端可用相同逻辑调用绑定重试。
- UTC 时间取自本机操作系统墙上时钟。时钟早于 Unix 纪元，或时间转换/范围校验失败，都视为不可用。此时后台在派发前 fail-closed 并关闭会话；客户端因未收到回执而报告 `UNAVAILABLE`。客户端若在发送前无法读取时钟，则报告 `UNAVAILABLE` 且不发送请求。客户端若无法读取时钟以校验已收回执，也报告 `UNAVAILABLE` 并将结果视为未知。计算时效窗口发生溢出同样 fail-closed，返回 `UNAVAILABLE`。
- 传输 `message_id` 在单个会话内必须唯一；同一会话重复 ID 会被拒绝。本配置不保证全局或跨会话消息 ID 唯一，也不持久化传输 ID 重放账本。纯模拟调用结果不确定时，客户端重连并使用新的消息 ID，同时保留调用 ID、限域幂等键以及完全相同的实例/参数绑定。Core 在返回已存回执前重新检查当前授权；绑定变化产生冲突，配额不会重复扣减。此重放规则不扩展到有副作用方法、授权签发/撤销或其他传输。
- 30 秒消息寿命和 2 秒未来容差是该配置的限制，不代表时钟安全、同步或可抵抗重启回拨。同机原型假定宿主时钟可用，也不声称抵御准入 UID 信任边界内进程对时钟的操纵。
- 在进入 Core 派发前被拒绝的请求不会生成 Core 调用审计记录。这仍是 REQ-034 的部分覆盖；扩大调用方范围前须增加传输安全事件审计。

## 测试向量与证据

当 `now` 为 `2023-11-14T22:14:00Z`，最早接受时间是 `2023-11-14T22:13:30Z`，最晚接受时间是 `2023-11-14T22:14:02Z`。任一边界之外 1 纳秒均拒绝。实现测试还覆盖无效 UTC、过旧/超前请求不派发且不扣配额、过旧/超前响应、派发前的时钟转换失败，以及提交后回执丢失再以新消息 ID 重连。它们是该本地配置的实现测试；在完整执行验收场景前，规范 CTS-023 仍为 `not_run`。
