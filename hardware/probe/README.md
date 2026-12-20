# PAOS Full · UEFI observation image / UEFI 板级观察镜像

[Candidate review / 候选评审](../ports/README.md) · [Linux source / 内核源码](../../distribution/triad/kernel/README.md) · [Full runtime / 完整规格运行实验](../../distribution/triad/full/README.md)

The first bench question is whether a PC exposes the controllers needed for a removable Full system. This separate diagnostic image displays a category list on the local EFI framebuffer. The existing Full image still runs the task. Physical testing remains `not_run`. No model is qualified.

普通电脑能否提供可移动 Full 系统所需的控制器？此独立诊断镜像在本机 EFI 帧缓冲上列出所见硬件类别。原 Full 镜像继续承担任务执行。实机尚未测试，无机型通过认证。

| Observation / 观察项 | Meaning / 含义 |
|---|---|
| UEFI 64-bit, EFI framebuffer, PCI display / 固件和显示 | Linux reports 64-bit EFI, the expected framebuffer or a supported display class code. The emulator also checks the visible status rows. GPU acceleration remains untested. / 分别匹配 EFI 位宽、帧缓冲名称和显示类代码。仿真还核对画面状态行，未验证 GPU 加速。 |
| xHCI, AHCI, NVMe / 控制器 | PCI class codes only. No proof of disk availability, driver readiness or recovery. / 只确认 PCI 类代码，不代表磁盘可用、驱动就绪或可恢复。 |
| USB storage, keyboard, input / USB 存储、键盘、输入 | Mass storage and boot keyboard interface descriptors and a USB input event device. No keystrokes read. / 分别查看存储、启动协议键盘接口及 USB 输入事件设备，不读取按键。 |

## Optional Windows preflight / 可选 Windows 预检

From an ordinary, non-elevated PowerShell 7 session in the project root, run the synthetic checks and optionally observe the Windows development host. The observer uses the local firmware type, CPU architecture and enabled Plug and Play device classes and compatible IDs. It never opens disk contents, requests credentials, contacts a remote service, modifies firmware policy or writes a report to disk. Windows is a development host only.

在项目根目录使用普通非管理员 PowerShell 7 会话运行合成测试，按需观察 Windows 开发机。预检仅查询本机固件类型、CPU 架构、已启用设备类别和兼容编号，不打开磁盘内容、不索取凭据、不联系远端服务、不改变固件策略、不落盘保存报告。Windows 仅用于开发预检。

~~~powershell
& .\hardware\probe\test_preflight.ps1
& .\hardware\probe\preflight.ps1
~~~

One local job has a 20-second wait budget plus startup and cleanup. The observer considers at most eight CPU records, 128 matching devices and 64 compatible IDs per device. Its fixed JSON contains no raw identifiers. In the observed set, `true` means a match, `false` means no match, and `null` means unknown, incomplete, unavailable or over budget. A keyboard reported by Windows can lack boot protocol evidence. Controller matches do not qualify the Linux drivers or establish USB boot support. Do not change execution policy to run the check.

一个本机作业最多等待 20 秒，启动和回收耗时另计。观察范围上限为八条 CPU 记录、128 台匹配设备和每台 64 个兼容编号。固定 JSON 不含原始标识。对本次观察范围，`true` 表示匹配，`false` 表示未匹配，`null` 表示未知、不完整、不可用或超出限制。Windows 识别键盘不代表支持 USB 启动协议。控制器匹配不能证明 Linux 驱动或 USB 启动可用。请保留现有脚本执行策略。

## Reproduce / 复现

Use a trusted, unprivileged x86-64 Linux builder with the [verified kernel source](../../distribution/triad/kernel/extract.sh), Linux build dependencies, GCC with static libc, GNU cpio, gzip, EFI GRUB tools, dosfstools, mtools, Python 3.11+, Pillow, QEMU x86 and OVMF 4M. Run from the repository root. Set a private, dedicated object directory. Keep other kernel caches separate.

在可信的 x86-64 Linux 构建机上使用普通账户。准备校验过的内核源码、内核构建依赖、支持静态 libc 的 GCC、GNU cpio、gzip、EFI GRUB 工具、dosfstools、mtools、Python 3.11 及以上、Pillow、QEMU x86 与 OVMF 4M。在仓库根目录执行，专用对象目录应与其他内核缓存分开。

~~~sh
set -eu
work=$(mktemp -d)
bash distribution/triad/kernel/extract.sh linux-source-6.12_6.12.122-1_all.deb "$work/source"
export PAOS_LINUX_SRC="$work/source/linux-source-6.12"
export PAOS_PROBE_WORK="$work/objects" PAOS_JOBS=3
bash hardware/probe/kernel.sh "$work/kernel"
bash hardware/probe/image.sh "$work/kernel" "$work/images"
python3 -B -m unittest -v hardware.probe.test_probe
pin=$(sha256sum < "$work/images/probe.img" | cut -d' ' -f1)
python3 -B -m hardware.probe.run "$work/images/probe.img" "$work/screens" --sha256 "$pin"
~~~

The digest identifies this local build. Protect the original digest separately. The image and configuration must come from a trusted build together. Configuration checks alone cannot establish binary provenance. The runner copies the pinned image into RAM and boots twice via a read-only virtual USB drive with fresh firmware variables. It compares output with and without an emulated NVMe controller. Inspect `standard.png` and `nvme.png` under `$work/screens`. The runner stops only its own QEMU processes.

摘要标识本次构建，原摘要应单独保管。内核二进制和配置须来自同一可信构建，配置检查无法证明二进制来源。程序把摘要匹配的镜像复制到内存，使用全新虚拟固件变量，以只读虚拟 USB 驱动器启动两次，对比添加虚拟 NVMe 控制器前后的报告。截图位于 `$work/screens`。程序只终止自身创建的仿真进程。

## Boundaries / 边界

GRUB reads the USB image. Linux then runs from an initramfs with block and network support compiled out. EFI runtime services default to off. A single built-in observer runs without root privileges after PID 1 prepares read-only device and system views. It samples once after three seconds, checking up to 512 directory entries per bus. It prints only fixed categories locally and on COM1 at 115200 baud. Unconfirmed can mean absent, late, unreadable or outside the recognized set. Firmware may issue its own output or update its own variables. The guest remains idle after the report. There is no shell, installer, network client, firmware updater or power command.

GRUB 读取 USB 镜像，随后 Linux 从初始内存盘运行。编译时去除块设备层和网络栈，默认关闭 EFI 运行时服务。PID 1 准备只读设备视图和系统视图后，内置观察器以非特权身份延时三秒采样一次，每条总线最多查看 512 个目录项，只在本机和 115200 波特率的 COM1 输出预定义类别。未确认可能表示缺失、就绪过晚、读取失败或未匹配。固件仍可能有自身输出或更新自身变量。报告完成后访客保持空闲，不提供 Shell、安装器、网络客户端、固件更新或电源指令。

This image retains the `PAOS_LAB` marker. Never write it to physical media. The [WP-062 worksheet](../ports/nuc11-review.json), independent recovery review and separately authorized physical tests remain open. No evidence of physical compatibility or secure boot admission.

镜像保留 `PAOS_LAB` 标记，不得写入实体介质。仍需完成 WP-062 样表、独立救援路径审核及另行授权的实机测试。此处不作实机兼容或安全启动准入宣称。
