# Full and Edge transport / Full 与 Edge 通信

The desktop and headless Edge use the [resident transaction protocol](../resident/NETWORK.md) on an isolated LAN. The unified path adds a pair of readings for [local reports](reports.py), a bounded Edge health check and recovery of discovery after a single peer reboots. The desktop has the `desktop` role. Edge requires no graphical session.

桌面端和无屏 Edge 在隔离局域网上沿用[常驻事务协议](../resident/NETWORK.md)。统一版本向[本地报告](reports.py)提供同一次比较的双端读数，增加次数受限的 Edge 本机健康检查，并支持单端重启后重新发现。桌面端使用 `desktop` 角色。Edge 无需图形会话。

## Discovery and admission / 发现与准入

Each guest periodically advertises its fixed service. The receive counter filters duplicates during a four-second candidate lease. On expiry this profile forgets only the opposite role’s received counter. A rebooted peer can begin again at sequence 1. The local transmit counter continues. A delayed or forged beacon can introduce a candidate. It cannot establish pairing, grant a comparison or trigger the indicator.

每台来宾定期通告固定服务。四秒候选有效期内用接收序号去重。过期后，本规格只清除对端角色的接收序号。重启的对端可从序号 1 重新开始，本端发送序号仍继续递增。迟到或伪造的通告可能引入候选，但不能建立配对、授予比较权限或触发指示器。

Every request opens a fresh, pinned, mutually authenticated TLS 1.3 channel. Both peers check the expected role and enrollment. A comparison also requires matching task numbers, admission and budget at both endpoints. Edge rechecks authorization at the Micro write boundary. The fixed lifecycle stop operation requires the authenticated desktop even when comparison access was revoked. A failed or ambiguous task is never retried automatically.

每次请求均新建双向认证且固定对端证书的 TLS 1.3 连接。双方核对角色和登记信息。执行比较还需要任务序号一致、双端准入和预算充足。Edge 在向 Micro 写入前再次检查授权。撤销比较权限后，固定的生命周期停止操作仍须桌面端通过认证。失败或结果未明的任务不会自动重试。

## Interrupted comparisons / 比较中断

The [listener](network.py) keeps one [EdgeLink](LINK_STATE.md) per boot. Closing a connection invalidates its admission and one-use write hook. Each new connection requires a live discovery candidate and fresh TLS. Between `COMPARE` and `RESULT`, Edge rejects observable disconnects, socket errors and premature input, including data buffered in TLS. It checks peer admission and Core permission when issuing the hook, when consuming it and before sending the result.

[监听器](network.py)在每次启动期间共用一个 [EdgeLink](LINK_STATE.md)。连接关闭时，该连接的准入和一次性写前回调随之失效。新连接须核验有效的发现候选并重新完成 TLS 握手。从 `COMPARE` 到 `RESULT`，Edge 拒绝已能检测到的断线、套接字异常及提前输入，包括 TLS 缓冲数据。签发和执行回调时，以及发送结果前，均复核对端准入与 Core 授权。

| Micro loss detected / 发现 Micro 失联的时点 | Outcome / 处理 |
|---|---|
| Before `READY` / 发出 `READY` 前 | Neither ledger has claimed. After recovery the user can start a new request. / 双端均未领取，恢复后用户可另行请求。 |
| After `COMPARE`, before Edge claims / 已收到 `COMPARE`，Edge 尚未领取 | Full has claimed and stays blocked on failure. Preserve the volume pair for inspection even if Edge rebinds. / Full 已领取，失败后保持阻断。即使 Edge 重绑成功，也须保留卷对核验。 |
| During an Edge claim / Edge 已领取 | An interrupted claim blocks further dispatch. Local health sampling can continue during desktop absence. / 领取后中断会阻断后续派发。桌面端离线时仍可继续本机健康采样。 |

For either pre-claim probe, [Micro recovery](MICRO_RECOVERY.md) first discards the request and closes TLS. Rebinding requires an offline, unblocked link and no uncertain display. The handshake sends no `SHOW`. Each Edge boot allows 512 distinct labels including initial and failed negotiations. A final UART poll follows authorization. Neither socket nor UART polling can rule out a failure between the last check and the write.

若 Edge 领取前的任一次探测发现失联，[Micro 恢复流程](MICRO_RECOVERY.md)先放弃该请求并关闭 TLS。重绑要求连接已离线、派发未阻断且没有未决显示。握手不发送 `SHOW`。Edge 每次启动最多分配 512 个不同标签，包含初次握手和失败协商。授权通过后还会最后轮询一次串口。套接字和串口轮询均无法排除最后一次检查与写入之间发生故障。

## Report contract / 报告接口

`Desktop(device, book).run(decide)` returns the winner computed from the original available KiB. Both samples come from the same authenticated operation. Only after Edge acknowledges its commit and the desktop ledger finishes does the caller receive the following fields. Starting another attempt clears both fields, including on denial.

`Desktop(device, book).run(decide)` 返回按原始可用内存 KiB 计算的胜者。两份采样来自同一次认证操作。只有收到 Edge 的提交确认且桌面账本完成提交后，调用者才能读取下列字段。下一次尝试开始时清空两个字段，即使该次请求被拒绝也不会沿用旧值。

| Field / 字段 | Value / 含义 |
|---|---|
| `samples` | Available MiB rounded down as `(desktop, edge)`. Equal display numbers can have different KiB values. / 按桌面、Edge 顺序向下取整的可用 MiB。显示值相同仍可能有不同的 KiB 数。 |
| `low` | Two booleans in the same order. Each uses `5 × available < total` before rounding. Exactly 20% is normal. / 同序的两个布尔值。按取整前的数值检查可用量是否低于总量的五分之一，恰好 20% 属正常。 |

## Edge without Full / Full 断联期间的 Edge

`serve(device, book, wire)` listens until an authenticated stop. It retains the existing ready, completion and stop records. Additional local diagnostic lines carry only categories and counters.

`serve(device, book, wire)` 持续监听，直至收到通过认证的停止指令。沿用已有的就绪、完成和停止记录。新增的本地诊断行仅包含类别和计数。

| Local record / 本地记录 | Observation / 可证明的观察 |
|---|---|
| `UNIFIED PEER FOUND` | A desktop candidate appeared. / 发现桌面候选。 |
| `UNIFIED PEER PAIRED` | In this candidate period Edge committed its first authenticated comparison and sent its acknowledgment. The desktop still checks its own commit. / 本次候选在线期间，Edge 首次完成认证比较、提交并发送确认。桌面端仍须核实本端提交。 |
| `UNIFIED EDGE HEALTH n NORMAL`, `LOW` or `UNAVAILABLE` | Local memory category or failed reading. A failed reading does not count as successful health evidence. / 本机内存状态或读取失败。读取失败不计为健康检查成功。 |

With no desktop candidate at startup, the first check is due after four seconds. When a candidate expires, a check is due immediately. The interval doubles from five seconds to a maximum of 30 minutes during a continuous absence. Each boot permits at most 32 local checks and logs at most 32 candidate periods. These checks do not request inference, consume comparison credits, transmit samples, operate the UART or replay a previous command. Discovery advertisements continue. Certificate expiry still blocks new connections.

启动后若未发现桌面端，四秒后进行第一次检查。已发现的候选过期时立即检查。持续失联期间，检查间隔从五秒开始翻倍，最长 30 分钟。每次启动最多检查 32 次，并记录最多 32 个候选在线时段。健康检查不请求推理、不扣比较额度、不外发样本、不操作串口，也不重放旧命令。服务发现通告继续发送。证书过期后新连接仍会被拒绝。

## Verification / 验证

Run from the checkout on unprivileged Linux with Python 3.11+ and OpenSSL 3. Tests use actual TLS over private socket pairs, synthetic discovery and memory samples, a test ledger and a simulated indicator. An injected clock exercises the eight-hour counter case. Elapsed endurance, guest boot, real boards and formal CTS each require separate evidence.

在 Linux 普通账户下使用 Python 3.11 以上版本与 OpenSSL 3，从仓库根目录运行。测试通过私有套接字对完成真实 TLS 握手，使用合成通告和内存读数、测试账本与模拟指示器。八小时计数场景使用模拟时钟。实际时长耐久性、来宾启动、真实板卡和正式 CTS 均须另行取证。

```sh
python3 -B -W error -m unittest -v distribution.unified.test_network distribution.resident.test_network
```
