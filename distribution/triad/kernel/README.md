# Triad Linux builds / 三规格 Linux 构建

The Full and Edge lab targets compile Linux 6.12.122 from the same Debian source, with a common fragment and one architecture fragment. Micro boots independent firmware. Existing [PC builds](../../pc/) remain separate so a failed source build cannot quietly switch to a packaged kernel.

Full 与 Edge 实验目标从同一份 Debian Linux 6.12.122 源码编译，共用配置片段，并各自叠加架构配置。Micro 启动独立固件。原有 [PC 构建](../../pc/) 保持独立，源码构建失败时不会自动改用预编译内核。

| Target / 目标 | Board and boot / 板级与启动 | Outputs / 产物 |
|---|---|---|
| Full | x86_64 q35, GRUB UEFI, ACPI, 8250 ttyS0 | `bzImage`, `x86.config` |
| Edge | AArch64 virt, direct boot, PSCI, PL011 ttyAMA0 | `Image`, `arm64.config` |

Both fragments require a gzip initramfs, ELF, devtmpfs, procfs, tmpfs, virtio block and RNG. Only Full includes xHCI, HID and USB storage. Edge limits CPU support to four cores, optimizes for size and omits io_uring. The build checks every requested line against the resolved configuration. A compiled driver does not establish physical compatibility. Both kernels enable IPv4 for the Linux 6.12.122 socket build dependency. The isolated lab uses no network adapters or physical storage. Avoid using this minimal configuration for a general computer.

两种内核都要求支持 gzip 初始内存盘、ELF、devtmpfs、procfs、tmpfs、virtio 块设备与随机数设备。只有 Full 启用 xHCI、HID 和 USB 存储。Edge 限制最多四核、优化体积并裁掉 io_uring。构建逐行核对最终配置。驱动编译通过仍需实机验证。因 Linux 6.12.122 套接字构建依赖，两种内核都启用 IPv4。隔离实验不使用网卡或物理存储。此精简配置仅供实验。

## Rebuild / 复现

Use an ordinary user on Debian 13 x86_64 with `build-essential gcc-aarch64-linux-gnu bc flex bison libelf-dev libssl-dev zlib1g-dev xz-utils util-linux`. For the kernel build, `ccache` is optional and detected automatically. Keep trusted source, cache and output directories on a local Linux filesystem, private, free of spaces and under a single writer. Treat a change of toolchain or source as a fresh build.

在 Debian 13 x86_64 上以普通用户运行，依赖上述软件包。内核构建自动检测可选的 `ccache`。请在 Linux 本地文件系统使用可信、私有、路径不含空格的源码、缓存和输出目录，保持单写入者。更换工具链或源码时重建缓存。

Obtain the exact package from authenticated Debian security archives or a trusted mirror. Verify and unpack offline into a new directory. `extract.sh` checks SHA-256 against the Debian package digest before extraction. The builder trusts the resulting tree and checks the kernel version. Do not modify or replace the tree between these steps.

从经过认证的 Debian 安全更新仓库或可信镜像取得指定软件包。离线校验并解包到新目录。`extract.sh` 解包前核对 Debian 软件包的 SHA-256。构建程序信任解包后的源码树并核对内核版本。两步之间不得修改或替换源码树。

```sh
# From repository root / 从仓库根目录运行
apt-get download linux-source-6.12=6.12.122-1
lab=$(mktemp -d)
bash distribution/triad/kernel/extract.sh linux-source-6.12_6.12.122-1_all.deb "$lab/src"
export PAOS_LINUX_SRC="$lab/src/linux-source-6.12"
export PAOS_KERNEL_WORK="$lab/objects"
export PAOS_JOBS=6
bash distribution/triad/kernel/build.sh "$lab/kernels"
python3 -B -m unittest distribution.triad.kernel.test_kernel
```

`PAOS_KERNEL_ARCH` selects `x86`, `arm64` or sequential `all` (default). `PAOS_JOBS` accepts 1–99 jobs per kernel build (default 6). Use a new output directory on each run. Keep the same private object cache for incremental builds. The scripts fix build user, host, timestamp and revision. To assess repeatability, compare checksums of both kernels and configurations from two fresh directories under identical toolchains. The scripts do not assert bit identity across environments.

用 `PAOS_KERNEL_ARCH` 选择 `x86`、`arm64` 或按序构建两者的 `all`（默认）。`PAOS_JOBS` 控制单次内核构建并行数，取 1–99，默认 6。每次使用新输出目录，增量构建可复用同一私有对象缓存。脚本固定构建用户、主机名、时间和构建序号。验证重复性时，在相同工具链下对两个全新目录的内核和完整配置分别比较摘要。跨环境逐字节一致性尚无保证。

For integrated images, use the [Triad builder](../build.py) with the same environment. The builder selects the required architecture(s) and records the kernel and resolved configuration digests.

完整镜像使用同一套环境变量调用[三规格构建器](../build.py)。构建器按规格选择目标架构，记录内核及完整配置的摘要。
