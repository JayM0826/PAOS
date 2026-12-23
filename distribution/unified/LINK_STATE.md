# Edge 断线与重新授权 / Edge disconnection and renewed authorization

[统一监听器](network.py)为每次 Edge 启动创建一个[状态机](link_state.py)，保护 `memory.indicate` 派发。Full 每次比较单独建连，沿用[常驻协议](../resident/NETWORK.md)。[离线健康检查](NETWORK.md)只在本机采样，不申请比较额度、不调用推理，也不操作 Micro。

The [unified listener](network.py) creates one [gate](link_state.py) per Edge boot for `memory.indicate`. Full opens a separate connection for each comparison using the [resident protocol](../resident/NETWORK.md). [Offline health checks](NETWORK.md) sample locally without spending comparison credit, requesting inference or operating Micro.

## 状态 / States

| State | 进入条件和限制 | Entry and limits |
|---|---|---|
| `OFFLINE` | 账本正常且有余额，等待新候选。 | A healthy ledger with credit can wait for a fresh candidate. |
| `DISCOVERED` | 当前候选仅可尝试一次握手。 | The candidate gets one handshake attempt. |
| `AUTHENTICATING` | 独占当前握手尝试，检查返回时再次核对连接是否已失效。 | Reserve this attempt and recheck its validity on return. |
| `AUTHENTICATED` | 可信传输层已验证当前桌面连接，仍需本次任务授权。 | The trusted transport verified this desktop connection. The task still needs its own grant. |
| `CHECKING` | 首次授权或写前复核中，禁止重入派发。 | Initial authorization or final check in progress. Reentrant dispatch is denied. |
| `AUTHORIZED` | 仅对当前连接、下一账本序号签发一次写前回调。 | One pre-write hook for this connection and the next ledger number. |
| `DISPATCHED` | 已消费回调，等待持久提交。此时可能尚未写出。 | The hook has been consumed. The write may still be pending. Await durable commit. |
| `BLOCKED` | 账本阻断、余额用尽、复核拒绝或任务结果未明。禁止重试。 | Ledger blocked, credit exhausted, check failed or outcome uncertain. No retry. |
| `REVOKED` | 本实例永久拒绝派发。 | Dispatch is permanently disabled for this instance. |

## 连接与输出 / Connection and output

1. Edge 从[持久账本](../resident/core.py)恢复已完成序号和阻断状态。每条新连接都重新核对来源、有效通告与准入。只有 [Trust.server](../fabric/trust.py) 验证双向 TLS、角色及固定证书后，状态机才接收该套接字对象。通告过期后须重新发现，已认证任务仍按原协议复核会话和权限。
2. Edge 核对 `OPEN`、`COMPARE`、权限、预算与序号。领取后先检查授权并采样，再由 `link.authorize` 针对本连接与账本下一序号签发一次性写前回调。`Indicator.show` 在写入前调用它。签发、执行回调及返回结果前都检查当前对端准入、Core 授权与连接状态。确认消费过回调且回执正确才发送 `RESULT`。
3. 收到 `ACCEPT` 且账本持久提交后，才推进状态机并发送 `COMMITTED`。每次尝试结束都关闭连接并清除权限，保留账本阻断。已领取任务中断或结果未明时拒绝重试。最后确认丢失可能使 Edge 领先一条记录，Full 仍阻断。单独的 `STOP` 即使在比较阻断时也必须重新认证。

1. Edge restores the completed count and block from the [durable ledger](../resident/core.py). Every new connection requires a source check, live discovery candidate and peer admission. The gate binds the actual socket only after [Trust.server](../fabric/trust.py) verifies mutual TLS, role and pin. Expired candidates require rediscovery. Active authenticated tasks keep the protocol's session and permission checks.
2. Edge checks `OPEN`, `COMPARE`, access, budget and sequence. Inside a claim it checks authority and samples. Then `link.authorize` issues a single-use hook for the current channel and next ledger number. `Indicator.show` invokes it before writing. Issuance, hook execution and result delivery all check peer admission, Core authorization and channel state. Sending `RESULT` requires a consumed hook and a matching acknowledgment.
3. Only after `ACCEPT` and durable ledger completion does Edge advance the gate and send `COMMITTED`. Each attempt closes the channel and clears authority, retaining any ledger block. Interrupted claims and uncertain outcomes cannot be retried. Losing the last acknowledgment may leave Edge one receipt ahead with Full still blocked. A separate `STOP` requires fresh authentication even when comparisons are blocked.

在 `COMPARE` 与 `RESULT` 之间，对端须保持静默。监听器检查套接字可读或异常事件及 TLS 缓冲数据，拒绝可观察到的断线或提前到达的消息。轮询无法即时发现远端失联、离线撤权或最后检查与写入间的变化。跨重启依赖配对卷和账本核验，不能保证分布式恰好一次。

The peer must wait between `COMPARE` and `RESULT`. Socket readability, exceptional conditions and buffered TLS input detect observable loss or premature messages. Polling cannot instantly detect remote loss, offline revocation or changes between the final check and write. Restart safety depends on paired volumes and ledger verification. Distributed exactly-once delivery remains outside scope.

## Micro 重连 / Micro reconnection

[指示器](indicator.py)在发送 `READY` 前和收到有效 `COMPARE` 后、Edge 领取前各执行一次 `needs_recovery()`。检测到失联就终止本次请求。桌面连接关闭且授权清除后，监听器才调用一次 `rebind(link)`。它要求状态为 `OFFLINE` 且无未决序号，保留已核验的私有端口以接收排队的启动帧，仅在端口已关闭时重新打开。重绑重置固件会话计数，保留 Edge 本次启动累计序号和全局账本序号，不发送显示命令。

The [indicator](indicator.py) checks `needs_recovery()` before `READY` and again after a valid `COMPARE`, before the Edge claim. A detected loss ends that request. Only after closing the desktop channel and retiring its authority does the listener call `rebind(link)` once. It requires `OFFLINE` and no uncertain ordinal. It retains the verified private port for a queued boot greeting, reopening only a closed port. Rebinding resets the firmware session counter, preserves the Edge boot ordinal and global ledger number, and sends no display command.

若在 `READY` 前发现异常，双方均未领取，下一次操作仍须用户发起新请求并重新认证授权。若已收到 `COMPARE`，Full 已领取并在失败后保持阻断，即使 Edge 尚未领取。重绑不恢复旧请求，也不自动发起新请求。

Before `READY`, neither peer has claimed. Any subsequent operation requires a new user request, authentication and grant. By `COMPARE`, Full has claimed and stays blocked on failure even if Edge has yet to claim. Rebinding neither resumes the old request nor starts a new one.

## 验证 / Verification

```sh
python3 -B -W error -m unittest -v distribution.unified.test_network distribution.unified.test_link_state distribution.unified.test_link_indicator
```

[传输测试](test_network.py)在 Linux 私有套接字对上使用真实双向 TLS，模拟发现、账本、采样和串口。[状态测试](test_link_state.py)覆盖迟到握手、重入、撤销和耗尽。[联测](test_link_indicator.py)使用模拟端口检查重绑、旧回调和确认丢失。仅覆盖 [CTS-012、CTS-022、CTS-023](../../spec/tests/acceptance.json) 相关部分负例。整机、实物设备和正式 CTS 需独立取证。

[Transport tests](test_network.py) use real mutual TLS on private Linux socket pairs with simulated discovery, ledger, samples and UART. [State tests](test_link_state.py) cover late handshakes, reentry, revocation and exhaustion. [Joint tests](test_link_indicator.py) exercise rebind, stale hooks and lost acknowledgments over simulated ports. These cover selected negative paths related to [CTS-012, CTS-022 and CTS-023](../../spec/tests/acceptance.json). Guest boots, physical devices and formal CTS require separate evidence.
