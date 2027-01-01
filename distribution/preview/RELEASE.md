# Full developer preview · Private candidate / 开发者预览私有候选

## Read-only verification / 只读核验

Use a private extraction on Linux. Keep working directories, sessions and screenshots outside it. In a trusted PAOS source checkout with Python 3.11+ and mtools, compare both expected SHA-256 values against a separately trusted build record. Replace placeholders below. Verify the archive before extraction.

在 Linux 私有目录解包，工作目录、会话和截图保存在包外。使用可信 PAOS 源码、Python 3.11 及以上和 mtools。两个预期 SHA-256 均应来自独立可信的构建记录。先校验压缩包再解包，替换以下占位符。

~~~sh
sha256sum /private/ARCHIVE.tar.gz
python3 -IB distribution/preview/release_check.py /private/bundle --boot-sha256 EXPECTED_BOOT_SHA256
~~~

The verifier checks the extracted file inventory, all manifest entries and hashes, the 192 MiB USB image, protective MBR, both GPT tables and the FAT ESP directory listing. Required paths include EFI/BOOT/BOOTX64.EFI, GRUB configuration, Linux kernel and initrd. It does not execute bundle code or write to a volume. A matching structure cannot establish publisher identity, payload behavior or physical boot. Save the exact commit, CI results, checksums and separate QEMU boot evidence.

检查器核对解包文件集合、清单各项摘要、192 MiB USB 镜像、保护 MBR、主备 GPT 和 FAT 系统分区目录。必须包含 EFI/BOOT/BOOTX64.EFI、GRUB 配置、Linux 内核和初始内存盘。工具不执行包内代码，不写卷。结构一致不能证明发行方身份、程序行为或实机启动。保存精确提交、CI 结果、摘要与单独的 QEMU 启动证据。

## Before public delivery / 公开分发前

- Verify LICENSE, NOTICE and THIRD-PARTY.txt against shipped components. Review exact Linux, GRUB, BusyBox, Python, Wasm runtime, fonts and OVMF firmware versions, redistribution terms, notices and corresponding source delivery. Record reviewer and unresolved items. / 按实际交付内容核对三个声明文件，逐项复核内核、引导器、工具、运行时、字体与固件版本、分发条件、声明及对应源码交付，记录审核人和遗留事项。
- Build from a clean checkout. Verify blank state provenance and exclude keys, operator logs and user volumes. Obtain separate approval for publication and signing. The verifier always reports public_release=false. / 从干净源码构建，验证空白卷来源，排除密钥、操作日志和用户卷。公开与签名须另行授权，核验工具不会放行公开分发。

## Hardware gate / 实机条件

No physical media writes or firmware changes in this procedure. Require explicit approval of a dedicated x86-64 UEFI PC and expendable USB device, verified backups, independent rescue media and a tested return to the original boot path. Confirm firmware compatibility first. Do not assume Secure Boot support. Record firmware mode, display, keyboard, storage, cold boot, clean poweroff and recovery separately. Stop if any target or recovery path is uncertain.

本流程不写实物介质、不改固件。须明确授权专用 x86-64 UEFI 电脑及可覆盖 U 盘，核实备份、独立救援介质和恢复原启动路径的演练。先核对固件兼容性，不假定支持安全启动。分别记录固件模式、显示、键盘、存储、冷启动、正常关机与恢复。如设备或救援路径不明确则停止。
