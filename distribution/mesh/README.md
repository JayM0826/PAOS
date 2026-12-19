# Two servers, one report / 两台服务器，一次派发

[Live run / 实测](FLEET.md) · [Replay / 复核](EVIDENCE.md) · [Lab decisions / 实验决策](../../spec/adr/ADR-033-lab-gateways.md) · [Verification / 验收](https://github.com/JayM0826/PAOS/issues/226)

Which server should analyze an Edge node's memory sample? In this headless experiment, two independent Full guests boot from the same image. Only one receives the sample. The previous [desktop experiment](../constellation/FOUR.md) runs separately.

Edge 节点的内存样本交给哪台服务器分析？本次无屏实验从同一份镜像启动两台独立的 Full 来宾，只有一台收到样本。原[桌面实验](../constellation/FOUR.md)单独运行。

| Stage / 阶段 | Evidence / 观察点 |
|---|---|
| [Discovery / 发现](DISCOVERY.md) | Four dedicated streams can become ready in any order. Unknown, duplicate and expired slots are rejected. / 四路专用通道按实际就绪顺序登记。未知、重复和过期槽位被拒绝。 |
| [Gateway identity / 网关身份](SECURE.md) | Both local gateways verify the peer for each frame over TLS 1.3. The controller owns both ends. Device UARTs remain plaintext. / 进程内网关逐帧通过 TLS 1.3 双向验证。两端由控制器管理，设备串口仍是明文。 |
| [Capacity / 容量](../constellation/CAPACITY.md) | Each server reports its own total and available memory in KiB. / 两台服务器分别上报总内存和可用内存。 |
| [Placement / 调度](SCHEDULE.md) | First check eligibility, including historical lab scores, rights and cost. For the two equal priorities, prefer greater available memory, breaking ties by peer ID. / 先检查历史实验评分、权限与成本等条件。默认优先级相同，选择可用内存较多者，同分按标识决定。 |
| Receipt / 回执 | One sample, one invocation, one status to Cortex-M3. A missing acknowledgment leaves delivery uncertain. No automatic retry. / 一份样本只派发一次，给 Cortex-M3 发送一个状态。回执缺失则结果不明，不自动重试。 |

## Verify a recording / 复核记录

Use the source revision recorded in the verified `paos-constellation` artifact. Set `LAB` to its absolute extraction path. From the checkout root with Python 3.11+ and Pillow run the commands below. The first checks a recording. The second runs the module tests and needs OpenSSL on PATH.

核对 `paos-constellation` 归档和来源版本，将 `LAB` 指向解包后的绝对路径。使用 Python 3.11 以上和 Pillow，在仓库根目录执行下列命令。第一条离线复核，第二条运行模块测试，需在 PATH 中配置 OpenSSL。

```sh
python3 -B -m distribution.mesh --check "$LAB/images" "$LAB/minimal/indicator.elf" "$LAB/mesh"
python3 -B -m unittest discover -s distribution/mesh -v
```

For another live run on Linux, follow the [local build guide](../local/README.md) and use a new directory for each result. The desktop image is checked as part of the inventory but does not boot here.

在 Linux 上重新运行时按[本地构建说明](../local/README.md)生成镜像，每次使用新的结果目录。桌面镜像参与清单核对，本实验不会启动桌面。

```bash
result=$(mktemp -d /tmp/paos-mesh.XXXXXXXX)
python3 -B -m distribution.mesh "$out/images" "$out/minimal/indicator.elf" "$result"
```

The experiment has no listener, LAN discovery, remote enrollment or durable identity store. Intelligence eligibility uses fixed lab evidence. The selected guest runs the local memory-intent route, then checks the 20% threshold. The offline verifier can detect internal mismatches. Check the original archive digest separately.

本实验无监听端口、局域网发现、远程登记或持久身份库。智能准入使用固定实验依据。所选来宾运行本地内存意图路由，再按 20% 阈值判断。离线复核能发现记录内部不一致，来源须另行核对原始归档摘要。
