# Micro 失联与重新上电 / Micro loss and power-cycle recovery

[客户端 / Client](indicator.py) · [v3 串口协议 / UART protocol](micro/README.md) · [模拟测试 / Tests](test_indicator.py)

第 106 批为 Edge 增加显式恢复接口。它支持在同一 Edge 进程中替换已失联的 Micro 会话。串口仍使用原有 v3 协议。恢复不会让上次的显示动作再次执行。

Batch 106 adds explicit recovery of a lost Micro session within one Edge process. The wire still uses v3. Recovery never sends a previous display action.

## 生命周期 / Lifecycle

1. 由 Edge 会话管理器持有一个 `Indicator`。首次进入时打开私有端口，标记串口就绪，完成握手。`usable` 仅反映最近一次操作留下的状态，不进行读写，也不检测物理连通性。
2. 确认失联后，生命周期管理器在操作之间调用 `wire.disconnect()`。它关闭旧描述符，作废旧标签，不发送 STOP。显示过程发生通信故障时，客户端直接作废会话。若操作仍在进行，显式断开或恢复会报忙。
3. 当新的 Micro 已启动且可通过专用端口读取其就绪帧时，调用一次 `wire.recover()`。它重新验证端口权限，等待 `READY MICRO 3`，用新随机标签完成 OPEN 和 CAPS，并核验零号 PING 返回 BLANK OK。只有全部匹配后才恢复可用。失败时保持断开，每次新尝试都需要显式调用。已使用或部分握手用过的标签不得复用。
4. 仅在新请求获批后调用 `wire.show(seq, level, before_write=check)`。写入前再次核查授权。上下文退出后不能重新进入或恢复。

1. Keep one `Indicator` under the Edge session manager. Initial entry opens the private port, announces UART readiness once and negotiates the session. Reading `usable` performs no I/O. It reflects the last known state and cannot detect a physical disconnection.
2. On confirmed loss, call `wire.disconnect()` between operations. It closes the old descriptor and invalidates the label without sending STOP. Communication errors during display invalidate the session directly. Disconnect and recovery reject calls while an operation is in progress.
3. Once a newly booted Micro can supply its greeting on the private port, call `wire.recover()` once. It rechecks port access, waits for `READY MICRO 3`, performs OPEN and CAPS with a fresh random label and requires BLANK OK on PING zero. Only a complete match restores availability. A failed attempt leaves the port closed until another explicit call. Even partially negotiated labels are retired.
4. Only a newly approved request may call `wire.show(seq, level, before_write=check)`. The client rechecks authority immediately before writing. A closed context cannot be reentered or recovered.

## 序号与未决动作 / Ordinals and uncertain actions

| 状态 / Event | Edge 请求序号 / Edge ordinal | 固件计数 / Firmware counter |
| --- | --- | --- |
| 第一次确认完成 / First confirmed display | 1 | 1 |
| 第二次显示确认丢失 / Lost ACK | 2 已消耗，结果未明 / 2 consumed, outcome unknown | 可能已到 2 / May have reached 2 |
| 重新上电并握手 / Recover after power cycle | 未决记录保留 / Uncertainty retained | 0 |
| 仅在账本允许时派发独立新请求 / Independent request only if the ledger permits | 3 | 1 |

客户端拒绝已使用的 Edge 序号。短写、超时、答复不匹配或缺失时，保守地消耗当前序号，`last_uncertain` 记录最近一次未决序号。重连不会抹去该值。授权回调在写入前拒绝时没有发送 SHOW，计数保持不变。客户端只有在 ACK、STATE、HEALTH 全部匹配后才以 Edge 请求序号返回成功。

The client rejects consumed Edge ordinals. A short write, timeout, mismatched response or missing reply conservatively consumes the current ordinal. The read-only `last_uncertain` property retains the most recent uncertain ordinal across reconnects. A permission denial from the pre-write check sends no SHOW and leaves the counter unchanged. The client returns the Edge ordinal only after matching ACK, STATE and HEALTH.

## 接入和边界 / Integration and limits

[Edge 入口](guest.py)持有 `wire`，[请求处理器](../resident/network.py)在领取任务前检查 `usable`。显式恢复应由持有者在新任务准入之前调用。当前接口不自动监测热插拔，也不启动或重启设备。不得把恢复塞进上次失败操作的重试逻辑。握手不会清除 [Core 账本](../resident/core.py) 的阻断状态。存在未决任务时仍须按账本规则处理，不能简单更换序号绕过阻断。

The [Edge entry point](guest.py) owns `wire`. The [request handler](../resident/network.py) checks `usable` before claiming work. The owner should invoke explicit recovery before admitting new work. This API neither monitors hotplug nor starts or restarts a device. Never use recovery to retry a failed operation. The handshake cannot unblock the [Core ledger](../resident/core.py). Resolve pending work under ledger policy. Assigning a new ordinal cannot authorize a retry.

标签和序号只在该对象存活期间保留。专用线路受信任，标签不提供身份认证。串口恢复不能证明跨进程持久性、意外掉电恢复或全局恰好执行一次。

Labels and counters live only for this object's lifetime. The wire is trusted and labels provide no authentication. Port recovery does not establish process-independent persistence, unexpected power-loss recovery or global exactly-once execution.

## 轻量复验 / Lightweight checks

```sh
python -B -m unittest -v distribution.unified.test_indicator.Client
```

测试使用模拟端口和分段字节流，不编译固件，不运行虚拟机。v2 横幅逐字节到达时，客户端在版本号处拒绝，不读取余下的 LF。测试端只接受这一个换行字节。固件和实机验证另行进行。

The tests use simulated ports and fragmented byte streams without compiling firmware or starting a VM. For a one-byte-at-a-time v2 banner the client rejects the version digit before reading the remaining LF. Only the test tap may consume that one newline. Firmware and physical checks are separate.
