# Ordinary PC gaps for Full USB / 普通电脑与 Full USB 的适配差距

[Preflight / 预检](PC_PREFLIGHT.md) · [USB candidate / USB 候选文件](USB_CANDIDATE.md) · [Target / 目标](../../hardware/targets/pc-live-x86_64.json) · [Tests / 单测](test_pc_readiness.py)

Compare a **synthetic** PC description against the interactive Full USB RAM path. This tool verifies the complete pinned bundle with Full selected. It reads no machine inventory, boots no guest and accepts no drive, firmware or installation target. A verified image is evidence about the file only.

用**合成**电脑配置对照 Full USB 内存交互路径。工具选取 Full，复验整套固定摘要的制品。不采集本机配置，不启动来宾，不接收磁盘、固件或安装目标。镜像验证只说明文件情况。

## Run / 使用

Follow the preflight guide for the trusted Linux checkout, unprivileged account, stopped local bundle and independently retained manifest digest. Pass a single inline ASCII JSON object of at most 2,048 characters. Omit serial numbers, paths and identifiers. Unknown keys, duplicate keys and incorrect types are rejected.

按预检指南准备可信 Linux 源码、普通账户、已停止写入的本机制品及独立留存的清单摘要。以一个不超过 2,048 字符的 ASCII JSON 对象直接传参。不要填入序列号、路径或标识符。未知字段、重复字段或错误类型均被拒绝。

~~~bash
python3 -B -m distribution.unified.pc_readiness "$bundle" "$pin" '{}'
profile='{"arch":"x86_64","firmware":"uefi_x64","width":1280,"height":720,"ram_mib":1536,"xhci":true,"existing_policy_trust":null,"independent_media":false}'
python3 -B -m distribution.unified.pc_readiness "$bundle" "$pin" "$profile"
python3 -B -W error -m unittest distribution.unified.test_pc_readiness
~~~

The second example lists independent rescue media as a blocker. Existing policy trust and all omitted items remain unknown. Exit 0 means the comparison ran, even if blockers remain. Exit 1 emits a fixed denial for invalid input or failed verification. The schema is `paos.unified.pc_readiness.v1`. Check each entry in `checks` and the `physical_missing` list.

第二例将缺少独立救援介质列为阻断项。现有策略下的信任关系和其余省略项仍未知。退出码 0 表示完成比较，即使仍有阻断项。输入或核验失败时退出码为 1，输出固定拒绝记录。格式为 `paos.unified.pc_readiness.v1`。逐项检查 `checks` 和 `physical_missing`。

## Synthetic fields / 合成字段

Missing or null means `unknown`. Except for the first four rows, use JSON booleans. True means a declared match and false means blocked for this scenario. A missing keyboard can still allow an idle display. The RAM desktop does not use enrolled state volumes.

缺失或 null 表示 `unknown`。除前四行外均用 JSON 布尔值。true 表示配置声明匹配，false 表示该场景受阻。无键盘仍可能只读显示。内存桌面不使用登记状态卷。

| Input / 输入 | Interpretation / 判定 |
| --- | --- |
| `arch` | `x86_64` matches. `x86`, `arm64`, `other` block. / 仅首项匹配，其余阻断。 |
| `firmware` | `uefi_x64` matches the removable AMD64 loader. `uefi_ia32`, `bios`, `other` block. / 仅首项匹配可移动介质的 AMD64 引导器。 |
| `width`, `height` | Active framebuffer pixels, integers 1–65535. Supported ranges 800–1920 and 600–1080. / 当前帧缓冲像素，整数 1–65535，支持宽 800–1920、高 600–1080。 |
| `ram_mib` | Positive integer below 2³¹. Compare with the [QEMU allocation](../pc/boot_test.py) of 1536 MiB. Physical minimum unknown. / 小于 2³¹ 的正整数。仅对照仿真分配量 1536 MiB，实机最低值未知。 |
| `usb_removable_boot`, `existing_policy_trust` | Removable EFI boot and loader trust under unchanged firmware policy. / 支持可移动 EFI 引导，原固件策略信任该引导器。 |
| `xhci`, `usb_storage`, `usb_hid_keyboard` | Controller, mass storage and keyboard compatibility. / 控制器、大容量存储和键盘兼容性。 |
| `framebuffer_layout` | Compatible [32-bit pixel layout, stride and mapping](../fabric/panel.py). Resolution alone is insufficient. / 32 位像素布局、行跨度及映射符合要求，仅凭分辨率无法判断。 |
| `acpi_poweroff`, `no_virtio_block` | ACPI shutdown and absence of a virtio block controller for [RAM mode](init.sh). / 支持 ACPI 关机，内存模式无 virtio 块控制器。 |
| `independent_media`, `independent_controller`, `independent_loader`, `independent_state` | Rescue must survive failures of candidate media, controller, bootloader and state. / 候选介质、控制器、引导器或状态损坏时仍有独立救援路径。 |
| `shared_firmware_risk_reviewed`, `shared_power_risk_reviewed` | Review common firmware and power failure risks separately. / 分别评估共享固件和供电的共同故障风险。 |

## Physical evidence / 实机证据

Even a complete synthetic match keeps physical use blocked. The checker runs no emulation or boot. Tests use a scaled bundle with ESP readback and firmware substitutes. Separate QEMU results cannot establish driver coverage, Secure Boot trust or recovery on a specific PC. A larger USB drive also needs its own GPT layout review.

合成配置全部匹配时实机仍受阻。检查器不运行仿真或启动。单测采用缩小制品，替代 ESP 回读与固件检查。另行取得的 QEMU 结果不能证明特定电脑的驱动覆盖、安全启动信任或恢复能力。更大容量的 USB 介质还需独立评审 GPT 布局。

Keep existing firmware and disk settings. A separate owner decision must cover the precise PC and medium before any physical trial. Outstanding evidence includes board and driver inventory, loader trust, independent rescue rehearsal, media readback, cold boot and write monitoring. Any unknown prerequisite, changed boot entry, unexplained write or failed rescue keeps the trial blocked.

保持原有固件和磁盘设置。任何实机试验前均须由负责人针对具体电脑和介质另行决定。待补证据包括主板和驱动清单、引导器信任、独立救援演练、介质回读、冷启动和写入监测。前提未知、启动项变化、写入原因不明或救援失败均保持阻断。
