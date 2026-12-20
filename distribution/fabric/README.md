# PAOS · One boot image, three roles / 同一启动镜像，三种设备职责

[Run the lab / 运行联验](RUN.md) · [Rebuild / 复现构建](IMAGE.md) · [Check logs / 核查日志](EVIDENCE.md) · [Decision / 架构决策](../../spec/adr/ADR-034-guest-network.md) · [Roadmap / 路线](../../management/INTEGRATION-46-65.md)

Boot the same read-only USB disk on three virtual PCs. The desktop finds two services and authenticates the server before sending any sample. In the interrupted run the harness drops the server link. The desktop must expire its offer, rediscover it and authenticate again. After the first panel exits, the service asks Edge to read its memory and the server to classify it. Edge verifies the result, sends a status to a Cortex-M3 over UART and returns its acknowledgment. Only then does a new panel display the result.

三台虚拟电脑从同一只读 U 盘镜像启动。桌面发现两个服务，采样前先认证服务器。在断网场景中，测试器断开服务器网卡，桌面须等旧通告过期、重新发现并再次认证。首个面板退出后，后台服务请求 Edge 采集自身内存，交由服务器分级。Edge 复核结果，通过串口将状态交给 Cortex-M3，返回回执后才由新面板显示结果。

```text
                          Desktop · Full
                     task 1 / RAM / panel
                       /               \
                  mTLS                   mTLS
                    /                       \
          Server · Full                   Edge
           PAOS CLI                sample + verify
                                             |
                                       dedicated UART
                                             |
                                    Micro · Cortex-M3
```

| Layer / 层次 | Implementation / 实现 | Evidence / 验证 |
|---|---|---|
| Boot / 启动 | [PC builder](../pc/build.sh) · [init](init.sh) | Three independent UEFI boots, per-role credentials outside the disk / 三次独立 UEFI 启动，身份材料不入盘 |
| Runtime / 运行时 | [Service](service.py) · [task](runtime.py) | Freshness, grants, ordered single-use operations and bounded messages / 有效期、授权、逐步单次派发和限长消息 |
| Private LAN / 隔离网络 | [Discovery](DISCOVERY.md) · [trust](TRUST.md) | Untrusted UDP announcement, pinned guest TLS 1.3 and local revocation / UDP 通告仅作发现，来宾核验对端证书并执行本地撤权 |
| Work / 任务 | [Jobs](JOBS.md) · [firmware](../indicator/README.md) | Available memory below 20% yields LOW. No model invocation / 可用内存低于 20% 即为 LOW，未调用模型 |
| Presentation / 显示 | [Panel](PANEL.md) · [independent log checks](EVIDENCE.md) | Compare both screenshots and all guest records / 复核两次画面与三份来宾记录 |

The earlier [two-server selection](../mesh/README.md) and [trimmed builds](../forge/README.md) remain separate regressions. This single-server experiment uses known addresses and a trusted operator who explicitly approves one temporary group. The NIC carries task traffic. The host wires isolated devices, controls the test and captures evidence. There is no external network, automatic trust, physical USB test, persistent identity or recovery after a power loss. Stay with the [offline build](../pc/LIVE.md) for the original PC experiment.

原有[双服务器选路](../mesh/README.md)与[独立裁剪构建](../forge/README.md)继续单独回归。本实验只有一台服务器，使用已知地址和操作员显式批准的临时设备组。任务数据经来宾网卡传输，宿主连接隔离设备、控制测试并采集证据。未接外网，不自动信任设备，未实测实体 U 盘、持久身份或掉电恢复。原有 PC 场景仍使用[离线构建](../pc/LIVE.md)。
