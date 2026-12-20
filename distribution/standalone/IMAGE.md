# Full · Portable UEFI desktop / 可移动 UEFI 桌面

[Builder / 构建器](../pc/build.sh) · [PID 1 / 初始进程](init.sh) · [Core session / 核心会话](guest.py) · [Panel / 面板](panel.py) · [Boot test / 启动测试](run.py)

This 192 MiB GPT image starts the local Full desktop from the standard x86-64 removable path `EFI/BOOT/BOOTX64.EFI`. GRUB loads Linux and the initramfs from its own EFI system partition. The boot path needs no host OS, QEMU role, `fw_cfg` enrollment, state volume, network or model provider. The initial screen shows CPU count and memory in MiB. Each fresh Enter requests one memory reading through the Rust Core, with a task-specific grant and receipt. This exercise performs no inference.

这份 192 MiB GPT 镜像通过标准 x86-64 可移动引导路径 `EFI/BOOT/BOOTX64.EFI` 进入本机 Full 桌面。GRUB 从自身所在的 EFI 系统分区装入 Linux 与初始内存文件系统。启动无需宿主操作系统、QEMU 角色、`fw_cfg` 登记材料、状态盘、网络或模型服务。首页显示逻辑处理器数和以 MiB 计的内存信息。每次新按下回车键，Rust Core 都会为单次内存读取处理任务级授权和回执。此流程不执行模型推理。

| Control / 操作 | Expected outcome / 预期结果 |
|---|---|
| 1 / 2 | Overview / system details · 概览 / 系统详情 |
| Enter / 回车 | One local sample, up to 512 per session · 每次读取一份本机样本，每次启动最多 512 份 |
| Q | Exit and request poweroff · 退出并请求关机 |
| No usable USB keyboard / 无可用 USB 键盘 | Read-only screen, no automatic sampling or shutdown · 只读显示，不自动发起采样或关机 |

## Build and verify / 构建与验证

Use an ordinary account in the trusted [Debian 13 PC builder](../pc/Dockerfile) with one generic amd64 kernel and matching modules. Use a private Linux filesystem. Set `cli` to the absolute path of a reviewed, dynamically linked PAOS executable built for this environment. The builder runs `ldd` on this input. Run offline from the repository root.

在可信的 [Debian 13 PC 构建环境](../pc/Dockerfile)中使用普通账号和私有 Linux 文件系统，准备唯一的通用 amd64 内核及配套模块。将 `cli` 设为已审核、在本环境构建的动态链接 PAOS 可执行文件的绝对路径。构建器会对它运行 `ldd`。在仓库根目录离线执行。

~~~bash
set -eu
out=$(mktemp -d)
results=$(mktemp -d)
bash distribution/pc/build.sh --self-test
/usr/bin/python3 -B -W error -m unittest distribution.standalone.test_image distribution.standalone.test_run
bash distribution/standalone/image.sh "$out" "$cli"
(cd "$out" && sha256sum -c image.sha256)
image="$out/paos-live-x86_64.img"
pin=$(awk '$2 == "paos-live-x86_64.img" {print $1}' "$out/image.sha256")
/usr/bin/python3 -B -m distribution.standalone.run "$image" "$results" --sha256 "$pin"
/usr/bin/python3 -B -m distribution.standalone.test_panel "$results"
~~~

The wrapper selects `--standalone`. Keep its output separate from other modes using the same filename. Preserve the trusted pin separately for later replay. The [runner](run.py) checks the pinned private copy, GPT and two GRUB mode markers. It cold-boots the image twice in QEMU TCG with Debian OVMF, one virtual CPU, 1536 MiB RAM, a read-only USB drive, no internal drive and no NIC. The first boot exercises 2 → Enter → 1 → Enter → Q and requires guest poweroff. The second omits the keyboard. After observing the idle screen, the host ends the emulator. Check `report.json`, both bounded guest logs and all six screenshots with the separate [pixel replay](test_panel.py). The virtual USB counters cover this fixture only.

包装脚本选择 `--standalone`，请与使用同一文件名的其他模式分目录保存。复验时使用另行保留的可信摘要。[运行器](run.py)检查私有副本的摘要、GPT 与两处 GRUB 模式标记。使用 Debian OVMF、单虚拟处理器、1536 MiB 内存和只读虚拟 U 盘在 QEMU TCG 中冷启动两次，不连接内置盘与网卡。第一次执行 2 → 回车 → 1 → 回车 → Q，要求来宾主动关机。第二次不连接键盘，观察只读界面后由宿主结束仿真。核对 `report.json` 和两份有界来宾日志，并用独立的[逐像素回放](test_panel.py)核验六张截图。虚拟 U 盘读写计数只适用于本次仿真。

## Hardware and recovery limits / 硬件与恢复边界

The candidate targets 64-bit UEFI with a supported 32-bit true-color EFI framebuffer from 800×600 through 1920×1080 and one USB HID keyboard on xHCI. COM1 can emit local numeric diagnostics when present. The desktop uses the framebuffer directly. PID 1 only mounts virtual filesystems. It requires loopback to be the only interface and down. Storage and network drivers are omitted from the module list. The generic kernel still includes block and network subsystems. Firmware behavior and physical disk safety require separate assessment.

候选镜像面向 64 位 UEFI、受支持的 800×600 至 1920×1080 的 32 位真彩色 EFI 帧缓冲，以及接入 xHCI 的单个 USB HID 键盘。存在 COM1 时可输出本地数值诊断。桌面直接使用帧缓冲。初始进程只挂载虚拟文件系统，要求仅存在处于关闭状态的回环接口。打包的模块清单排除存储与网络驱动，通用内核仍含块设备及网络子系统。固件行为与物理磁盘安全需要单独评估。

The unprivileged guest runs as UID 1101 with no supplementary groups, no capability bounding set and no privilege gain. The session uses 64 MiB of tmpfs. Power loss discards tasks, identity and receipts. An initialization failure stops the session and waits for operator recovery. Input loss leaves a read-only view. The image is unsigned. Physical boot, Secure Boot compatibility, installation and recovery on a specific PC remain unverified. These commands touch ordinary files only. A separate authorized hardware trial requires an independent recovery path and a dedicated test machine and medium.

来宾以 UID 1101 运行，清空附加组与能力边界集并禁止提权。会话使用 64 MiB 的 tmpfs，断电后任务、身份与回执均丢失。初始化失败时停止会话并等待人工恢复。失去输入时界面转为只读。镜像未签名，具体电脑上的实机启动、安全启动兼容性、安装与恢复均未验证。以上命令仅操作普通文件。另行授权的实机试验需要独立救援路径、专用测试机和测试介质。
