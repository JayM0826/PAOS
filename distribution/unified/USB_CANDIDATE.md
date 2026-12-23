# Full PC USB candidate file / Full PC USB 候选镜像文件

[Exporter / 导出器](usb_candidate.py) · [Tests / 测试](test_usb_candidate.py) · [PC preflight / PC 预检](PC_PREFLIGHT.md) · [Boot path / 引导路径](IMAGE.md)

## Offline preparation / 离线准备

Use the trusted Linux builder, matching checkout and dependencies described in [PC preflight](PC_PREFLIGHT.md). Work as an ordinary user with exclusive control of a stopped bundle and local scratch storage. Retain the manifest SHA-256 separately at build time. The bundle must include Full. Keep scratch storage outside the bundle, repository and state trees. Use a private, user-owned 0700 parent with room for 192 MiB, hard links and directory fsync. Do not use removable media, mounted shares or device paths. Path checks cannot establish the backing storage of a mount or defeat a hostile same-user writer.

使用 [PC 预检](PC_PREFLIGHT.md)规定的可信 Linux 构建环境、同版源码和依赖。以普通用户身份独占已停止写入的制品及本地临时空间。制品须含 Full，构建时另存清单的 SHA-256。临时空间须位于制品、仓库和状态目录之外。父目录须归当前用户所有，权限为 0700，至少留出 192 MiB，并支持硬链接与目录同步。禁止使用可移动介质、挂载共享目录或设备路径。路径检查无法确定挂载点背后的存储类型，也无法抵御同用户恶意并发写入。

Set `bundle` to the absolute bundle path and `pin` to the independently retained digest. Use a fresh absolute `out` directory name. The first command creates only a private temporary parent. Export creates the directory and one image file. Verification needs the original bundle and does not export anything.

将 `bundle` 设为制品绝对路径，`pin` 设为独立保留的摘要。为 `out` 指定尚不存在的绝对目录名。第一条命令仅新建私有临时父目录。导出会新建目录和一个镜像文件。复验需要原制品，且不会导出文件。

~~~bash
scratch=$(mktemp -d /tmp/paos-review.XXXXXXXX) || exit 1
out="$scratch/candidate"
python3 -B -m distribution.unified.usb_candidate export "$bundle" "$pin" "$out"
python3 -B -m distribution.unified.usb_candidate verify "$bundle" "$pin" "$out"
python3 -B -W error -m unittest distribution.unified.test_usb_candidate
~~~

Both operations run the complete pinned bundle preflight with the Full profile selected. It checks the ESP, `EFI/BOOT/BOOTX64.EFI` AMD64 application, GRUB commands and desktop role. Export streams the Full image into a new 0600 file, checks its digest, syncs and reopens it. The readback checks the protective MBR, primary and backup GPT and all bytes against the verified image SHA-256. Publication links that inode as `paos-live-x86_64.img` without overwriting another name, then removes the temporary link. Verification repeats readback on the published file. EFI correspondence follows from byte equality with the preflighted image.

两种操作都会以 Full 规格复验整套制品，核对 ESP、`EFI/BOOT/BOOTX64.EFI` 的 AMD64 应用类型、GRUB 指令和桌面角色。导出把 Full 镜像分块写入新建的 0600 文件，核对摘要并同步后重新打开。回读检查保护性 MBR、主备 GPT 和全文件 SHA-256。通过后以硬链接发布为 `paos-live-x86_64.img`，禁止覆盖已有项，然后移除临时链接。复验对正式文件再次回读。EFI 一致性来自镜像与已预检源文件的逐字节等价性。

Only accept exit 0 with `result="verified"` from both commands and matching manifest and image hashes. Retain both JSON records outside the candidate directory. A denial or interruption may leave a directory, `.incomplete` or an unconfirmed image. Quarantine that directory for review and use a fresh destination. A filename alone proves nothing.

仅当两条命令均以 0 退出、返回 `result="verified"` 且清单和镜像摘要分别一致时接受结果。两份 JSON 记录应保存在候选目录之外。拒绝或中断可能留下目录、`.incomplete` 或尚未确认的镜像。隔离该目录待核查，另选新目录。仅凭文件名无法认定成功。

## Read-only bench review / 只读台架核对

1. Record the candidate hashes and expected x86-64 UEFI removable boot path. Compare the intended PC inventory against available firmware, USB controller, display and keyboard compatibility evidence. Mark unknown items untested. / 记录候选摘要与预期的 x86-64 UEFI 可移动介质引导路径。依照已有资料核对目标 PC 的固件、USB 控制器、显示和键盘兼容性。未知项目标为未测。
2. Keep any separately authorized USB-only virtual boot evidence distinct. Full without a virtio block controller uses a RAM-only desktop. The image carries no provisioned state pair. A virtual boot cannot establish physical persistence, controller support or Secure Boot trust. / 单独记录另行授权的纯 USB 虚拟启动证据。无 virtio 块控制器时 Full 使用内存桌面。镜像不含已预置的双端状态卷。虚拟启动不能证明实机持久化、控制器支持或安全启动信任。
3. Stop at review. The fixed 192 MiB GPT layout does not establish suitability for a larger physical disk. No device writes, mount, firmware changes, boot, signing, activation or hardware approval are part of this tool. Both outcomes retain `boot_test="not_run"`, `physical_evidence="not_run"`, `device_write_allowed=false` and `activation_allowed=false`. / 至核对结束即停止。固定 192 MiB 的 GPT 布局无法证明适用于更大的物理磁盘。工具不写设备、不挂载、不改固件、不启动、不签名、不激活，也不授予硬件操作许可。无论结果如何，都保留启动与实机未测、禁止写设备及激活的四项标记。
