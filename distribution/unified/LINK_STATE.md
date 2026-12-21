# Edge 断线与重新授权 / Edge disconnection and renewed authorization

第 105 批的[状态机](link_state.py)仅保护 Edge 的 `memory.indicate` 派发。这里交付独立模块和离线测试。主进程后续须把模块加入 Edge 构建清单，并接入[统一监听器](network.py)和[常驻请求处理](../resident/network.py)。Full 沿用每项任务单独建连的方式。Micro 沿用[写入前复核](indicator.py)和独立串口序号。没有新增网络报文。

The batch 105 [state machine](link_state.py) gates Edge dispatch of `memory.indicate`. This isolated delivery covers the module and offline tests. Integration still requires the Edge build manifest, the [unified listener](network.py) and the [resident request handler](../resident/network.py). Full keeps a separate connection for each task. Micro retains its [pre-write check](indicator.py) and boot-local UART sequence. The wire format stays unchanged.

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

## 接入步骤 / Integration

1. 每个 Edge 监听事件循环持有一个 `EdgeLink(completed=ledger.completed, blocked=ledger.blocked)`，数据取自已恢复的[账本](../resident/core.py)。监听器串行报告断线和撤销，禁止并发派发。不要为重试重建对象。
2. 核验在线候选后调用 `attempt = link.discover()`。只在 `Trust.server(raw, "desktop")` 验证双向 TLS、证书固定和角色成功后调用 `link.authenticate(attempt, channel)`。使用实际套接字对象，禁用客户端提供的标识。通告到期后需重新发现候选，已认证任务仍按原协议检查连接和权限。
3. 保留 `OPEN`、`COMPARE`、预算和授权检查。在 `ledger.execute` 内调用下方写前接口。传入全局比较序号 `n`，串口仍用本次启动内的 `wire`。可信适配器在两次检查中都必须核验当前连接、有效授权和撤销状态，严格返回 `True`。拒绝或异常时终止，禁止缓存肯定结论。
4. 仅在指示器确认、对端接受、账本持久提交且 `ledger.execute` 正常返回后调用 `link.commit(channel, ledger.completed)`，然后按原协议发送提交确认。无论成功或失败，在清理路径调用 `link.disconnect(blocked=ledger.blocked)` 并关闭连接。即使领取失败发生在回调前，账本阻断也会传递。只有领取前的断线或正常完成才可用新握手、新授权继续。
5. 本机收到终止性撤销时调用 `link.revoke()`，由可信层同步撤销、断开会话。单项比较权限变动仍由身份与账本处理。独立的认证 `STOP` 生命周期路径不得因比较阻断而绕过身份验证或被误当作比较。

1. Keep one `EdgeLink(completed=ledger.completed, blocked=ledger.blocked)` per Edge listener using the restored [ledger](../resident/core.py). Serialize loss and revocation events on that loop. Never recreate the object to retry.
2. After admitting a live candidate call `attempt = link.discover()`. Only after `Trust.server(raw, "desktop")` verifies mutual TLS, the peer pin and role, call `link.authenticate(attempt, channel)` with the actual socket object. Reject client-supplied identifiers. Expired candidates require rediscovery. An authenticated task retains the protocol's session and grant checks.
3. Keep the `OPEN`, `COMPARE`, budget and authorization checks. Use the pre-write interface below inside `ledger.execute`. Pass the global comparison number `n` and retain the boot-local UART sequence `wire`. The trusted adapter must check current session, authority and revocation twice, returning exactly `True` each time. Abort on denial or exception. Never cache a positive decision.
4. Call `link.commit(channel, ledger.completed)` only after the indicator acknowledgment, peer acceptance, durable commit and successful return of `ledger.execute`. Then send the existing commit acknowledgment. In cleanup always call `link.disconnect(blocked=ledger.blocked)` and close the connection. This propagates a failed claim even before the callback starts. Only a pre-claim loss or normal completion allows a new handshake and authorization.
5. For terminal local revocation call `link.revoke()` and have the trust layer revoke and close the session. Identity and ledger still govern individual comparisons. Keep authenticated lifecycle `STOP` separate from the comparison gate, including during a block.

```python
# Inside an active Edge Core claim / Edge 已领取任务
def live_check():
    return trust.allowed("desktop") and ledger.authorized()

check = link.authorize(channel, n, live_check)
ack = indicator.show(wire, status, before_write=check)
```

此回调使用现有双端授权检查。若另有策略或会话时限，适配器须同步复核。状态机只识别本机已知事件和关闭的描述符，无法即时知道远端掉线或离线撤权。它不存储凭据、排队任务或重发报文。跨重启安全依赖持久账本及配对卷核验。没有分布式恰好一次保证。

This callback uses the existing peer and ledger checks. The adapter must also enforce any additional policy or session deadlines. The state machine observes local events and closed descriptors. It cannot instantly detect a remote disconnect or offline revocation. It stores no credentials, queues no tasks and never retransmits. Restart safety depends on durable ledger and paired-volume verification. Distributed exactly-once delivery remains outside scope.

## Micro 重连 / Micro reconnection

第 106 批接口接入时，Micro 失联也须先调用 `link.disconnect(blocked=ledger.blocked)`，丢弃当前回调并关闭桌面连接，再在写操作之外执行 `indicator.disconnect()` 和显式 `indicator.recover()`。仅重绑串口无法通知连接状态机。重绑成功后仍需新的桌面连接与授权，且仅在账本和状态机均未阻断时才允许下一次领取。保留 Edge 本次启动累计的 `wire` 序号，固件会话的局部序号由指示器重置。若 `last_uncertain` 有值，保留现场核验，不因指示器重新可用而重发或跳号。

When integrating batch 106, report a lost Micro connection through `link.disconnect(blocked=ledger.blocked)` first. Discard the hook and close the desktop connection before calling `indicator.disconnect()` and explicitly invoking `indicator.recover()` outside any write. A UART rebind alone cannot notify the link state machine. A new claim still needs a fresh desktop connection and grant, with both ledger and link unblocked. Keep the Edge boot-local `wire` sequence. The indicator resets the firmware session counter. Preserve any `last_uncertain` for inspection. Never resend or skip an ordinal just because the indicator is usable again.

## 验证 / Verification

```sh
python -B -W error -m unittest -v distribution.unified.test_link_state distribution.unified.test_link_indicator
```

[测试](test_link_state.py)使用内存对象覆盖中断、迟到握手、旧回调、撤销、序号回退和预算耗尽。[联测](test_link_indicator.py)使用真实 Python 指示器逻辑和模拟串口检查重绑、旧回调、写前撤销及确认丢失。整机接入时需重复验证。对应 [CTS-012、CTS-022、CTS-023](../../spec/tests/acceptance.json) 的部分负例。未验证真实 TLS、整机、实物设备或正式 CTS。

[Tests](test_link_state.py) use in-memory objects for interruptions, late handshakes, stale callbacks, revocation, sequence rollback and budget exhaustion. [Joint tests](test_link_indicator.py) exercise the Python indicator with a simulated port for rebinds, old hooks, pre-write revocation and lost acknowledgments. Repeat these checks after system integration. These cases cover selected negative paths relevant to [CTS-012, CTS-022 and CTS-023](../../spec/tests/acceptance.json). Live TLS, guest boots, physical devices and formal CTS remain unverified here.
