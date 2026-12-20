# Resident memory comparison / 常驻内存比较

A Full desktop and a headless Edge run one dispatcher each. The desktop asks which device has more available RAM in KiB. Edge also shows its **own** memory pressure on Micro. The comparison can favor either device even when Micro displays `NORMAL`.

Full 桌面和无图形界面的 Edge 各运行一个调度循环。桌面询问两台设备中谁的可用内存更多，单位为 KiB。Edge 还通过 Micro 显示**自身**的内存压力。即便 Micro 显示 `NORMAL`，两者的可用内存仍可能相差很大。

## Connection and permission / 连接与授权

The private NIC carries [Fabric discovery](../fabric/DISCOVERY.md) on UDP 47748 and TCP 47749 between Desktop `10.77.0.11` and Edge `10.77.0.13`. Discovery is available before approval. A fresh announcement is needed to establish each connection. Both endpoints use [Fabric mutual TLS](../fabric/TRUST.md) with the enrolled role and certificate pins in `/state`. The server accepts one transaction per connection. Lost links require discovery and a new handshake before another request. There is no transparent retry.

私有网卡承载 UDP 47748 [发现通告](../fabric/DISCOVERY.md)与 TCP 47749 业务连接。Desktop 地址为 `10.77.0.11`，Edge 地址为 `10.77.0.13`。批准前即可发现设备。每次建连都要求有效通告，双方通过 [Fabric 双向 TLS](../fabric/TRUST.md) 核验 `/state` 登记的角色和证书指纹。每条连接仅处理一次事务。断线后须重新发现和认证，调用方不会自动重发任务。

The [controller](guest.py) owns explicit approval and revocation through [device state](identity.py). The [Rust Core adapter](core.py) reserves each local task before the operation. The transport checks peer admission and the active local grant again before inference, sampling, sending measurements and writing to Micro. A four-second discovery notice may expire during a live session. It cannot grant or revoke access to that authenticated connection. Edge waits up to 55 seconds for the comparison after signaling readiness.

[控制器](guest.py)通过[设备状态](identity.py)管理明确批准与撤权。[Rust Core 适配层](core.py)在执行前为本机任务预留额度。传输层在推理、采样、发送读数和写入 Micro 前复查对端准入与本地任务授权。发现通告有效期为四秒，已认证的会话中通告过期不会授予或撤销权限。Edge 发出就绪消息后最多等待 55 秒接收比较指令。

## Wire order / 消息顺序

Each frame uses the [Fabric length prefix](../fabric/service.py) and up to 96 printable ASCII bytes. `n` is the next persistent task number on both ledgers. `total` and `free` are canonical decimal KiB values checked by [Fabric](../fabric/jobs.py). The Micro sequence starts at one for each new [indicator session](indicator.py).

每帧沿用 [Fabric 长度前缀](../fabric/service.py)，正文最多 96 个可打印 ASCII 字节。`n` 是双方持久账本的下一个任务序号。`total` 和 `free` 为规范十进制 KiB 数值，由 [Fabric](../fabric/jobs.py) 校验。Micro 的序号在每次新[指示器会话](indicator.py)中从 1 开始。

| Sender / 发送方 | Frame / 消息 | Required state / 前置条件 |
|---|---|---|
| Desktop | `OPEN n` | Local grant and budget / 本机已授权且有余额 |
| Edge | `READY n` | Same next number, grant, budget and working indicator / 序号一致，已授权，有余额且指示器可用 |
| Desktop | `COMPARE n total free` | The worker returned exactly `compare`, then Desktop sampled live RAM / 工作进程只返回 `compare` 后，桌面读取实时内存 |
| Edge | `RESULT n total free winner status` | Edge sampled RAM, checked the Micro ACK and readback / Edge 读取内存，核验 Micro 回执与状态回读 |
| Desktop | `ACCEPT n` | Independently recomputed both fields / 独立复算比较结果和状态 |
| Edge | `COMMITTED n winner` | Edge committed. Desktop commits after matching this message / Edge 已提交，桌面核对本消息后才提交 |

The winner is `desktop`, `edge` or `equal`. Edge status is `LOW` when five times its available RAM is below its total RAM, otherwise `NORMAL`. A display may already have changed when communication fails. If the final commit reply is lost, Edge can be one task ahead. An interrupted claim blocks more work. Do not infer rollback or repeat the operation. An authenticated `STOP` / `STOPPED` exchange closes the lab listener even after the comparison grant is revoked. It takes no measurements and cannot bypass TLS.

结果为 `desktop`、`edge` 或 `equal`。Edge 可用内存低于总量的五分之一时显示 `LOW`，否则显示 `NORMAL`。通信中断前指示器可能已经改变。若最后的提交回执丢失，Edge 账本可能领先一次。已领取却中断的任务会阻断后续工作。不能推断已经回滚，也不能重做。即使撤销比较权限，已认证的 `STOP` / `STOPPED` 仍可关闭实验监听器。该操作不读取内存，且必须通过 TLS 核验。

## Check / 验证

```bash
python3 -B -m unittest -v distribution.resident.test_network
```

Run as a regular Linux user with Python 3.11+ and OpenSSL 3. The tests use real mutual TLS over anonymous local socket pairs and replace discovery, storage, decision, RAM and UART boundaries. They include 100 sequential comparisons in one process, reconnects, stale notices, revoked permissions, bad frames, incorrect results and a lost final commit. Use the integrated guest run to test the virtual NIC, persistent Core, worker and Micro together. No physical devices are exercised here.

以 Linux 普通用户运行，需要 Python 3.11 以上和 OpenSSL 3。测试在匿名本地套接字对上执行真实双向 TLS，使用受控替身提供发现、存储、决策、内存和串口。覆盖同进程 100 次连续比较、重连、通告过期、撤权、畸形报文、错误结果和最终提交回执丢失。虚拟网卡、持久 Core、工作进程与 Micro 的联合验证须在完整来宾环境中运行。此处不操作物理设备。
