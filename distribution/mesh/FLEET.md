# One sample across four headless guests / 四台无界面来宾协作处理一份样本

Use a trusted, matching build on Linux as an unprivileged user. The [Constellation](../constellation/README.md) image directory contains `vmlinuz`, `edge.gz`, `server.gz` and `desktop.gz`. Use the [Micro firmware](../indicator/README.md) built without diagnostics. The shared inventory also verifies Desktop. Only Edge, two Server instances and Micro boot. The requester in the local policy is a fixed lab fixture. No desktop session is opened.

以 Linux 普通用户运行，使用同一可信版本的产物。[Constellation 镜像目录](../constellation/README.md)包含 `vmlinuz`、`edge.gz`、`server.gz` 和 `desktop.gz`。[Micro 固件](../indicator/README.md)须裁去诊断功能。共用清单会核验桌面镜像，实际只启动 Edge、两个 Server 实例和 Micro。本地策略中的请求方由实验预设，无需开启桌面会话。

Use absolute paths and a new empty evidence directory. The second command checks the saved `mesh.json` offline. Keep the directory private because the transcript contains guest memory figures.

CI archives only disposable lab measurements in the mesh record. Never include real user data. A Linux guest can time out after 60 seconds waiting for a frame even if the host discovery deadline has time left. A slow peer can therefore stop this run. / CI 的网关记录只包含一次性实验来宾数据，禁止加入用户数据。Linux 来宾等帧达到 60 秒会超时，此时宿主发现期限可能尚未到达。启动较慢的端点可能导致本次实验中止。

使用绝对路径和新建的空证据目录。第二条命令离线检查保存的 `mesh.json`。记录中含来宾内存读数，请妥善保管目录。

```sh
python3 -B -m distribution.mesh ABS_IMAGES ABS_ELF ABS_FOLDER
python3 -B -m distribution.mesh --check ABS_IMAGES ABS_ELF ABS_FOLDER
```

## What to check / 核验步骤

1. Each Linux QEMU process has its own serial pipes and QMP directory. Both servers boot the same image. The relay records the four `READY` lines in the order the operating system reports readable streams. Simultaneous arrivals can appear in either order. A greeting must match its assigned channel.

   每个 Linux 仿真进程独享串口管道和 QMP 目录。两台服务器使用同一镜像。中继按操作系统报告的串口可读顺序记录四条 `READY`，同时就绪的先后顺序可变。每条问候必须与预分配的通道一致。

2. Each server replies to `OFFER 1` with its own memory capacity in KiB. The scheduler reserves one eligible server before Edge receives `READ 1`. Only the selected server receives the original, checked `SAMPLE` line. Each reading must fit the guest's 768 MiB allocation and available memory cannot exceed total memory.

   两台服务器分别响应 `OFFER 1`，以 KiB 报告自身内存容量。调度器预留一台合格服务器后才会向 Edge 发送 `READ 1`。只有选中的服务器能收到经核验的 `SAMPLE` 原文。读数不得超过来宾分配的 768 MiB，可用内存不得超过总量。

3. The result must echo the exact sample. The relay checks that the server reports `LOW` below 20% available and `NORMAL` at or above 20%. Micro receives only `SHOW 1 LOW` or `SHOW 1 NORMAL` for the task and must acknowledge the same status. A timeout after dispatch leaves the task unresolved. The relay never retries on the other server.

   返回结果必须带回原样本。中继复核服务器的判定，可用比例低于 20% 时应为 `LOW`，达到或超过 20% 时应为 `NORMAL`。Micro 只接收相应的 `SHOW 1 LOW` 或 `SHOW 1 NORMAL` 任务指令，并须确认相同状态。派发后超时会留下未确认任务，中继不会改派另一台服务器重试。

4. All four guests, including the idle server, must complete `STOP` and `BYE`. Linux shutdown requires a guest poweroff event, a clean exit and no trailing output. The host ends Micro's emulator after its reply and checks its exit and stream. Before returning 26 events and the outcome, the relay rechecks the inputs and the live scheduling record. It requires one settled dispatch to the selected server, no remaining hold and zero charge.

   包括空闲服务器在内，四台来宾均须完成 `STOP` 和 `BYE` 握手。Linux 须报告来宾自行关机、进程正常退出且串口无尾随输出。Micro 应答后由宿主结束仿真进程并核验退出状态和串口末尾。中继复核输入摘要和本次调度记录，确认仅向选定服务器派发一次、已结算、无预留余额且零费用，才返回 26 条事件及结果。

## Trust boundary / 信任边界

Guest networking is disabled. Every application line makes an authenticated round trip through local TLS gateways on the trusted host. Each protected write rechecks current grants and link status after waiting for the UART. These checks authenticate the host gateways only. The host can read the serial streams. Offline replay checks consistency and cannot prove origin, execution, physical hardware behavior or Profile conformance.

来宾网络关闭。每条应用消息都经受信宿主上的本地 TLS 网关完成认证往返。等待串口可写后，中继在每次受保护的写入前复核授权和链路状态。认证范围仅限宿主网关，宿主可读取串口内容。离线回放核验一致性，不能证明来源、实际执行、实机行为或运行规格合规。

Run `python3 -B -m unittest distribution.mesh.test_fleet` to exercise all 24 greeting orders, routing, revocation and shutdown faults with simulated serial streams and gateways.

运行 `python3 -B -m unittest distribution.mesh.test_fleet`，使用模拟串口与网关检查全部 24 种就绪顺序、选路、撤权及关机故障。
