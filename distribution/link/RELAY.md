# 三规格隔离联验 / Isolated Full, Edge and Micro exercise

使用普通 Linux 账户和支持两个非安全 PL011 串口的 QEMU（本实验使用 Debian 13 的 QEMU 10）。从仓库根目录运行。下方第一条命令只用本地测试进程检查文件描述符传递、状态匹配、超时和清理。第二条命令使用真实仿真器，要求 `bundle` 指向先前构建的公开包目录，`pin` 为事先可信的清单 SHA-256。

Use an unprivileged Linux account and QEMU with two non-secure PL011 UARTs on Arm virt (tested with QEMU 10 on Debian 13). Run from the repository root. The first command uses local stand-ins to check descriptor wiring, status matching, timeouts and cleanup. The second boots QEMU. Set `bundle` to the public build directory and `pin` to its previously trusted manifest SHA-256.

```sh
python3 -B -m unittest -v distribution.link.test_relay
python3 -B -m distribution.link exercise "$bundle" --sha256 "$pin"
```

## 连接与信任边界 / Wiring and trust

- Full（x86_64 q35）与 Edge（AArch64 virt）直接启动 Linux 内核与各自的私有 initramfs。两张 virtio 网卡通过继承的 Unix 套接字对直连。TCP 和双向 TLS 在来宾内运行。宿主编排器不转发协议帧，不配置外部网络、端口转发或磁盘。
- Full (x86_64 q35) and Edge (AArch64 virt) boot Linux directly with separate private initramfs images. An inherited Unix socket pair connects their virtio Ethernet devices. Guests run TCP and mutual TLS. The orchestrator neither relays frames nor configures external networking, forwarded ports or disks.
- Edge 授权读取后打开第二串口 `ttyAMA1`。此时启动 Micro（MPS2 AN385，Cortex-M3）。第二对套接字直连两个串口。Edge 校验固件就绪行后发送 `POLL 1` 并校验固定响应 `LUX 1 12`。此串口在实验信任边界内，Micro 无 TLS 身份。
- Edge opens its second UART `ttyAMA1` after authorizing the read. Only then does Micro (MPS2 AN385, Cortex-M3) boot. A second socket pair connects the UARTs directly. Edge checks the firmware greeting, sends `POLL 1` and checks the fixed reply `LUX 1 12`. The lab trusts this UART. Micro has no TLS identity.
- 实验信任宿主、构建输入、UTC 时钟和 virtio 随机数设备。报告只保留固定状态和统计。私有镜像含密钥，请勿发布。实验不覆盖实机启动、真实传感器或在线模型。
- The lab trusts the host, build inputs, UTC clock and virtio RNG. The relay reports fixed statuses and counts with timing. Keep key-bearing images private. Physical boot, real sensors and online inference are outside this test.

## 验收 / Acceptance

`exercise` 使用一次性身份域，依次测试首次读取、重新打开身份域、越权写入、轮换后使用旧 Full、使用新 Full，并检查吊销后两端均无法导出凭据。两个拒绝场景均不启动 Micro。

`exercise` uses a disposable identity domain. It checks first read, domain reopen, unauthorized write, stale Full after rotation, then replacement Full. Finally it checks that revocation blocks both credential exports. Neither denial case starts Micro.

| 场景 / Case | 必须观察到的状态 / Required observations after both READY markers |
| --- | --- |
| `ok` | 双端 / both `AUTH`, `EDGE UART`, `EDGE SENSOR READY`, 双端 / both `RESULT 1 LUX 12` |
| `bad` | 双端 / both `AUTH`, 双端 / both `DENY` |
| `stale` | `EDGE PEER REJECT`, `FULL TLS REJECT` |

每台 Linux 来宾就绪限时 180 秒，后续每条状态限时 30 秒。就绪后出现意外输出、提前退出、超时或普通连接故障均判失败。最后观察 250 毫秒静默，再回收进程。报告顺序是检查顺序，不能推断跨来宾的精确时序。

Each Linux guest gets 180 seconds to become ready and 30 seconds per subsequent marker. Unexpected output after readiness, early exit, timeout or a generic connection error fails the case. A final 250 ms quiet interval precedes cleanup. The trace records inspection order and cannot establish exact cross-guest timing.
