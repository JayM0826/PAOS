# Link guest kernels / Link 客体内核

The Full x86_64 and Edge AArch64 labs both boot Linux 6.12.122 directly. Each build combines the existing [Triad kernel recipe](../../triad/kernel/) and its configuration with the fragments here. The additions enable virtio networking, virtio console and the board clock. Keep a separate object cache for Link. Micro runs its own firmware.

Full x86_64 与 Edge AArch64 实验客体均直接启动 Linux 6.12.122。构建时在临时目录中复用[三规格内核配方](../../triad/kernel/)和原配置，叠加本目录的 virtio 网卡、virtio 控制台和板级时钟配置。为 Link 单独保留构建缓存。Micro 运行独立固件。

| Target / 目标 | Machine / 机型 | UARTs / 串口 | Clock / 时钟 | Output / 产物 |
|---|---|---|---|---|
| Full | q35 | ttyS0, ttyS1 | CMOS | `bzImage`, `x86.config` |
| Edge | virt, secure=off | ttyAMA0, ttyAMA1 | PL031 | `Image`, `arm64.config` |

## Reproduce / 复现

Use an unprivileged x86_64 Linux account. Follow the [Triad prerequisites and verified offline extraction](../../triad/kernel/README.md) to set `PAOS_LINUX_SRC`. The smoke test also needs Python 3, `libc6-dev-arm64-cross`, `qemu-system-x86`, `qemu-system-arm` and SeaBIOS. The QEMU virt machine must expose two non-secure PL011 ports. Run from the repository root.

以 x86_64 Linux 普通用户身份运行。按[三规格依赖和离线校验解包说明](../../triad/kernel/README.md)准备源码并设置 `PAOS_LINUX_SRC`。启动测试另需 Python 3、`libc6-dev-arm64-cross`、`qemu-system-x86`、`qemu-system-arm` 和 SeaBIOS。QEMU virt 必须支持两个非安全世界可访问的 PL011 串口。在仓库根目录执行以下命令。

```bash
work=$(mktemp -d)
export PAOS_KERNEL_WORK="$work/objects" PAOS_JOBS=5
python3 -B -m unittest -v distribution.link.kernel.test_kernel
bash distribution/link/kernel/build.sh "$work/kernels"
python3 -B -m distribution.link.kernel.smoke "$work/kernels"
bash distribution/link/kernel/build.sh "$work/repeat"
diff -qr "$work/kernels" "$work/repeat"
```

The wrapper always builds both architectures in sequence, with up to five jobs by default. It checks required options against the resolved configs and refuses to overwrite outputs. Use a new output directory for each attempt, including retries after a partial build. The last two commands compare cached rebuilds under the same toolchain.

构建脚本始终按序构建两种架构，每次默认最多五个并行任务。脚本核对实际内核配置，拒绝覆盖已有产物。每次运行均使用新的输出目录，部分构建失败后重试也一样。最后两条命令在同一工具链下比较缓存重建结果。

## Evidence boundary / 验证范围

Expect a JSON report with four boots, UART traces and kernel SHA-256 digests. Each target boots a static diagnostic initramfs twice. The first boot requires the kernel to report no `eth0`. The second adds an unconnected virtio NIC and checks `eth0` with an ioctl. Both check RTC reads, a system timestamp from 2020 or later, a second raw serial port and the presence of `/dev/hwrng` and `/dev/vda`. The disk is a private memory file. The probe attaches no network backend or physical disk. Results cover emulated device access only. Peer communication, clock trust, UEFI startup and physical hardware require separate checks.

成功时 JSON 报告包括四次启动、串口记录和内核 SHA-256 摘要。每种架构两次启动静态诊断内存盘。第一次要求内核报告找不到 `eth0`，第二次挂载无后端的 virtio 网卡，通过 ioctl 检查 `eth0`。两次均检查 RTC 读取、系统时间至少达到 2020 年、第二个串口的原始模式，以及 `/dev/hwrng` 和 `/dev/vda` 是否存在。磁盘使用私有内存文件。探针不接入网络后端或物理磁盘。结果仅覆盖仿真设备访问，节点通信、时间可信性、UEFI 启动和实机兼容仍需单独验证。
