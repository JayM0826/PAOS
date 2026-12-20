# Four isolated guests from one USB image and one firmware / 同一启动镜像和一份固件联验四台来宾

[Batch 50 / 第 50 批](https://github.com/JayM0826/PAOS/issues/236) · [Runner / 运行程序](run.py) · [Checks / 单元测试](test_run.py) · [Evidence / 记录核对](EVIDENCE.md)

Use the trusted Debian x86_64 environment for the [PC build](../pc/Dockerfile), with QEMU x86 and ARM, OVMF 4M, OpenSSL 3, Python 3.11+ and Pillow. Use an ordinary user with a private Linux workspace, writable `/dev/shm`, and enough memory for three 768 MiB guests plus QEMU. The complete image build uses Debian Python 3.13. Run from the repository root. Set `CLI` to the absolute path of the reviewed headless PAOS executable.

在[PC 构建](../pc/Dockerfile)所用的可信 Debian x86_64 环境准备 QEMU x86 和 ARM、OVMF 4M、OpenSSL 3、Python 3.11 以上版本及 Pillow。使用普通账户，准备私有 Linux 工作目录和可写的 `/dev/shm`，为三台各 768 MiB 的来宾和仿真器留足内存。完整镜像构建使用 Debian Python 3.13。以仓库根目录为工作目录，将 `CLI` 设为已审查无屏 PAOS 程序的绝对路径。

```sh
set -eu
umask 077
out=$(mktemp -d /tmp/paos-fabric.XXXXXXXX)
mkdir "$out/image" "$out/micro" "$out/normal" "$out/disrupted"
bash distribution/fabric/image.sh "$out/image" "${CLI:?}"
bash distribution/indicator/build.sh "$out/micro"
usb="$out/image/paos-live-x86_64.img"
elf="$out/micro/indicator.elf"
python3 -B distribution/fabric/run.py "$usb" "$elf" "$out/normal" --approve
python3 -B distribution/fabric/run.py "$usb" "$elf" "$out/disrupted" --approve --disrupt
python3 -B -m unittest -v distribution.fabric.test_run
```

`--approve` explicitly enrolls this set of three emulated roles for one run. Only run against trusted local builds. Supply absolute paths to ordinary files and a separate empty output directory per run. The host issues temporary identities in a private directory under `/dev/shm`, passes each role its own files through QEMU firmware configuration and removes each private key file after the corresponding QMP handshake. The directory is removed on normal exit or handled failure. A hard kill can leave files behind. Never archive that directory. The fixed firmware channel assumes a trusted host, firmware and guest image.

`--approve` 显式同意仅为本轮三种仿真角色登记身份。只使用可信本地构建产物。为普通文件和每轮单独的空输出目录提供绝对路径。宿主在 `/dev/shm` 下的私有目录生成临时身份，通过 QEMU 固件配置向各角色传入各自文件，与对应仿真器完成 QMP 握手后移除各自的私钥文件。正常退出或捕获错误时移除临时目录，强制终止可能留下文件。不得归档该目录。此固件通道要求信任宿主、固件及来宾镜像。

## Connections / 接线

- Desktop, Server and Edge boot the same read-only USB bytes through UEFI with separate disposable variables. Only USB is listed for boot and the NIC PXE ROM is disabled. QEMU connects the virtio NICs through a hub in the Desktop emulator and inherited Unix socket pairs. There is no host IP listener, forwarding to a real LAN or application relay. Desktop shutdown removes the hub. This fixture tests one bounded session.
- 三台来宾通过 UEFI 从同一份只读 USB 镜像启动，各用独立临时固件变量。启动列表中仅列 USB，禁用网卡 PXE 引导 ROM。QEMU 在 Desktop 仿真进程内提供集线器，通过继承的 Unix 套接字对接通三台 virtio 网卡。宿主不开 IP 监听、不转发到真实局域网、不转发应用请求。Desktop 关闭后集线器消失，实验仅覆盖一次有限会话。
- Edge has a dedicated `org.paos.micro` virtio serial port, separate from the UEFI console. After Edge signals readiness, the runner refuses to start the Cortex-M3 if the channel already contains data or the peer has closed it. An empty, connected channel goes directly to Micro UART0. The runner closes its own cable descriptors without reading or forwarding the exchange. This private cable carries no network identity. Micro has no network uplink. The three Linux consoles only send logs to the runner.
- Edge 通过专用的 `org.paos.micro` virtio 串口与 UEFI 控制台分离。Edge 报告就绪后，如通道已有数据或对端已关闭，运行程序拒绝启动 Cortex-M3。已连接且为空的通道直连 Micro 的 UART0。运行程序关闭自身持有的两端描述符，全程不读取或转发会话数据。这根专用线没有网络身份，Micro 不接入网络。三个 Linux 控制台仅向运行程序输出日志。
- With `--disrupt`, private QMP control lowers Server's virtual link after Desktop's initial probe and restores it only after Desktop reports losing Server. The guest must rediscover Server before dispatch. The experiment covers pre-dispatch loss. It cannot establish recovery from interrupted execution or power loss.
- 启用 `--disrupt` 时，Desktop 首次探测后，运行程序通过私有 QMP 通道断开 Server 虚拟网卡，直到 Desktop 报告服务器离线才恢复。派发前必须重新发现服务器。本实验覆盖派发前掉线，执行中断或掉电恢复仍待验证。

## Result / 结果

The runner limits observation to 240 seconds plus bounded startup, control and cleanup operations. It keeps three serial logs (1 MiB limit each) and two Desktop captures, `ready.ppm` and `result.ppm`. It checks clean guest exits, the [event sequence](evidence.py) and both [panel frames](panel_check.py). On failure inspect the partial files, then use a fresh empty directory. Validate the build provenance separately. Keep physical boot, production pairing, real inference and system CTS outside this demonstration.

来宾观察时限为 240 秒，另有受限的启动、控制及清理操作。保留三份串口日志（每份上限 1 MiB）和桌面截图 `ready.ppm`、`result.ppm`。运行程序核对来宾正常退出、[事件次序](evidence.py)及[两帧面板画面](panel_check.py)。失败时检查留存文件，重试改用新空目录。构建来源须单独核验。实机启动、生产配对、真实推理和系统 CTS 均不在本演示范围内。

## Display timing and failure records / 画面时序与失败记录

The two viewer markers confirm a guest write. QEMU may still be presenting the previous frame. For each marker the runner compares the full expected panel, taking up to four QMP captures with 100 ms between attempts. It resamples only on a pixel mismatch and stops starting retries once the 900 ms window expires. A persistent mismatch rejects the run. Final verification independently checks event order and compares the saved panels again. No guest restart, redispatch or UART resend is allowed.

面板标记确认来宾完成写入，QEMU 仍可能显示旧帧。每个标记最多触发四次 QMP 截图，按完整面板逐像素核对。仅当像素不符才间隔 100 毫秒重新取帧，超过 900 毫秒不再发起重试。始终不符即判失败。结束后另核对事件次序及已保存的面板。禁止重启来宾、重新派发或重发串口命令。

CI preserves bounded guest logs and available frame files in the PC Live failure evidence directory for this step. Enrollment and emulator control files stay outside this directory. / 此步骤失败时，CI 将限长的来宾日志和已有画面保存在 PC Live 失败证据目录，不包含登记材料或仿真控制文件。
