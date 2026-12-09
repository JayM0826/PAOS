# First real sensor on PAOS

WP-020 / WP-021 review for the first device milestone in architecture §§12 and 21. A Linux Full node should discover an ESP32-S3 Micro node, pair it to one personal domain, obtain permission for a temperature read, return a receipt from a real sensor, and deny another read after revocation. Build the same capability on Zephyr for the cross-kernel gate. The existing [Linux mock](WP-011-LINUX-MOCK.md) supplies the operator workflow and regression baseline.

## Implementation order

1. **Measure on the bench.** Select a board and external temperature sensor with supported drivers. Record the exact board, sensor, wiring, SDK version and firmware commit. Use the SDK driver and collect timestamped readings under at least two ordinary conditions in which the reading changes. Disconnect the sensor and verify an explicit fault. USB serial can record diagnostics for this step. Device pairing and PAOS authorization are tested separately.
2. **Review enrollment and transport.** Resolve the device proof, pairing code binding and expiry, storage of trust roots, revocation freshness, bounds, and replay behavior required by §12. Use the SDK's supported authenticated transport primitives. Before enabling a capability, prove the transport identity maps to the enrolled Micro device, the displayed one-time pairing action binds the intended domain and device public key, and discovery alone confers no trust. Keep the first demo online on a private LAN with one authority.
3. **Integrate a single capability.** Declare the real sensor as a separate provider/instance from the simulated one. The firmware HAL obtains a sample and surfaces a typed failure if the driver cannot return one. Core uses the current grant to authorize a read of the enrolled instance. The result reports Celsius, provenance and freshness. A sensor error or stale observation remains distinguishable from a confirmed sample. Keep the operator receipt and audit query usable on the Linux node.
4. **Test recovery before expanding the capability set.** Reuse the same logical invocation on retry and verify the persisted receipt references the original sample. Treat a lost response as an unresolved outcome until reconciliation. Review where the original sample is retained across a board restart and how the bounded device journal prevents replay or eviction from silently becoming a fresh read. Document behavior for each network and process boundary. Run the same authorized and negative cases on both ports.

## Proposed enrollment and transport profile

This proposal is for one ESP32-S3 on a dedicated private LAN, one Linux authority and one personal domain. USB is the physical enrollment channel selected by the operator. Ordinary capability calls use TCP with TLS 1.3 mutual certificate authentication. The Micro device initiates the connection. Discovery names and network addresses only help locate a candidate.

1. **Confirm the physical device and domain.** The operator connects the intended board directly and opens a local enrollment session. Core creates a 128-bit random nonce with a five-minute expiry and persists the candidate domain, expected board profile and session state. The device generates a P-256 key using its SDK RNG and returns a signed PKCS #10 request with the nonce encoded as 32 lowercase hex digits in the subject common name. Core verifies the signature and exact pending nonce. It displays the one-time code, domain, board profile and SHA-256 fingerprint of the DER public-key structure for explicit confirmation. The selected physical USB channel is trusted for this commissioning step. Use a directly attached controlled board and a pinned bench firmware build.
2. **Activate exactly one membership.** After confirmation Core consumes the nonce in the same transaction that stores the exact public-key fingerprint, issued certificate, domain, device principal and enrollment generation. The operator can fetch that same public certificate again with the same confirmed enrollment and key if delivery fails. The nonce cannot authorize a second enrollment. Core chooses certificate subject, extensions and roles itself. Provision the scoped CA, expected server DNS name and client certificate over the same physical channel. The device retains its own key. Evaluate protected key storage on both ports, including reset and power-loss behavior, before claiming resistance to physical key extraction.
3. **Authenticate both endpoints.** Use ECDSA P-256/SHA-256 certificates and one owner-controlled pilot CA. Require certificate validity, expected endpoint name or enrolled device fingerprint, and the appropriate server/client extended key usage. Core resolves the certificate key to an active enrollment and verifies the domain and generation on each request. Use a dedicated CA and service identity, and keep its signing key outside the listener. Disable session resumption and early data in this slice. Test the exact ESP-IDF and Zephyr TLS builds with the same certificates and negative vectors before choosing supported configurations. The board gets trusted UTC from the operator over direct USB during enrollment. After a reset that loses trusted time, require the same local time setup before reconnecting. A board with absent or uncertain time denies connection or dispatch. [TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) · [PKCS #10](https://www.rfc-editor.org/rfc/rfc2986)
4. **Bound the wire input.** Propose one four-byte big-endian length followed by a UTF-8 JSON object, with a 4,096-byte body ceiling and a two-second complete-frame deadline. Reject zero/oversize lengths before allocating the body, duplicate or unknown fields, trailing bytes and protocol versions outside the negotiated profile. Use the §12 envelope and compare domain, sender and recipient against authenticated connection state. Limit nesting to eight levels and allow one pending invocation per device. Check messages for allowed method, direction, correlation, UTC expiry and expected phase before acting. Guard handshake rate and idle time without removing the limits after authentication.

## Proposed dispatch and recovery rules

- **Authorize before dispatch.** An authenticated board advertises readiness for one call, with a random single-use challenge scoped to the connection. Core commits the invocation binding and quota reservation after checking the current grant, active device generation, epoch and term. It sends the matched permit on that same connection with a five-second maximum validity and only the reviewed temperature capability and Celsius input. The device checks the authority, challenge, binding, freshness and call phase before touching the driver. A reconnect starts with fresh challenge and an online recheck. A TLS session by itself grants no access.
- **Define the revoke ordering.** Authorization and revocation serialize at Core's writer. If revocation commits first, the authority issues no new permit. A permit committed earlier can still be in flight, within its bounded validity. After revocation Core refuses fresh dispatch and release of a receipt under the revoked grant. The device drops unused permits on disconnect or expiry. The test records dispatch and driver-call counts separately from whether a caller received a result.
- **Keep one durable execution identity.** Bind the device generation, per-device dispatch sequence, invocation ID, caller, run, grant, instance/version and exact Celsius input. Core persists the sequence with the invocation before sending. The device persists its sequence high-water mark and pending binding together before reading the driver. It persists the terminal sample or typed failure before acknowledging. Retain the unresolved record until Core acknowledges a durable receipt; storage full denies new work. The sequence must increase for new invocations. A duplicate can recover only the exact known result with a fresh online authorization. An older sequence with no retained result cannot cause a new read. Corrupt or erased storage requires a new enrollment generation. A power cut between driver read and terminal commit leaves an explicit unresolved result. Core does not allocate a fresh sequence to silently retry that invocation.

## Review decisions and expected evidence

| Decision | First test evidence | Canonical case |
| --- | --- | --- |
| How the enrollment session binds identity, device key, domain, nonce and expiry | The intended board pairs once. Same-name discovery announcements and expired or consumed proofs do not grant membership. Capture results using test credentials and record rejection reason classes. | CTS-022 |
| Which identity is checked at both ends and how freshness is enforced | Current authorized read returns a real sample. Before pairing, after revocation and on stale reconnect, the device refuses a read. Compare device driver-call counts and Core audit. Re-establish authority before resuming ordinary calls after reconnect. | CTS-009, CTS-023 |
| What constitutes the immutable invocation binding and durable acknowledgement | Repeat an invocation after the response is lost, then power-cycle the Micro node. Confirm one logical result and audit ordering, or explicitly surface unresolved status when evidence is insufficient. A changed binding never reuses a receipt. | CTS-014 |
| The shared decoder limits and capability behavior on both board targets | Run one set of fixtures on both ports, covering wrong identity claims, expired requests, overlong frames, sensor faults and retries. Record firmware size, peak RAM and end-to-end latency with environment and sample count. | CTS-023, CTS-042, CTS-043 |
| Cold restart and durable storage | Test loss of trusted time, lost certificate delivery, power cuts before and after the device journals a result, and a full or erased journal. Record Core audit, the device generation, outcome status and driver-call count for each case. | CTS-014, CTS-022, CTS-023 |

The first hardware demo requires a physical board and evidence from the actual driver. Bench measurements, synthetic fixtures and CI each provide different evidence. The canonical CTS entries remain `not_run` until the specified scenarios have been executed. Before implementation of the Micro SDK or enrollment, record maintainer decisions on the wire format, trust model and authority boundaries.

---

# 接入 PAOS 的第一台真实传感器

WP-020 / WP-021 首台设备评审，依据英文架构第 12、21 节。目标是在 Linux Full 节点发现 ESP32-S3 Micro 节点，将其配对到一个个人域，获准后读取真实温度并取得回执，撤权后再次读取被拒绝。再将同一能力移植到 Zephyr，验证跨内核行为。[Linux 本地模拟](WP-011-LINUX-MOCK.md)提供当前的操作流程和回归基线。

## 实现顺序

1. **先在台架取得实测读数。** 选用有成熟驱动的开发板和外接温度传感器，记录板型、传感器、接线、SDK 版本和固件提交。用 SDK 驱动在至少两种会引起普通温度变化的条件下采集带时间的读数，并验证断开传感器时报告明确故障。USB 串口可用于记录诊断，设备配对和 PAOS 授权另行验证。
2. **评审入网和传输。** 确定第 12 节需要的设备证明、配对码绑定与时限、信任根存储、撤权时效、消息边界和重放行为。采用 SDK 支持的认证传输组件。开放调用前，验证传输身份映射到已入网的 Micro 设备，用户确认的一次性配对绑定目标域及设备公钥，发现设备本身不授信。首个演示使用单一权威节点，设备在私有局域网在线运行。
3. **接入一个真实能力。** 为真实传感器声明独立的提供者和实例。固件 HAL 读取传感器，驱动故障时返回明确错误。Core 用当前授权决定是否允许读取已入网的实例。结果记录摄氏温度、来源及新鲜度。传感器故障和过期数据都应与确认有效的读数区分。Linux 节点继续提供回执和审计查询。
4. **先验证恢复再增加能力。** 重试沿用同一逻辑调用，核对持久回执是否对应原样本。丢失回复后，在对账确认前保持结果未明。评审板子重启后保存原样本的位置，以及设备端日志在容量有限时如何避免把重放或记录淘汰误当作新读取。记录不同网络和进程故障下的行为，并在两个移植版本上执行同一组获准和拒绝用例。

## 入网与传输方案

本提案在专用私有局域网中使用一块 ESP32-S3、一个 Linux 权威节点和一个个人域。操作者选择 USB 作为实物入网通道。普通能力调用通过 TCP 上的 TLS 1.3 双向证书认证，连接由 Micro 设备主动建立。发现名称和网络地址仅用于定位候选设备。

1. **确认实物设备和目标域。** 操作者直连目标板并启动本机入网会话。Core 生成 128 位随机数，设定五分钟有效期，并持久化候选域、预期板卡规格及会话状态。设备使用 SDK 随机数生成器创建 P-256 密钥，通过签名的 PKCS #10 请求返回公钥，请求的主体通用名称为 32 位小写十六进制随机数。Core 验证签名及未使用的随机数，在本机界面展示一次性配对码、目标域、板卡规格和 DER 公钥结构的 SHA-256 指纹，由操作者明确确认。这一步信任选定的实体 USB 通道，使用受控直连板卡和固定的台架固件构建。
2. **只激活一次成员关系。** 确认后，Core 在同一事务中消耗随机数，并保存确切公钥指纹、签发的证书、所属域、设备主体和入网代次。证书传送失败时，操作者可凭同一次已确认的入网和同一密钥取回原公开证书。原随机数不能开启第二次入网。证书主体、扩展和角色由 Core 决定。用同一实体通道配置专用 CA、预期服务端 DNS 名称和客户端证书。私钥保留在设备上。两套移植版本须实测受保护密钥的保存、复位与断电行为，才能声明可防御实物密钥提取。
3. **双端认证。** 使用 ECDSA P-256/SHA-256 证书和由所有者控制的试验 CA。验证证书有效期、服务端预期名称或已入网设备的公钥指纹，以及对应的服务端或客户端扩展密钥用途。Core 将证书公钥解析为有效入网记录，每次请求核查域和入网代次。使用专用 CA 与服务身份，签发私钥放在监听进程之外。首版禁用会话恢复和早期数据。确定支持的配置前，用同一批测试证书和拒绝用例实际验证 ESP-IDF 和 Zephyr 的 TLS 构建。设备入网时从操作者经直连 USB 设置可信 UTC。重启丢失可信时间后，重连前须重新通过本机通道设置时间。时间缺失或不可靠时，设备拒绝建立连接或执行调用。[TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) · [PKCS #10](https://www.rfc-editor.org/rfc/rfc2986)
4. **限制线上输入。** 提议使用四字节大端长度，后接 UTF-8 JSON 对象，正文上限 4,096 字节，完整报文两秒超时。分配正文缓冲区前拒绝零长度和超长报文，拒绝重复或未知字段、末尾多余字节及协商规格之外的协议版本。沿用第 12 节报文信封，将域、发送者和接收者与已认证连接状态核对。嵌套最多八层，每台设备最多一个未完成调用。执行前检查方法、方向、关联标识、UTC 有效期及调用阶段。握手频率和连接空闲时间均设上限，认证后仍执行报文限制。

## 派发和恢复方案

- **派发前核权。** 已认证的板卡声明可接收一个调用，并生成仅供当前连接一次使用的随机挑战。Core 检查当前授权、设备入网代次、epoch 和 term，再提交调用绑定和配额预留。在同一连接送出匹配的许可，最长有效期五秒，仅允许经评审的温度能力及摄氏输入。设备触碰驱动前核对权威、随机挑战、绑定、时效和阶段。重连后重新生成挑战并在线核权。仅建立 TLS 连接不会获得访问权限。
- **定义撤权顺序。** 授权和撤权在 Core 写事务中排序。撤权先提交后，权威不再发放新许可。之前提交的许可可能仍在传输，只在限定时效内有效。撤权后，Core 拒绝新派发，也拒绝凭已撤授权取回回执。断线或许可过期时，设备丢弃未使用的许可。测试分别记录派发次数、驱动调用次数和调用者是否收到结果。
- **持久化唯一执行身份。** 调用绑定设备入网代次、设备派发序号、调用 ID、调用者、执行、授权、实例及版本，以及确切的摄氏输入。Core 发送前把序号与调用一起提交。设备读取驱动前，把已接受的最大序号与待处理绑定一起持久化。确认前先持久化终态样本或明确故障。Core 确认持久回执前保留未解决记录，容量不足时拒绝新调用。新调用只能使用递增序号。重复调用须重新在线核权，且只可取回完全匹配的已有结果。旧序号即使找不到保留的结果，也不能触发新读取。存储损坏或擦除须建立新的入网代次。若驱动已读取但终态尚未提交时断电，结果保持未明，Core 不为同一次调用另分配序号来触发新读取。

## 待决事项与验收证据

| 待决事项 | 首批证据 | 规范用例 |
| --- | --- | --- |
| 入网会话如何绑定身份、设备密钥、域、随机数和时限 | 目标板可配对一次。同名发现消息、过期或已使用的证明均不能建立成员关系。使用测试凭据记录结果和拒绝类型。 | CTS-022 |
| 两端检查什么身份，授权时效如何校验 | 当前授权可取得真实读数。未配对、撤权后和过期重连时，设备拒绝读取。核对驱动调用计数和 Core 审计。恢复普通调用前应重新核验当前权威。 | CTS-009、CTS-023 |
| 如何固定调用绑定并确认数据已经持久化 | 丢失答复后重试，并对 Micro 节点断电重启。确认只有一个逻辑结果且审计有序，证据不足时明确报告结果未明。改变绑定时不得复用回执。 | CTS-014 |
| 两端共享的解码上限和能力行为 | 在两个平台运行同一组用例，覆盖身份声明错误、请求过期、超长报文、传感器故障及重试。记录固件体积、内存峰值和端到端延迟，并附环境和样本数。 | CTS-023、CTS-042、CTS-043 |
| 冷启动与持久化存储 | 测试可信时间丢失、证书投递丢失、记入设备日志前后断电，以及日志写满或擦除。逐项记录 Core 审计、设备入网代次、结果状态和驱动调用次数。 | CTS-014、CTS-022、CTS-023 |

首台设备演示需要实物和实际驱动证据。台架测量、合成样例和 CI 分别提供不同证据。完成规定场景之前，规范 CTS 保持 `not_run`。实现 Micro SDK 或设备入网之前，先记录维护者对线上格式、信任模型和权限边界的决策。
