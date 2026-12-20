# Guest network discovery / 来宾网络发现

[Batch 48 / 第 48 批](https://github.com/JayM0826/PAOS/issues/234) · [Service discovery / 服务发现](../../spec/adr/ADR-027-service-discovery.md) · [Code / 实现](discovery.py)

During an approved, isolated emulation, each Linux guest announces a fixed service label over its own virtual Ethernet interface. The earlier [serial experiment](../mesh/DISCOVERY.md) remains separately reproducible. Micro reports through Edge and has no IP address here.

在获准的隔离仿真中，各 Linux 来宾使用自己的虚拟以太网卡广播预设服务标签。此前的[串口实验](../mesh/DISCOVERY.md)仍可独立复现。本实验的 Micro 通过 Edge 报告状态，没有独立 IP 地址。

| Role / 职责 | IPv4 on eth0 / 网卡地址 | Service label / 服务标签 |
|---|---|---|
| desktop | 10.77.0.11 | control |
| server | 10.77.0.12 | classify |
| edge | 10.77.0.13 | sample+display |

## Datagram and lifetime / 数据报与有效期

The guest binds both UDP sockets to `eth0`. The sender uses its assigned address and port 47748. The receiver binds only to `10.77.0.255:47748`, the directed broadcast of the isolated /24. Configure the broadcast explicitly at boot. No wildcard bind, host port forwarding or fallback interface is needed.

来宾将两个 UDP 套接字都绑定到 `eth0`。发送使用上表地址和 47748 端口。接收只绑定隔离 /24 网络的定向广播地址 `10.77.0.255:47748`。启动时显式配置广播地址。无需通配地址、宿主端口转发或备用网卡。

A datagram contains the exact ASCII prefix `PAOS/1 <role> <service> ` including the trailing space, then a nonzero four-byte unsigned big-endian sequence number. No newline follows. The guest checks the source address, port and complete frame. It drops its own frames, unknown sources, extra bytes, duplicates and out-of-order numbers. Each new observation expires after four seconds of local monotonic time. A later, higher sequence can restore a candidate after link loss. A fresh lab run resets sequence state.

数据报由严格匹配的 ASCII 前缀 `PAOS/1 <role> <service> `（含末尾空格）和四字节无符号大端非零序号组成，末尾无换行。来宾核对来源地址、端口和整帧，丢弃本机帧、未知来源、冗余字节、重复或倒序序号。按本地单调时钟，每条新观测有效四秒。断网后更高序号可恢复候选。新一轮实验重置序号状态。

Call `Discovery(role).tick()` on the same instance in the service loop. It announces at most once per 0.5 seconds, drains at most 16 datagrams per turn and never replies to incoming traffic. `peers()` returns a snapshot of up to two fresh candidates. Call `close()` when stopping.

服务循环在同一个实例上调用 `tick()`。每 0.5 秒最多广播一次，每轮最多接收 16 个数据报，不对来报直接应答。`peers()` 返回至多两个有效候选的快照，停止时调用 `close()`。

## Trust boundary / 信任边界

Broadcasts are public to this isolated segment. A forged or delayed datagram can affect availability. Sequence checks only filter duplicates within the run. The catalogue holds no credentials or task data. Discovery cannot enroll a device, restore revoked authority or permit a call. Authenticate the enrolled peer separately, then check the intended operation and current grant at dispatch. This experiment covers a fixed topology and excludes arbitrary LAN peers and reboot recovery.

广播在隔离网段内可见。伪造或延迟报文可影响可用性。序号检查仅用于本轮去重。目录不保存凭据或任务数据。发现不能登记设备、恢复已撤销授权或允许调用。须另行认证已登记的对端，并在派发时检查目标操作与当前授权。本实验限定为预设拓扑，未覆盖任意局域网节点和重启恢复。

## Offline checks / 离线检查

Run from the repository root using Python 3.11 or later. The tests simulate sockets and time, including malformed messages, expiry, reconnect and bounded processing. They open no ports. Confirm real traffic separately in the isolated boot test.

在仓库根目录使用 Python 3.11 或更新版本运行。测试模拟套接字与时钟，覆盖畸形报文、过期、重连和处理上限，不打开端口。真实数据传输另由隔离启动实验验证。

```sh
python -B -m unittest -v distribution.fabric.test_discovery
```
