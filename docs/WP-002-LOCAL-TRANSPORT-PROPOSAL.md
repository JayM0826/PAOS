# WP-002 Linux local transport proposal | Linux 本地传输提案

**Proposed for maintainer review.** This proposal covers transport, peer identity, and bounds for the first WP-011 daemon slice. The enabled operation is a grant-bound call to the built-in simulated temperature sensor. The existing PILOT-001 CLI remains an independent simulation. [English architecture §§19, 23, 33](../spec/en/PAOS-Architecture-v0.3-en.md) · [Method review](WP-002-LOCAL-METHOD-REVIEW.md) · [ADR-021](../spec/adr/ADR-021-local-pilot.md)

## Local identity and authority

- Use a pathname Unix stream socket inside a dedicated owner-only directory (mode `0700`), with an owner-only socket (mode `0600`). Run as the designated unprivileged local account. Verify the directory owner and mode and reject an unexpected object at the socket path. During orderly shutdown remove only the pathname this listener owns. A second listener or an unexplained stale path requires operator review. Linux applies filesystem permissions to pathname sockets. [Linux unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html)
- Check `SO_PEERCRED` for every accepted connection before reading a frame. Reject an unavailable credential or unmapped user ID. Map the kernel UID to one configured principal and allowed domain/roles in server-owned configuration. PID and GID can support diagnostics within that boundary. The kernel reports credentials from connection establishment. The first slice assumes a shared host user namespace and treats all processes under the admitted UID as one local principal. [Linux unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html)
- Socket access permits a connection. Each invocation still requires current membership and a scoped grant, with capability instance, version, task, audience, validity and revocation checked at dispatch. For the first slice, the trusted operator provisions the fixed grant outside this listener. Keep `grant.issue` and `grant.revoke` disabled over the socket until the authority and consent path have been reviewed. An ordinary app or WebView may present a requested action. The trusted consent path approves the actual bound operation.
- The outer envelope's `sender_id` is a declaration that must agree with the server-mapped principal. The server checks the selected `domain_id` and expected recipient before dispatch. A supplied `sent_at` never sets grant time or establishes consent. Read grant validity from the reviewed server time source. The proposal assumes neither a trusted reboot-resistant clock nor protection from an account that can modify the daemon or its database.
- **Message freshness is still a review decision.** The current parser checks that `sent_at` is RFC 3339 with a UTC `Z` suffix, but syntax validation does not meet REQ-023's message-time check. Before approving the profile, freeze the maximum accepted message age, future-clock skew, trusted UTC source and uncertainty behavior. The daemon must compare the request timestamp with its own reviewed time source before dispatch; it must never use the client timestamp to establish grant validity. If time quality is insufficient, define a fail-closed response. Continue to use a monotonic clock for connection and frame deadlines.
- **Suggested first-profile values, not approved:** for the same-host Linux mock only, reject `sent_at` more than 30 seconds older than the daemon's UTC reading or more than 2 seconds in its future. These candidate bounds match the current 30-second session lifetime and 2-second frame deadline. Check after parsing the complete envelope and before calling Core. A stale/future request would return `INVALID_ARGUMENT` without dispatch or quota change; inability to read server time would fail closed as `UNAVAILABLE`. Grant expiry remains based on Core's server time. This profile assumes the shared-host clock in ADR-023 and makes no secure-clock claim for reboots or other transports.

## Framing and limits to approve

Use a four-byte unsigned big-endian length prefix followed by one UTF-8 JSON object. A length prefix gives the receiver a byte bound before parsing. Newline delimiters would require an equally bounded scanner, and packet framing would need a separate portability review. Start with one fixed profile and version. The first frame is a bounded hello carrying a profile identifier, offered version and required features. The server acknowledges the selected profile/version and features before accepting a request. Reject an unsupported combination and close.

| Limit | Initial proposal |
| --- | --- |
| Payload, input and output | 1–16,384 bytes, excluding prefix |
| Parse depth | At most 16 levels, enforced while parsing; reject duplicate fields and unknown required features |
| Concurrent accepted sessions | 8 total, including incomplete hellos |
| Requests | 1 outstanding and 16 total per connection, in order; no batches or streams |
| Read and write deadlines | 2 s per complete frame in each direction; partial progress does not restart a deadline |
| Idle and maximum connection time | 5 s idle and 30 s absolute lifetime |
| Work admission | 1 active mock dispatch; return `RESOURCE_EXHAUSTED` if no capacity, with no queued side effects |

These are proposed ceilings for the pure local mock. Use a monotonic timer for I/O and worker deadlines. Cap allocation before reading a body. Reject truncated frames, invalid encodings, excess nesting or trailing data within the declared frame. For structural errors without a trusted correlation ID, close the connection. For an authenticated request with a valid correlation ID, return a bounded structured error with canonical code, generic message, retryability and correlation ID. An out-of-scope object must remain indistinguishable from an absent object where disclosure would expose it.

Use the existing envelope field names as the starting point for this opt-in profile. Map its request `body` to the inner `params` and its `method` to the method discriminator. The response body carries exactly one of `result` and `error`. Its inner error correlation ID must match the outer one. Check the strict inner shape, protocol and authorized domain before calling Core. The method examples are candidate shapes. The profile handshake, outer mapping and response rules require separate interoperability tests. [Candidate method schema](../spec/proposals/wp-002-local-methods.schema.json) · [Canonical envelope](../spec/schemas/paos-core.schema.json)

The [exchange fixtures](../spec/proposals/wp-002-envelope-examples.json) show a mock invocation request paired with success and revoked responses. Run `python tools/verify_wp002_envelopes.py` to check outer and inner structure, routing direction, method, domain, correlation and receipt binding to the requested invocation and run. This offline check has no socket or runtime identity context.

## Failure, retry and shutdown

Record distinct message, correlation and logical invocation identities. Reject a reused transport message ID within the session. **Cross-session message replay is not settled:** before approving the profile, decide whether an exact repeated envelope is handled only by durable logical idempotency or whether transport message IDs also need a bounded persistent replay window. If message IDs are persisted, freeze their scope, retention and behavior when the same ID is rebound to a different payload. Keep this decision separate from the logical invocation key. The suggested client retry uses a fresh message ID and the same invocation ID, idempotency key and argument binding; Core rechecks current authorization and either returns the stored receipt or rejects a changed binding. Confirm whether this logical replay rule alone satisfies REQ-023/CTS-023. If transport-ID uniqueness across sessions is required, specify a persistent bounded ledger before implementation. A confirmed commit survives loss of its reply. A timeout alone establishes neither success nor cancellation. Resolve an unknown commit outcome from durable state. External effects and grant issuance remain out of this safe retry rule until their own recovery behavior is reviewed.

On shutdown, stop accepts, reject new dispatch, discard incomplete requests and allow up to 5 s for the current pure mock to reach a commit or rollback. A terminated connection cannot report success for unconfirmed work. Verify the journal after restart and avoid synthetic receipts. Do not pass file descriptors, open network listeners, or accept traffic from untrusted extension runtimes for this slice.

## Implementation order after review

1. **Establish the local identity boundary.** All processes under the admitted UID share one principal and can access the files that the OS makes writable to that UID. Separate operator and client identities, storage isolation from the caller, and admission of untrusted extensions need their own reviewed deployment model.
2. **Bind Core to an existing run.** The current CLI creates `run:<request_id>` during invocation and uses the request ID as its retry key. The candidate daemon instead takes a previously created run reference and a separate idempotency key scoped to the verified principal and domain. Define how the operator preprovisions the run and grant. Derive task and domain from persisted state. Store the independent key, invocation ID, instance/version, argument binding and receipt atomically. Review a versioned format and a compatibility or migration decision before reusing a PILOT-001 database.
3. **Verify dispatch and recovery.** Settle profile negotiation, message freshness and cross-session replay semantics, and the treatment of incomplete and late frames. Decide how SQLite's existing 5 s busy timeout interacts with the proposed 2 s frame deadline and 5 s shutdown budget. Distinguish work never admitted from admitted work with an unknown outcome. Verify an authorized receipt, a denied request and reconnection after a lost reply with one durable completion and quota charge before exposing a local daemon entry point.

## Review gates

1. **ADR-007 and ADR-012** — Approve framing, closed message shapes, exact profile/version negotiation, deadlines, correlation, message-time freshness and cross-session replay behavior, and failure mapping. Demonstrate bounded allocation, malformed-input handling and shutdown in a Linux integration harness.
2. **ADR-004 and ADR-009** — Approve the local peer mapping and socket/host assumptions, then verify mismatched sender, unmapped principal, wrong domain and denied dispatch. Review a separate trusted consent interface before exposing administrative methods or isolation claims.
3. **ADR-005** — Approve commit and acknowledgement ordering, reconnection policy and unknown-outcome handling. The prior SQLite replay/revocation test is local transaction evidence. Restart, disconnect and response-loss tests for the daemon are separate evidence.
4. Record actual verification for REQ-009, REQ-023, REQ-034, REQ-036 and REQ-069–072 against the applicable CTS-009, CTS-023 and CTS-079–082 cases. Keep canonical status at `not_run` pending each full test.

---

## 中文

**维护者评审提案。** 适用于 WP-011 的首个 Linux 后台切片，讨论传输、对端身份和资源上限。首个开放操作是持有效授权调用内置模拟温度传感器。PILOT-001 CLI 继续作为独立本地模拟。[英文架构第 19、23、33 章](../spec/en/PAOS-Architecture-v0.3-en.md) · [逐方法评审](WP-002-LOCAL-METHOD-REVIEW.md) · [ADR-021](../spec/adr/ADR-021-local-pilot.md)

### 本地身份与权限

- 使用有路径的 Unix 流式套接字。专用目录权限为 `0700`，套接字权限为 `0600`，以指定的非特权本机账户运行。检查目录属主及权限，拒绝套接字路径上出现的意外对象。正常退出仅移除当前监听器拥有的端点。重复监听或来源不明的陈旧端点交由操作者核对。Linux 有路径的套接字受文件系统权限约束。[Linux unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html)
- 接受连接后，读取帧前通过 `SO_PEERCRED` 核对内核提供的对端身份。缺少凭据或 UID 无映射即拒绝。服务端配置将内核 UID 映射到一个主体及其允许的域和角色。PID 和 GID 可用于诊断。内核提供连接建立时的凭据。本切片假定使用同一宿主用户命名空间，同一准入 UID 下的进程共享一个本地主体。[Linux unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html)
- 套接字权限只决定能否连接。每次调用还须验证当前成员资格与限域授权，派发时检查能力实例、版本、任务、受众、期限及撤权。首个切片的固定授权由可信本机操作者在监听器之外预置。在权威端和可信确认路径获准前，套接字禁用 `grant.issue` 和 `grant.revoke`。普通应用或 WebView 可以展示拟执行操作，由可信确认路径确认实际绑定操作。
- 外层 `sender_id` 只是声明，须与服务端映射的主体一致。派发前还须检查所选域和预期接收者。请求的 `sent_at` 不决定授权时间，也不构成同意。授权期限使用经过评审的服务端时间源。此提案不假定存在抗重启回拨时钟，也不抵御能修改后台进程或数据库的账户。
- **消息时效仍待评审。** 当前解析器只检查 `sent_at` 是否为带 UTC `Z` 后缀的 RFC 3339 时间；格式正确不等于满足 REQ-023 的消息时间检查。批准 profile 前，须冻结消息最大年龄、允许的未来时钟偏差、可信 UTC 来源及时间不确定时的行为。派发前由后台用经过评审的自身时间源核对消息时间；授权有效期不得由客户端时间戳决定。时间质量不足时定义 fail-closed 响应。连接和帧期限继续使用单调时钟。
- **建议的首个 profile 值，尚未批准：** 仅对同一宿主的 Linux 模拟后台，若 `sent_at` 比后台 UTC 时间早 30 秒以上，或晚 2 秒以上，则拒绝。建议值对应当前 30 秒连接寿命和 2 秒帧期限。完整信封解析后、调用 Core 前执行检查。过旧/过未来的消息候选返回 `INVALID_ARGUMENT`，不派发、不扣配额；若无法读取服务端时间，则用 `UNAVAILABLE` fail-closed。授权过期仍由 Core 的服务端时间判断。此 profile 假定 ADR-023 的共享宿主时钟，不宣称重启安全时钟，也不适用于其他传输。

### 待评审的帧格式与限制

每帧由四字节大端无符号长度和一个 UTF-8 JSON 对象组成。接收方可以在解析前核对字节数。若改用换行分隔，需要同等有界的扫描机制；分包传输需单独评审可移植性。首个配置只支持一种 profile/version。连接首帧为有界握手，声明配置标识、可用版本与必需特性。服务端确认版本及特性后才接受请求。无法协商时拒绝并关闭连接。

| 限制项 | 初始提案 |
| --- | --- |
| 输入与输出载荷 | 1–16,384 字节，不含长度前缀 |
| 解析深度 | 解析时最多 16 层，拒绝重复字段及未知必需特性 |
| 并发会话 | 总计 8 个，计入未完成握手 |
| 请求数 | 单连接同时最多 1 个、累计最多 16 个，按序处理，禁止批处理及流式请求 |
| 读写期限 | 每个方向每帧 2 秒，收到部分内容不重置期限 |
| 空闲与连接绝对寿命 | 空闲 5 秒，存活至多 30 秒 |
| 工作准入 | 同时派发 1 项模拟操作，无容量时返回 `RESOURCE_EXHAUSTED`，无排队副作用 |

这些上限只针对纯本地模拟提案。I/O 和工作期限使用单调计时器。读消息体前核对分配量上限。拒绝截断帧、无效编码、超深嵌套及帧内尾随内容。无法确定可信关联 ID 时，关闭连接。已认证且有合法关联 ID 时，返回有大小约束的结构化错误，包含规范错误码、通用说明、可重试标志和关联 ID。当差异会泄露对象时，作用域外引用和缺失引用应表现一致。

首个配置沿用规范信封的字段名。请求的 `method` 映射到内层方法标签，`body` 映射到内层 `params`。响应消息体只携带 `result` 或 `error` 之一。内层错误关联 ID 须与外层一致。验证方法字段、协议版本和域授权后才调用 Core。方法样例仍是候选结构，profile 握手、外层映射及响应规则须单独验证互操作性。[候选方法 Schema](../spec/proposals/wp-002-local-methods.schema.json) · [规范信封 Schema](../spec/schemas/paos-core.schema.json)

[交换样例](../spec/proposals/wp-002-envelope-examples.json)使用模拟调用请求，分别配对成功与撤权响应。运行 `python tools/verify_wp002_envelopes.py` 核对内外结构、收发方向、方法、域、关联 ID，以及回执与请求的调用和执行记录是否一致。该离线检查没有套接字或运行时身份上下文。

### 失败、重试与退出

消息标识、关联标识与逻辑调用身份应彼此区分。同一会话内拒绝重复的传输消息 ID。**跨会话消息重放尚未定案：**批准 profile 前，需决定完全相同的信封是否只依靠持久化逻辑幂等处理，还是传输消息 ID 也须进入有界持久重放窗口。若持久化消息 ID，须冻结其作用域、保留期，以及同一 ID 改绑不同载荷时的行为。此决定须与逻辑调用键分开。建议客户端重试时使用新消息 ID，同时沿用调用 ID、幂等键和相同参数绑定；Core 重新核验当前授权后，返回已存回执或拒绝改绑请求。请确认仅靠此逻辑重放规则是否满足 REQ-023/CTS-023；如需跨会话唯一的传输 ID，实施前还须规定有界持久账本。应答丢失不影响已确认提交，超时本身也不能证明成功或取消。结果未知时查阅持久状态。外部副作用与授权签发的恢复规则获准前，不纳入本地模拟的重试规则。

退出时停止接受连接，拒绝新派发，丢弃未完成请求，并给正在执行的纯模拟操作最多 5 秒完成提交或回滚。已断开的会话不能把未确认操作当成成功。重启后核对日志，不生成虚构回执。本切片不传递文件描述符，不开启网络监听，不接受不可信扩展运行时的请求。

### 评审通过后的实施顺序

1. **建立本地身份边界。** 同一准入 UID 下的进程共享一个主体，也能访问操作系统允许该 UID 写入的文件。区分操作者和客户端、保护存储免受调用者修改，或接纳不可信扩展，都需要另行评审部署模型。
2. **让 Core 绑定已有执行。** 现有 CLI 在调用时创建 `run:<request_id>`，并用请求 ID 作为重试键。后台方案应接收已有执行引用和独立幂等键，按可信主体及域限定键的作用域。明确本机操作者如何预置执行和授权，从持久记录取得任务与域，并原子保存独立键、调用 ID、实例及版本、参数绑定和回执。复用 PILOT-001 数据库前需评审版本格式及兼容或迁移方案。
3. **验证派发与恢复。** 确定配置协商、消息时效、跨会话重放语义，以及不完整和超期帧的处置。确认 SQLite 当前 5 秒写锁等待与候选 2 秒帧期限、5 秒退出预算之间的关系。区分未受理的操作与已受理但结果未知的操作。开放本地后台入口前，验证已授权调用、拒绝的请求，以及回执丢失后重连只保留一次完成和一次扣额。

### 评审与验证

1. **ADR-007 与 ADR-012：** 批准帧格式、封闭消息结构、精确版本协商、期限、关联、消息时效、跨会话重放行为与错误映射。用 Linux 集成测试验证分配有界、无效输入处理和退出。
2. **ADR-004 与 ADR-009：** 确认本机对端映射与套接字、宿主假设，再验证发送者声明不符、主体未映射、域不符及派发被拒。管理方法上线及任何隔离承诺前，评审独立可信确认接口。
3. **ADR-005：** 审查提交与确认顺序、重连策略及未知结果处理。已有 SQLite 重放与撤权测试提供本地事务证据。后台重启、断连及应答丢失需要独立证据。
4. 对照适用的 CTS-009、CTS-023、CTS-079–082 记录 REQ-009、REQ-023、REQ-034、REQ-036、REQ-069–072 的真实验证结果。完整用例执行前保持 `not_run`。
