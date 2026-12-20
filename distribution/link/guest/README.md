# Full and Edge Linux guests / Full 与 Edge Linux 来宾

Each boot runs one read-only lab transaction. The Full client uses x86_64 q35,
`paos.role=full` and `ttyS0`. The Edge server uses AArch64 virt, `paos.role=edge`,
`ttyAMA0` and a second PL011 for Micro. The roles share [init.c](init.c).
An absent, duplicate, mismatched or unknown `paos.*` option blocks the worker.
Only Full accepts the negative test flag `paos.bad=1`.

每次启动只执行一次只读实验。Full 客户端使用 x86_64 q35、`paos.role=full` 和
`ttyS0`。Edge 服务端使用 AArch64 virt、`paos.role=edge`、`ttyAMA0`，并通过第二个
PL011 连接 Micro。两种规格共用 [init.c](init.c)。角色参数缺失、重复、与架构不符，
或出现未知 `paos.*` 参数时，工作进程停止。仅 Full 接受反例开关 `paos.bad=1`。

## Boot and trust / 启动与信任边界

PID 1 mounts devtmpfs and procfs. The worker configures `eth0` on an isolated
/24 without a gateway. Edge prepares permissions on `/dev/ttyAMA1` without
opening it. The worker drops supplementary groups, switches to UID/GID 65534
and sets no-new-privileges before opening the TCP connection or loading TLS
credentials. [The image builder](../bundle.py) supplies the worker's private
`/identity` directory (0700) and role files (0600). Certificate checks rely on
the guest clock. The worker needs a working RTC.

PID 1 挂载 devtmpfs 和 procfs。工作进程在无网关的隔离 /24 网段配置 `eth0`。
Edge 仅预设 `/dev/ttyAMA1` 的权限，暂不打开串口。工作进程清空附加组，切换到
UID/GID 65534 并禁止提权，随后建立 TCP 连接、加载 TLS 凭据。
[镜像构建器](../bundle.py) 为工作进程提供私有 `/identity` 目录（0700）和本角色
文件（0600）。证书时效校验依赖来宾时钟，须启用正常工作的 RTC。

1. Full (`10.85.0.1`) connects once to Edge (`10.85.0.2:8585`). After mutual TLS,
   Edge sends `READY 1` inside the channel. Full waits for this confirmation
   before sending any command.
2. Edge accepts only `READ 1 LUX`. It then opens the raw 115200-baud UART and
   emits `EDGE UART` so [the relay](../relay.py) can start Micro. On exact
   `MICRO READY lux.read lamp.set`, Edge sends `POLL 1`. Only `LUX 1 12` yields
   the fixture response `RESULT 1 LUX 12`. Both guests must report this result.
3. The negative request `SET 1 ON` yields `DENY` before any UART open.
   An obsolete Full certificate yields `EDGE PEER REJECT` and `FULL TLS REJECT`.
   Neither case starts Micro. The Micro UART is a trusted lab connection
   outside the TLS tunnel. The fixed value tests the protocol, with no
   real sensor measurement or actuator change.

1. Full（`10.85.0.1`）仅连接一次 Edge（`10.85.0.2:8585`）。双向 TLS 验证通过后，
   Edge 在加密通道中发送 `READY 1`。Full 收到确认后才发送命令。
2. Edge 仅接受 `READ 1 LUX`。确认授权后才以 115200 波特率打开原始模式串口，
   输出 `EDGE UART`，通知[联验程序](../relay.py)启动 Micro。收到完整匹配的
   `MICRO READY lux.read lamp.set` 后，Edge 发送 `POLL 1`。只有 `LUX 1 12`
   可生成预设响应 `RESULT 1 LUX 12`。两个来宾都须报告该结果。
3. 越权命令 `SET 1 ON` 在打开串口前即收到 `DENY`。旧 Full 证书触发
   `EDGE PEER REJECT` 和 `FULL TLS REJECT`。两种反例均不启动 Micro。
   Micro 串口属于 TLS 隧道之外的可信实验连接。固定读数只用于协议验证，
   实验不涉及真实传感器测量或执行器变更。

Edge waits up to 180 s for one connection. The TLS handshake and each TLS
frame have separate 30 s limits. Each UART input line has a 60 s bound, so
Full may time out earlier. A 300 s alarm bounds the worker. PID 1 waits after
the terminal marker for the relay to stop the VM. No automatic retry occurs.

Edge 最多等待 180 秒接受一次连接。TLS 握手及每个 TLS 帧各限时 30 秒。
每行串口输入限时 60 秒，Full 可能先超时。工作进程总时限 300 秒。
PID 1 输出终态标记后等待联验程序停止虚拟机。全程不自动重试。

## Linux checks / Linux 检查

```sh
python3 -B -m unittest -v distribution.link.guest.test_guest distribution.link.tls.test_tls
```

The guest tests substitute the channel and use pseudo-terminals. The TLS
suite uses local sockets and temporary identities. Run the separate
[boot workflow](../ci.sh) for end-to-end evidence.

来宾测试使用通道替身和伪终端，TLS 测试使用本地套接字和临时身份。
端到端验证另见[启动联验流程](../ci.sh)。
