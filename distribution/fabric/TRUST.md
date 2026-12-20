# Guest identities in an isolated network / 隔离网络中的来宾身份

[Batch 49 / 第 49 批](https://github.com/JayM0826/PAOS/issues/235) · G2/G4 · WP-021/040 · REQ-024 · [Gateway baseline / 网关基线](../../spec/adr/ADR-033-lab-gateways.md)

### Enrollment before boot / 启动前登记

The trusted lab operator can approve one three-guest run. [Enrollment](enroll.py) requires literal `approve=True` and an empty private directory in trusted scratch space. Without approval it creates nothing. OpenSSL 3 generates a temporary CA and a distinct one-day certificate and key per guest. The issuer key stays in temporary storage and is removed before launch. Use a private RAM-backed directory outside the checkout, output and cache. Dispose of the entire directory even after failure. Keep guest clocks aligned with the builder.

受信实验操作者可批准一次三机联验。[登记工具](enroll.py)要求显式传入 `approve=True` 并提供受信暂存区内的私有空目录。未批准时不创建任何文件。OpenSSL 3 生成临时 CA，每台来宾拥有单独的密钥和有效期一天的证书。签发私钥仅在临时目录内使用，启动前移除。暂存目录应使用私有内存文件系统，避开源码、交付物与缓存。即使失败也要清理整个目录。来宾时钟须与构建机一致。

Each guest receives only its own `peer.crt`, `peer.key`, the public `ca.crt` and an enrollment record `pins.json` via QEMU firmware configuration. The common image contains no enrolled credentials. The guest checks directory ownership and mode 0700, regular file ownership and mode 0600, local role and certificate fingerprint, and the exact set of admitted roles. Desktop can connect to Edge and Server. Neither of those two can connect directly to the other. The trusted operator controls the host, emulator and guest inputs. This experiment has no hardware root of trust or on-device pairing UI.

各来宾通过 QEMU 固件配置接收各自的 `peer.crt`、`peer.key`、公开的 `ca.crt` 与登记记录 `pins.json`。通用镜像内不含登记凭据。来宾核验目录归属及 0700 权限、普通文件归属及 0600 权限、本机角色与证书指纹，并严格检查已登记角色集合。Desktop 可连接 Edge 与 Server，后两者不能直接互连。实验假定操作者控制宿主、仿真器和来宾输入，不含硬件信任根或设备端配对界面。

### Session boundaries / 会话边界

- [Discovery](discovery.py) supplies candidates. [Trust](trust.py) wraps already-connected sockets inside each Linux guest. Both endpoints require fresh TLS 1.3, the run's CA, an exact role DNS SAN and the enrolled SHA-256 certificate fingerprint. The client and server exchange one protected confirmation byte each before returning the channel. No discovery text supplies a grant.
- [发现](discovery.py)提供候选。[准入模块](trust.py)在各 Linux 来宾内接管已连接的套接字。双方要求全新 TLS 1.3 会话、本轮 CA、精确匹配角色的 DNS SAN 及登记的证书 SHA-256 指纹。双方各发送一个受保护的确认字节后才交出通道。发现消息不授予权限。
- The [service](service.py) separately checks the operation, live peer and remaining budget. One trust instance serves the boot. Local revocation closes live channels, denies reconnect and does not undo completed work. Reboot needs fresh enrollment. No persistent revocation, inter-domain authorization or recovery protocol is claimed. The Micro UART stays a local peripheral under Edge and has no TLS identity.
- [服务](service.py)另行核验动作、在线状态及剩余额度。本次启动共用一个准入实例。本地撤权关闭当前通道并拒绝重连，已执行的操作不会被撤销。重启须重新登记。尚未实现跨重启撤权、跨域授权或恢复协议。Micro 串口属于 Edge 本地外设，无独立 TLS 身份。

### Offline check / 离线核验

In a Linux checkout with Python 3.11+ and `/usr/bin/openssl` 3, run the following from the repository root. The [tests](test_trust.py) use local socket pairs and no IP listener. They cover successful reconnection, refusal without consent, unknown peers, wrong issuers and pins, missing client certificate, failed confirmation, timeout and revocation during a handshake or after a channel opens. This is partial evidence for REQ-024. Formal CTS remains separate.

在具备 Python 3.11+ 及 `/usr/bin/openssl` 3 的 Linux 环境中，从仓库根目录执行下列命令。[测试](test_trust.py)使用本地套接字对，不开放 IP 监听。覆盖重连成功、未批准、未知对端、错误签发方和指纹、缺失客户端证书、确认失败、超时、握手期间或通道建立后撤权。仅作为 REQ-024 的局部证据，正式 CTS 另行验收。

```sh
python3 -B -m unittest -v distribution.fabric.test_trust
```
