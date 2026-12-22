# Micro 失联与重启 / Micro loss and restart

[客户端 / Client](indicator.py) · [Edge 监听器 / Edge listener](network.py) · [连接状态 / Link state](LINK_STATE.md) · [v3 串口协议 / UART protocol](micro/README.md)

第 106 批将恢复接入 [Edge 来宾](guest.py)。Micro 在两项任务之间重新上电时，Edge 可以在同一进程内重建串口会话。发现重启的那次请求终止。下一次显示必须来自新连接上的新请求，且双端账本均允许继续。

Batch 106 connects recovery to the [Edge guest](guest.py). If Micro restarts between tasks, Edge can negotiate a new serial session within the same process. The request that detects the restart ends. Another display requires a fresh request over a new connection and both ledgers must permit it.

## 顺序 / Sequence

1. Edge 持有一个 `Indicator`。在通过认证的有效 OPEN 返回 READY 前，以及收到有效 COMPARE 后、Edge 领取前，调用 `wire.needs_recovery()`。空闲串口应当静默。发现待收字节或端口异常时，立即禁用旧标签，不消费启动帧。读取 `usable` 本身不进行探测。
2. 放弃本次请求，关闭桌面连接，调用 `link.disconnect(blocked=book.blocked)`。仅当连接状态回到 OFFLINE、串口无未决动作时，监听器才可调用一次 `wire.rebind(link)`。此接口替换原独立模块的无参恢复方法。
3. 保留已核验的专用描述符，以免关闭时丢失启动帧。若描述符已关闭，重新打开并核验端口。收到准确的 `READY MICRO 3` 后，以新随机标签完成 OPEN 和 CAPS，要求零号 PING 返回 BLANK OK。握手限时十秒。失败后关闭端口，不循环重试。部分握手使用的标签同样作废。
4. 握手不发送 SHOW。后续显示仍须重新发现并认证桌面端、验证新任务、经 Core 领取，再以一次性回调在写入前复核权限。只有 ACK、STATE、HEALTH 全部匹配才确认显示。任务提交另需对端接受和本机持久化。

1. Edge owns one `Indicator`. It calls `wire.needs_recovery()` before sending READY for a valid authenticated OPEN and again after a valid COMPARE, before the Edge claim. An idle port should be silent. Pending input or a port error disables the old session without consuming a greeting. Reading `usable` alone performs no probe.
2. Abandon the request, close the desktop channel and call `link.disconnect(blocked=book.blocked)`. Only with the link OFFLINE and no uncertain display may the listener attempt `wire.rebind(link)` once. This replaces the standalone module's unguarded recovery method.
3. Keep the verified private descriptor to avoid losing a queued greeting. If closed, reopen and check port access. Require exactly `READY MICRO 3`, OPEN and CAPS with a fresh random label, then BLANK OK on PING zero. The handshake has a ten-second deadline. Failure closes the port without a retry loop. Even partially negotiated labels are retired.
4. The handshake sends no SHOW. Subsequent display requires fresh discovery and authentication, a new validated request, a Core claim and a one-use permission check immediately before writing. Only matching ACK, STATE and HEALTH confirm display. Task commit also requires peer acceptance and durable local completion.

## 中断点与结果 / Interruption and outcome

| 中断点 / Point | 处理 / Handling |
| --- | --- |
| READY 前 / Before READY | 双端均未领取。恢复后可另行请求。 / Neither side has claimed. A separate request can follow recovery. |
| 已收到 COMPARE，Edge 尚未领取 / After COMPARE, before Edge claim | Edge 可重新握手。Full 已领取，未决卷对须保留检查。 / Edge can rebind. Full has already claimed. Preserve the pending pair for inspection. |
| SHOW 短写、超时或应答不符 / Short write, timeout or mismatched reply | 消耗本次 Edge 序号，记录 `last_uncertain` 并关闭端口。禁止重绑、重发和跳号。 / Consume the Edge ordinal, set `last_uncertain` and close the port. No rebind, replay or skipping ahead. |
| 显示确认后、账本提交前 / Display confirmed, commit pending | 串口确认不能解除账本阻断。 / Serial confirmation cannot lift a ledger block. |

无未决动作时重绑只重置固件计数。例如首次显示已提交，重启后的下一次显示使用 Edge 序号 2、固件计数 1。写前回调拒绝时不发送 SHOW，串口序号不变，[Core 账本](../resident/core.py)独立处理已领取任务。

A clean rebind resets only the firmware counter. If the first display committed, the next display after restart uses Edge ordinal 2 and firmware counter 1. A denied pre-write callback sends no SHOW and leaves the serial ordinal unchanged. The [Core ledger](../resident/core.py) independently governs any claimed task.

专用线路受信任，标签不提供身份认证。客户端不启动设备，未持续监视热插拔。静默故障可能到派发时才暴露。串口标签和计数仅存于当前进程。跨进程恢复依赖持久账本及卷对检查，不能保证分布式恰好一次执行。

The private wire is trusted. Labels provide no authentication. The client does not start devices or monitor hotplug continuously. A silent failure can surface only at dispatch. Labels and counters live in this process. Recovery across processes depends on durable ledgers and paired-volume checks. Distributed exactly-once execution remains unverified.

## 轻量复验 / Lightweight checks

```sh
python -B -W error -m unittest -v distribution.unified.test_indicator.Client distribution.unified.test_link_indicator distribution.unified.test_link_state
```

[串口测试](test_indicator.py)覆盖分段、旧帧、短写和握手失败。[联测](test_link_indicator.py)执行 Edge 监听循环及串口协议，模拟传输、账本和端口。涉及 [CTS-023、CTS-036、CTS-041](../../spec/tests/acceptance.json) 部分负例。真实 TLS、固件、整机启动、实物掉电及正式 CTS 均需另验。

[Serial tests](test_indicator.py) cover fragmentation, stale frames, short writes and failed negotiation. [Joint tests](test_link_indicator.py) exercise the Edge listener and UART protocol with simulated transport, ledger and ports. They cover selected negative paths relevant to [CTS-023, CTS-036 and CTS-041](../../spec/tests/acceptance.json). Live TLS, firmware, guest boots, physical power loss and formal CTS require separate evidence.
