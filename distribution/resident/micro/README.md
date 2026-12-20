# Resident Micro · 常驻 Micro

[Edge client / Edge 客户端](../indicator.py) · [Firmware / 固件](session.h) · [Checks / 验证](../test_indicator.py) · [Original board support / 原板级支持](../../indicator/README.md)

A QEMU MPS2 AN385 Cortex-M3 holds one simulated indicator in RAM. Edge can change it repeatedly during one boot. The level describes Edge memory pressure. It does not select a model or authorize resource use. The [single-operation demo](../../indicator/session.h) remains unchanged. Both builds use the same vectors, UART0 and linker script.

QEMU MPS2 AN385 上的 Cortex-M3 在内存里维护一个模拟指示器。Edge 可以在一次启动内反复更新状态，表示 Edge 的内存压力。该状态不负责选择模型或授权使用资源。原单次演示保持不变，两个构建共用中断向量表、UART0 和链接脚本。

## Reproduce / 复验

Use an ordinary Linux account, Python 3, Clang, LLD and QEMU with the Arm system emulator. Start at the repository root. Build into a fresh directory. For the tests, confirm both firmware cases actually run. They skip if the Linux tools are unavailable.

使用普通 Linux 账户，准备 Python 3、Clang、LLD 及 QEMU Arm 系统仿真器。从仓库根目录开始，把固件构建到新的空目录。确认两项固件测试实际执行，缺少 Linux 工具时会跳过。

```sh
set -eu
out=$(mktemp -d)
bash distribution/resident/micro/build.sh "$out"
sha256sum "$out/indicator.elf"
python3 -B -m unittest -v distribution.resident.test_indicator
```

The tests compile the same sources into a separate temporary directory. Two independent QEMU boots alternate LOW and NORMAL for 100 and 1,000 operations. Each operation requires a fresh authorization callback, a matching ACK and a verified state read. The third boot checks denial and recovery after replay, malformed input, stale sessions and premature shutdown. In these isolated tests a private socket pair replaces only the guest device path. The network and the permissions of the real guest device require separate integration tests.

测试将同一份源码构建到单独的临时目录。两次独立的 QEMU 启动分别连续执行 100 次和 1,000 次 LOW、NORMAL 交替显示。每次都要重新调用授权检查，核对确认帧并回读状态。第三次启动检查重放、异常输入、过期会话和过早停止被拒后的恢复。独立测试只用私有套接字对替代来宾设备路径。网络和实际来宾设备权限须另做联验。

## Wiring and authority / 接线与授权

Edge opens the dedicated guest port with the [Fabric client](../../fabric/jobs.py) and announces `FABRIC UART ready` once. The lab then boots one Micro. Only Edge authenticates and authorizes network requests. The client requires a check immediately before each SHOW write. A failed permission check sends nothing and preserves the next counter. A short write, timeout, unexpected answer or lost ACK closes the session. The client never retries an uncertain effect. Its caller must reconcile any pending operation before further execution.

Edge 通过 Fabric 客户端打开专用来宾端口，只报告一次 `FABRIC UART ready`。实验环境随后启动一台 Micro。网络请求由 Edge 认证和授权。每次发送 SHOW 前客户端都要求复核授权。权限检查未通过时不发指令，下一计数保持不变。短写、超时、意外响应或确认丢失会关闭会话。客户端不重试结果未明的操作，调用方须先核实未决状态。

The dedicated virtual UART is trusted. Its session label is public and provides no cryptographic authentication. The protocol rejects stale labels and repeated operations only within one bound boot. Firmware reset loses all state. A captured complete dialogue can be replayed to a fresh, unbound instance by someone who controls that wire. Keep the host and wiring trusted and isolate every boot. There is no real actuator, persistent Micro ledger or board activation.

本实验信任专用虚拟串口。会话标签公开，不提供密码学认证。协议只在同一次已绑定的启动内拒绝旧标签和重复操作。固件复位会丢失全部状态，控制串口的人可以向尚未绑定的新实例重放完整会话。必须信任宿主和线路，并让各次启动相互隔离。实验不含真实执行器、Micro 持久化账本或板卡激活。

## Frames / 帧格式

Printable ASCII, one LF, up to 53 request bytes before LF. Exactly one space separates fields. Edge generates `id` as 32 lowercase hex digits from 16 random bytes. The eight lowercase hex digits of `n` start at `00000001` for SHOW, increment by one and never wrap. STOP uses the last accepted number, initially zero. `level` is LOW or NORMAL.

使用可打印 ASCII 和单个 LF，请求在 LF 前最多 53 字节。字段间恰好一个空格。Edge 用 16 个随机字节生成 32 位小写十六进制 `id`。SHOW 的 `n` 是 8 位小写十六进制，从 `00000001` 开始连续递增，禁止回绕。STOP 使用最近接受的序号，初始为零。`level` 限 LOW 或 NORMAL。

| Phase / 阶段 | Edge → Micro | Micro → Edge |
| --- | --- | --- |
| Boot / 启动 | — | `READY MICRO 2` |
| Bind once / 一次绑定 | `OPEN id` | `BOUND id` |
| Update / 更新 | `SHOW id n level` | `ACK id n level` |
| Read once / 一次回读 | `READ id n` | `STATE id n level` |
| Finish / 停止 | `STOP id n` | `BYE id n` |

Repeat SHOW and READ in pairs. No second SHOW or STOP is accepted before the pending READ. Invalid frames drain through LF, return `DENIED` and preserve state. The Edge client returns only `ACK <decimal sequence> <level>` after readback. Session labels stay off the console.

SHOW 和 READ 成对重复。回读完成前拒绝新的 SHOW 和 STOP。无效帧持续丢弃到 LF，返回 `DENIED`，保留原状态。Edge 客户端仅在回读完成后返回 `ACK <十进制序号> <状态>`。会话标签不输出到控制台。
