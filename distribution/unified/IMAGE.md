# Unified PC boot / 统一 PC 引导

[Bundle / 组合构建](build.py) · [PC builder / PC 构建器](../pc/build.sh) · [PID 1 / 初始进程](init.sh) · [Provisioning / 预置](provision.py) · [RAM session / 内存会话](../standalone/IMAGE.md)

Full and Edge use the same Linux boot chain and separate x86-64 images. Each 192 MiB GPT image contains GRUB at `EFI/BOOT/BOOTX64.EFI`, a generic Debian kernel, an initramfs, the Rust CLI and a fixed role. Persistent credentials, reports and user state stay outside this boot image. The guest consumes no `fw_cfg` role or credentials. Micro has its own [firmware](micro/build.sh).

Full 和 Edge 复用 Linux 引导链，分别生成 x86-64 镜像。每份 192 MiB 的 GPT 镜像包含位于 `EFI/BOOT/BOOTX64.EFI` 的 GRUB、通用 Debian 内核、初始内存文件系统、Rust 命令行程序及固定角色。长期凭据、报告和用户状态均保存在引导镜像外。来宾不通过 `fw_cfg` 接收角色或凭据。Micro 使用独立[固件](micro/build.sh)。

| Image / 镜像 | No virtio block controller / 未发现 virtio 块设备控制器 | One controller / 单个控制器 |
|---|---|---|
| Full · `--unified` · `desktop` | Local offline desktop, RAM only / 本机离线桌面，仅用内存 | Admitted Desktop volume, display, USB keyboard and reports / 通过准入的 Desktop 卷、显示、USB 键盘及报告 |
| Edge · `--unified-edge` · `edge` | Stop / 停止 | Admitted Edge volume and private Micro UART / 通过准入的 Edge 卷及 Micro 专用串口 |

## Build and RAM regression / 构建与内存模式回归

Use the trusted [Debian 13 PC builder](../pc/Dockerfile) as an ordinary user. Set `cli` to the absolute path of a reviewed Linux Core executable. The builder runs `ldd` on it. Run from the repository root on a private Linux filesystem. These commands use ordinary files only. Use the bundle builder for joint acceptance and retain its manifest digest separately.

使用可信的 [Debian 13 PC 构建器](../pc/Dockerfile)和普通账号。将 `cli` 设为经审核的 Linux Core 可执行文件的绝对路径，构建器会对其运行 `ldd`。在私有 Linux 文件系统的仓库根目录执行。以下命令仅使用普通文件。联合验收使用组合构建器，并独立保存清单摘要。

~~~bash
set -eu
root=$(mktemp -d)
bash distribution/pc/build.sh --self-test
/usr/bin/python3 -B -W error -m unittest distribution.unified.test_image distribution.standalone.test_run
for profile in full edge; do
    mkdir "$root/$profile"
    bash distribution/unified/image.sh "$root/$profile" "$cli" "$profile"
    (cd "$root/$profile" && sha256sum -c image.sha256)
done
mkdir "$root/results"
pin=$(awk '$2 == "paos-live-x86_64.img" {print $1}' "$root/full/image.sha256")
/usr/bin/python3 -B -m distribution.standalone.run "$root/full/paos-live-x86_64.img" "$root/results" --sha256 "$pin" --unified
/usr/bin/python3 -B -m distribution.standalone.test_panel "$root/results"
~~~

The RAM test boots Full twice via read-only virtual USB under OVMF, with and without a keyboard. With no state controller, PID 1 unmounts its temporary sysfs probe and transfers control to the standalone init. Only the eight input and USB modules load. The RAM desktop never mounts the state filesystem, enables networking or starts inference. Its tasks and receipts disappear on power loss. Edge excludes the standalone entry, UI packages, artwork, keyboard modules and model clients. The common kernel may still provide built-in console support.

内存模式测试在 OVMF 下通过只读虚拟 U 盘对 Full 冷启动两次，分别连接和移除键盘。未发现状态卷控制器时，初始进程卸载临时探测使用的 sysfs，并交由独立桌面的初始进程继续启动。只装入八个输入及 USB 模块。内存桌面不挂载状态文件系统、不启用网络、不启动推理，断电会丢失任务与回执。Edge 裁剪独立桌面入口、界面包、图形资源、键盘模块及模型客户端。共用内核仍可能具备内置控制台支持。

## State admission / 状态卷准入

The isolated lab supplies one writable virtual `/dev/vda` per role. The device must report serial `paos-assist-60`, 65536 sectors and ext4 label `PAOSSTATE`. PID 1 rejects multiple controllers, missing or mismatched media and incomplete first boots. A failed admission never retries in RAM. PID 1 neither formats a device nor searches physical storage. The builder omits SATA, NVMe, SCSI disk and USB storage modules. These checks rely on a trusted virtual machine and trusted host provisioning.

隔离实验给每个角色配一块可写虚拟 `/dev/vda`。要求序列号为 `paos-assist-60`，大小为 65536 个扇区，使用卷标为 `PAOSSTATE` 的 ext4。多个控制器、缺失或不匹配的介质、首次初始化不完整都会停止启动。准入失败不会改用内存模式。初始进程不格式化设备，也不搜索物理存储。构建器排除 SATA、NVMe、SCSI 磁盘及 USB 存储模块。检查依赖可信虚拟机和可信宿主预置流程。

1. Inspect `/persist` read-only with journal replay disabled. Require root-owned `enroll/` mode 0700, a matching newline-terminated `role` and exactly four credential files, `ca.crt`, `peer.crt`, `peer.key`, `pins.json`. Each file must be root-owned, 0600, regular, single-linked and 1–8192 bytes. Copy only the four credentials into private tmpfs. / 首次只读挂载 `/persist`，禁止日志回放。要求 `enroll/` 归 root、权限 0700，`role` 与固定角色匹配并以换行结尾，凭据严格限定为上述四份。每个文件须由 root 持有，权限 0600，普通文件、单链接，大小 1 至 8192 字节。只将四份凭据复制到私有内存盘。
2. Remount writable with `nosuid,nodev,noexec`. Revalidate markers and compare credentials after replay. Fresh volumes have the `PAOS-ASSIST-60` seed and an empty `users/` directory owned by UID/GID 1101 with mode 0700. Create private `session/`, bind `.resident-role`, rename the seed to `PAOS-RESIDENT-90` and sync. Subsequent boots require the complete consumed layout. Edge always requires empty `users/`. / 使用 `nosuid,nodev,noexec` 重新可写挂载。日志恢复后复核标记并逐字节比对凭据。新卷包含初始标记与空的 `users/`，目录属主为 1101:1101、权限 0700。创建私有 `session/`，绑定角色，改名为已消耗标记并同步。后续启动要求完整的已初始化布局。Edge 还要求 `users/` 始终为空。
3. Configure the private link and launch `distribution.unified.guest` as UID/GID 1101 with no supplementary groups, no capability bounding set and no privilege gain. The [controller](guest.py) rechecks device identity before service startup. Full and Edge use 10.77.0.11 and 10.77.0.13 on an isolated segment. / 配置私有链路，以 1101:1101 运行统一来宾，清空附加组与能力边界集并禁止提权。[控制器](guest.py)在启动服务前复核设备身份。Full 与 Edge 在隔离网段分别使用 10.77.0.11 和 10.77.0.13。

The boot images are unsigned. This workflow verifies emulation. Real PC USB boot, firmware behavior, Secure Boot, disk safety and hardware recovery need separate authorization and evidence. Keep state volumes and keys private.

引导镜像未签名。此流程验证仿真行为。普通电脑实机 U 盘启动、固件行为、安全启动、磁盘安全及硬件恢复均需另行授权和取证。请妥善保管状态卷和密钥。
