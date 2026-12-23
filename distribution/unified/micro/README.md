# Micro v3 · Capability and health checks / 能力协商与健康核验

[Client / 客户端](../indicator.py) · [Firmware / 固件](session.h) · [Board / 板级实现](indicator.c) · [Tests / 测试](../test_indicator.py) · [Resident v2 / 原 v2](../../resident/micro/README.md)

A Cortex-M3 runs the indicator on a QEMU MPS2 AN385. Edge waits for an exact v3 capability set, a fresh session and an initial BLANK health response before allowing any display request. The earlier v2 client and firmware remain paired in the resident experiment. A v2 greeting fails before Edge sends anything. There is no automatic downgrade.

指示器在 QEMU MPS2 AN385 的 Cortex-M3 上运行。Edge 仅在收到完整的 v3 能力声明、建立新会话并核验初始空白状态后才允许显示。原常驻实验继续使用配套的 v2 客户端及固件。遇到 v2 就绪帧时，Edge 在发送任何指令前终止，不自动降级。

## Reproduce / 复验

Run in a trusted checkout as an ordinary Linux user with Python 3.11+, Clang, LLD and QEMU Arm supporting MPS2 AN385 and AN386. Begin at the repository root. Without those tools the firmware cases skip. No physical device is accessed.

在可信检出目录中使用 Linux 普通账户运行。需要 Python 3.11 及以上版本、Clang、LLD 以及支持 MPS2 AN385 和 AN386 的 QEMU Arm。缺少工具时跳过固件测试。以下命令从仓库根目录执行，不访问实物设备。

```sh
set -eu
out=$(mktemp -d)
bash distribution/unified/micro/build.sh "$out"
sha256sum "$out/indicator.elf"
python3 -B -m unittest -v distribution.unified.test_indicator distribution.unified.test_network
```

The tests start 21 separate Micro instances, verify two updates each and stop cleanly. Other cases reject a v2 guest, run the same v3 ELF on a mismatched Cortex-M4 and check malformed, reordered and repeated frames. A standalone socket pair replaces the guest port in these tests. Integrated network authorization and persistent guest state require separate evidence.

测试依次启动 21 个独立 Micro 实例，各自验证两次显示并正常退出。另行测试 v2 拒绝、同一 v3 固件在错误的 Cortex-M4 型号上拒绝运行，以及异常帧、乱序和重复帧。独立测试使用专用套接字对替代来宾端口。网络授权和来宾状态持久化须另作联验。

## Protocol / 协议

Use printable ASCII with one space between fields and a single LF. Requests are limited to 53 bytes before LF. Edge chooses a fresh 32-digit lowercase hexadecimal session label `id`. Each `n` is eight lowercase hexadecimal digits. The initial value is zero. Each authorized SHOW advances it by one, without wrap. `level` is LOW or NORMAL.

仅使用可打印 ASCII，字段间一个空格，单个 LF 结束。换行前的请求最长 53 字节。Edge 为本轮生成新的 32 位小写十六进制会话标记 `id`。序号 `n` 为 8 位小写十六进制，从零开始。每次获准的 SHOW 增加一，禁止回绕。`level` 限 LOW 或 NORMAL。

| Phase / 阶段 | Edge → Micro | Micro → Edge |
| --- | --- | --- |
| Boot / 启动 | — | `READY MICRO 3` |
| Bind / 绑定 | `OPEN id` | `BOUND id` |
| Capabilities / 能力 | `CAPS id 3` | `CAPS id INDICATOR LOW NORMAL HEALTH` |
| Initial check / 初检 | `PING id 00000000` | `HEALTH id 00000000 BLANK OK` |
| Update / 更新 | `SHOW id n level` | `ACK id n level` |
| Readback / 回读 | `READ id n` | `STATE id n level` |
| Confirm / 复核 | `PING id n` | `HEALTH id n level OK` |
| Finish / 停机 | `STOP id n` | `BYE id n` |

Only repeat the update, readback and confirmation trio. The firmware checks CPU implementer and part, UART control, overrun flags, divisor and the indicator state. A hardware check failure returns FAULT and halts. Invalid requests drain to LF and return DENIED. Edge rechecks permission before every SHOW. A malformed reply, short write or timeout closes the connection. Never retry an uncertain display. The network sees a successful ACK only after all three replies match.

仅重复更新、回读和复核三步。固件检查 CPU 实现厂商和部件号、串口控制、溢出标志、分频值与显示状态。硬件检查失败时回复 FAULT 并停机。无效请求丢弃到换行并返回 DENIED。每次 SHOW 前 Edge 复核权限。异常应答、短写或超时会关闭连接，结果未明时禁止重试。三次应答全部匹配后才向网络层返回成功确认。

## Restart and uncertain output / 重启与未决输出

The [Edge listener](../LINK_STATE.md) checks the idle port before sending network `READY` and after receiving a valid `COMPARE`, before claiming. Unexpected input or a port error retires that session and ends the desktop request. After closing TLS, Edge may attempt [one rebind](../MICRO_RECOVERY.md) if the link is `OFFLINE` and no display is uncertain. The v3 handshake requires a fresh label and `BLANK OK`. It sends no `SHOW`. Another display requires a new authenticated request and grant, with both ledgers permitting it.

[Edge 监听器](../LINK_STATE.md)在发出网络 `READY` 前，以及收到有效 `COMPARE` 后、领取任务前，检查空闲串口。异常输入或端口错误会使旧会话失效，并终止本次桌面请求。关闭 TLS 后，仅当连接处于 `OFFLINE` 且无未决显示时，Edge 才可尝试[一次重绑](../MICRO_RECOVERY.md)。v3 握手要求新标签和 `BLANK OK`，不发送 `SHOW`。下一次显示需要新请求、重新认证和授权，且双端账本均允许继续。

Each Edge boot reserves at most 512 distinct labels, including the first handshake and failed negotiations. At capacity the client refuses another handshake before generating a label or opening the port. A clean rebind resets the firmware counter to zero and preserves the Edge ordinal. For example, after one committed display and a Micro restart, the next display has Edge ordinal 2 and firmware counter 1.

Edge 每次启动最多保留 512 个不同标签，包含首次握手和失败协商。达到上限后，客户端在生成新标签或打开端口前即拒绝再次握手。正常重绑会把固件计数归零，保留 Edge 序号。例如首次显示已提交且 Micro 重启后，下一次显示的 Edge 序号为 2，固件计数为 1。

Immediately after the one-use authorization hook succeeds, Edge polls the UART again without waiting. Pending input or a port error stops `SHOW` and closes the port. Because the hook was consumed, the client conservatively records `last_uncertain` and blocks rebind, replay and skipping ahead. Denial by the hook leaves the ordinal unchanged. Either failure leaves the Core claim blocked. This final poll and the write are separate operations. A silent failure can still surface later.

一次性授权回调通过后，Edge 立即零等待复查串口。发现待收数据或端口异常时，停止发送 `SHOW` 并关闭端口。由于回调已经消耗，客户端保守记录 `last_uncertain`，禁止重绑、重发或跳号。若回调本身拒绝授权，序号保持不变。两种失败均保留 Core 的任务阻断。最后一次轮询和写入分步进行，静默故障仍可能稍后才暴露。

## Idle behavior and limits / 空闲行为与边界

UART0 uses [RX IRQ0](https://github.com/qemu/qemu/blob/master/hw/arm/mps2.c) to wake a waiting core. With PRIMASK set, the loop clears stale pending flags, rechecks RX and executes WFI only when idle. It consumes the received byte outside an interrupt handler. There is no session idle expiry. The next command rechecks [UART registers](https://github.com/qemu/qemu/blob/master/hw/char/cmsdk-apb-uart.c) and [CPU identity](https://github.com/qemu/qemu/blob/master/target/arm/tcg/cpu-v7m.c).

UART0 通过接收中断 IRQ0 唤醒内核。保持 PRIMASK 置位，清除旧的挂起标志后复查接收状态，仅在空闲时执行 WFI。收到的字节由主循环直接处理。会话没有空闲到期时间，下一条命令重新检查串口寄存器和 CPU 型号。

On 2026-12-21 from 02:34:26 to 02:34:42 UTC, two local QEMU processes completed a display before and after the same 15-second idle window. Their Linux process CPU time deltas were 15.01 s polling and 0.00 s waiting, measured at 10 ms resolution. Sampling cannot establish zero work or board energy use. A separate 21-boot run completed 1,040 updates in 122.444 s. Both checks are short experiments. An eight-hour claim requires a timed run.

2026-12-21 02:34:26 至 02:34:42 UTC，两台本地 QEMU 在同一段 15 秒空闲窗口前后均完成一次显示。按 10 毫秒分辨率测得，轮询进程消耗 15.01 秒 CPU 时间，等待中断进程测得 0.00 秒。这个采样无法证明零开销或实机能耗。另一次 21 轮启动实验在 122.444 秒内完成 1,040 次更新。二者都是短测，八小时结论须有实际计时记录。

The private wire is trusted. Labels and health replies provide no cryptographic authentication. Boot resets the RAM state and serial counter. Only the Edge ledger tracks progress across boots. No physical indicator or independent Micro credential is involved.

本实验信任专用线路，会话标记与健康回复不提供密码学认证。启动会重置内存状态和串口序号。跨启动任务进度由 Edge 账本负责。实验不涉及真实指示器或独立 Micro 凭据。
