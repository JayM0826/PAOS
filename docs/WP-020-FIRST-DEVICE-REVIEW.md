# First real sensor on PAOS

WP-020 / WP-021 review for the first device milestone in architecture §§12 and 21. A Linux Full node should discover an ESP32-S3 Micro node, pair it to one personal domain, obtain permission for a temperature read, return a receipt from a real sensor, and deny another read after revocation. Build the same capability on Zephyr for the cross-kernel gate. The existing [Linux mock](WP-011-LINUX-MOCK.md) supplies the operator workflow and regression baseline.

## Implementation order

1. **Measure on the bench.** Select a board and external temperature sensor with supported drivers. Record the exact board, sensor, wiring, SDK version and firmware commit. Use the SDK driver and collect timestamped readings under at least two ordinary conditions in which the reading changes. Disconnect the sensor and verify an explicit fault. USB serial can record diagnostics for this step. Device pairing and PAOS authorization are tested separately.
2. **Review enrollment and transport.** Resolve the device proof, pairing code binding and expiry, storage of trust roots, revocation freshness, bounds, and replay behavior required by §12. Use the SDK's supported authenticated transport primitives. Before enabling a capability, prove the transport identity maps to the enrolled Micro device, the displayed one-time pairing action binds the intended domain and device public key, and discovery alone confers no trust. Keep the first demo online on a private LAN with one authority.
3. **Integrate a single capability.** Declare the real sensor as a separate provider/instance from the simulated one. The firmware HAL obtains a sample and surfaces a typed failure if the driver cannot return one. Core uses the current grant to authorize a read of the enrolled instance. The result reports Celsius, provenance and freshness. A sensor error or stale observation remains distinguishable from a confirmed sample. Keep the operator receipt and audit query usable on the Linux node.
4. **Test recovery before expanding the capability set.** Reuse the same logical invocation on retry and verify the persisted receipt references the original sample. Treat a lost response as an unresolved outcome until reconciliation. Review where the original sample is retained across a board restart and how the bounded device journal prevents replay or eviction from silently becoming a fresh read. Document behavior for each network and process boundary. Run the same authorized and negative cases on both ports.

## Review decisions and expected evidence

| Decision | First test evidence | Canonical case |
| --- | --- | --- |
| How the enrollment session binds identity, device key, domain, nonce and expiry | The intended board pairs once. Same-name discovery announcements and expired or consumed proofs do not grant membership. Capture results using test credentials and record rejection reason classes. | CTS-022 |
| Which identity is checked at both ends and how freshness is enforced | Current authorized read returns a real sample. Before pairing, after revocation and on stale reconnect, the device refuses a read. Compare device driver-call counts and Core audit. Re-establish authority before resuming ordinary calls after reconnect. | CTS-009, CTS-023 |
| What constitutes the immutable invocation binding and durable acknowledgement | Repeat an invocation after the response is lost, then power-cycle the Micro node. Confirm one logical result and audit ordering, or explicitly surface unresolved status when evidence is insufficient. A changed binding never reuses a receipt. | CTS-014 |
| The shared decoder limits and capability behavior on both board targets | Run one set of fixtures on both ports, covering wrong identity claims, expired requests, overlong frames, sensor faults and retries. Record firmware size, peak RAM and end-to-end latency with environment and sample count. | CTS-023, CTS-042, CTS-043 |

The first hardware demo requires a physical board and evidence from the actual driver. Bench measurements, synthetic fixtures and CI each provide different evidence. The canonical CTS entries remain `not_run` until the specified scenarios have been executed. Before implementation of the Micro SDK or enrollment, record maintainer decisions on the wire format, trust model and authority boundaries.

---

# 接入 PAOS 的第一台真实传感器

WP-020 / WP-021 首台设备评审，依据英文架构第 12、21 节。目标是在 Linux Full 节点发现 ESP32-S3 Micro 节点，将其配对到一个个人域，获准后读取真实温度并取得回执，撤权后再次读取被拒绝。再将同一能力移植到 Zephyr，验证跨内核行为。[Linux 本地模拟](WP-011-LINUX-MOCK.md)提供当前的操作流程和回归基线。

## 实现顺序

1. **先在台架取得实测读数。** 选用有成熟驱动的开发板和外接温度传感器，记录板型、传感器、接线、SDK 版本和固件提交。用 SDK 驱动在至少两种会引起普通温度变化的条件下采集带时间的读数，并验证断开传感器时报告明确故障。USB 串口可用于记录诊断，设备配对和 PAOS 授权另行验证。
2. **评审入网和传输。** 确定第 12 节需要的设备证明、配对码绑定与时限、信任根存储、撤权时效、消息边界和重放行为。采用 SDK 支持的认证传输组件。开放调用前，验证传输身份映射到已入网的 Micro 设备，用户确认的一次性配对绑定目标域及设备公钥，发现设备本身不授信。首个演示使用单一权威节点，设备在私有局域网在线运行。
3. **接入一个真实能力。** 为真实传感器声明独立的提供者和实例。固件 HAL 读取传感器，驱动故障时返回明确错误。Core 用当前授权决定是否允许读取已入网的实例。结果记录摄氏温度、来源及新鲜度。传感器故障和过期数据都应与确认有效的读数区分。Linux 节点继续提供回执和审计查询。
4. **先验证恢复再增加能力。** 重试沿用同一逻辑调用，核对持久回执是否对应原样本。丢失回复后，在对账确认前保持结果未明。评审板子重启后保存原样本的位置，以及设备端日志在容量有限时如何避免把重放或记录淘汰误当作新读取。记录不同网络和进程故障下的行为，并在两个移植版本上执行同一组获准和拒绝用例。

## 待决事项与验收证据

| 待决事项 | 首批证据 | 规范用例 |
| --- | --- | --- |
| 入网会话如何绑定身份、设备密钥、域、随机数和时限 | 目标板可配对一次。同名发现消息、过期或已使用的证明均不能建立成员关系。使用测试凭据记录结果和拒绝类型。 | CTS-022 |
| 两端检查什么身份，授权时效如何校验 | 当前授权可取得真实读数。未配对、撤权后和过期重连时，设备拒绝读取。核对驱动调用计数和 Core 审计。恢复普通调用前应重新核验当前权威。 | CTS-009、CTS-023 |
| 如何固定调用绑定并确认数据已经持久化 | 丢失答复后重试，并对 Micro 节点断电重启。确认只有一个逻辑结果且审计有序，证据不足时明确报告结果未明。改变绑定时不得复用回执。 | CTS-014 |
| 两端共享的解码上限和能力行为 | 在两个平台运行同一组用例，覆盖身份声明错误、请求过期、超长报文、传感器故障及重试。记录固件体积、内存峰值和端到端延迟，并附环境和样本数。 | CTS-023、CTS-042、CTS-043 |

首台设备演示需要实物和实际驱动证据。台架测量、合成样例和 CI 分别提供不同证据。完成规定场景之前，规范 CTS 保持 `not_run`。实现 Micro SDK 或设备入网之前，先记录维护者对线上格式、信任模型和权限边界的决策。
