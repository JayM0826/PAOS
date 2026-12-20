# PAOS Edge · Raspberry Pi 3 Model B

Build a board-specific diagnostic and check whether the [existing ARM64 Edge service](../../distribution/triad/edge/README.md) can boot on the same kernel and device tree. The target is the BCM2837 Pi 3B. The [Pi 5 candidate](../ports/WP-062-first-board-review.md) has its own boot requirements. Neither board is qualified for physical use.

构建 BCM2837 树莓派 3B 专用诊断程序，再用同一内核和设备树启动[现有 ARM64 Edge 服务](../../distribution/triad/edge/README.md)。[树莓派 5 候选板](../ports/WP-062-first-board-review.md)另有启动要求。两种实物板均未通过验收。

## Build and test / 构建与验证

Use a trusted, unprivileged x86-64 Linux environment with the [Triad Linux tools](../../distribution/triad/kernel/README.md), Python 3.11+, GNU AArch64 cross compiler and static libc, QEMU with `raspi3b`, and `flock`. Work from the repository root with LF line endings and a clean, private object cache. The [extractor](../../distribution/triad/kernel/extract.sh) checks the source package digest. If that verified source is already available, set `PAOS_LINUX_SRC` to its absolute path and skip extraction.

使用可信的 x86-64 Linux 普通账户、[三规格内核工具](../../distribution/triad/kernel/README.md)、Python 3.11 以上版本、GNU AArch64 交叉编译器与静态 libc、带 `raspi3b` 的 QEMU 和 `flock`。在仓库根目录运行，使用 LF 换行和独立的干净缓存。[解包程序](../../distribution/triad/kernel/extract.sh)核验源码包摘要。若已有核验过的源码，直接将 `PAOS_LINUX_SRC` 设为其绝对路径并跳过解包。

```sh
set -eu
work=$(mktemp -d)
bash distribution/triad/kernel/extract.sh linux-source-6.12_6.12.122-1_all.deb "$work/src"
export PAOS_LINUX_SRC="$work/src/linux-source-6.12"
export PAOS_PI_WORK="$work/obj" PAOS_JOBS=4
python3 -B -m unittest -v hardware.armboard.test_board
bash hardware/armboard/build.sh "$work/pi3b" > "$work/pin"
pin=$(cut -d' ' -f1 "$work/pin")
python3 -B -m hardware.armboard.check "$work/pi3b" --sha256 "$pin"
```

Keep the manifest digest separate. The checker requires the exact layout, kernel options, header types and expected device tree identifier. The hash covers local files only. Trust the builder, source, tools and firmware review independently. Never boot untrusted images.

另存清单摘要。检查器核对目录、内核选项、文件头及设备树标识。摘要仅覆盖本地文件。构建者、源码、工具和固件须独立评审。不要启动来源不明的镜像。

## Two cold boots / 两次冷启动

1. The first direct QEMU boot uses the read-only probe. PID 1 mounts devtmpfs and read-only sysfs, drops privileges and checks the board compatibility string, PL011 and a synthetic in-memory SD card. No filesystem on the card is mounted. Output contains fixed labels only. Missing MMC evidence fails the check.
2. The second direct QEMU boot selects `lab/edge.cpio.gz` with the same kernel and DTB. The host supplies local UART fixtures. Check an early fetch refusal, a 29 lux sample below the threshold of 30, rejection of an acknowledgment for another task, and two identical cached responses. This is the original volatile controller. It never receives external grants or drives real devices here.

1. QEMU 第一次直启使用只读探测程序。PID 1 挂载 devtmpfs 和只读 sysfs，降权后核对板型兼容串、PL011 和内存模拟 SD 卡。卡上文件系统不挂载。串口仅输出固定标签，缺少 MMC 证据即失败。
2. 第二次直启复用同一内核与设备树，改用 `lab/edge.cpio.gz`。宿主只提供受控串口测试帧。检查过早查询被拒、29 勒克斯低于阈值 30、错误任务回执被拒、两次查询返回相同结果。该控制器仍使用易失状态，不接外部授权，不驱动物理设备。

## Handoff boundary / 交付边界

| Path / 文件 | Meaning / 用途 |
|---|---|
| `boot/kernel8.img`, `kernel.config` | Linux 6.12.122 with the Triad ARM64 base and BCM interrupt, clock, mailbox, DMA and SD support / 三规格 ARM64 基础加 BCM 中断、时钟、邮箱、DMA 与 SD 驱动 |
| `boot/paos-pi3b.dtb` | Linux upstream Pi 3B tree with PL011 on GPIO14/15, Bluetooth and auxiliary console disabled / 上游 Pi 3B 设备树，PL011 映射 GPIO14/15，禁用蓝牙和辅助串口 |
| `boot/probe.gz`, `boot/cmdline.txt`, `boot/config.txt` | Diagnostic initramfs and candidate [firmware settings](https://www.raspberrypi.com/documentation/computers/config_txt.html#initramfs) / 诊断内存盘与候选固件参数 |
| `lab/edge.cpio.gz` | Isolated emulator input only / 仅供隔离仿真 |
| `SHA256SUMS` | File digests / 文件摘要 |

The firmware settings are for review. QEMU supplies kernel, DTB and initramfs directly and bypasses the Pi firmware and card boot process. The bundle omits vendor firmware, a partitioned card and recovery media. Review board revision, power, serial configuration, vendor firmware compatibility and a separate recovery path through [WP-062](../ports/README.md) before any separately authorized physical test. Physical evidence remains `not_run` and `activation_allowed=false`.

固件参数仅供评审。QEMU 直接装入内核、设备树和内存盘，跳过树莓派固件与卡启动流程。产物不含厂商固件、分区卡和救援介质。实机测试须另行授权，并通过 [WP-062](../ports/README.md) 评审板卡修订、供电、串口设置、固件兼容性和独立恢复路径。实机证据保持 `not_run`，`activation_allowed=false`。
