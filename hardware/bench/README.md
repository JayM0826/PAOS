# PAOS · Bench preparation / 实机台架准备

[81–85](../../management/INTEGRATION-81-85.md) · [Review procedure / 硬件评审](../ports/README.md) · [Guest network / 来宾网络](../../distribution/link/README.md)

| Target / 目标 | What to inspect / 可复验内容 | Still required / 仍待核验 |
|---|---|---|
| [PC · Full](pc/README.md) | Dedicated unsigned UEFI diagnostic image, keyboard controls, no-keyboard output and virtual USB write counters / 独立未签名 UEFI 诊断镜像、键盘操作、无键盘画面、虚拟 USB 写入计数 | Boot policy, USB path, input, display and independent recovery on the selected PC / 指定设备的固件策略、USB、输入、显示和独立恢复 |
| [Pi 3B · Edge](pi/README.md) | Candidate volume assembly and readback. Boot the extracted Linux kernel, device tree and probe in QEMU / 候选卷组装与回读，仿真直启取出的内核、设备树与探测程序 | Independently reviewed vendor files and actual power-on boot chain / 独立审核的厂商文件与实际通电启动链 |
| [ESP32-S3 · Micro](micro/README.md) | Pristine firmware and simulated NVS continuity / 空白固件和模拟 NVS 连续性 | Board revision, flash layout, recovery tool, power-cycle behavior and key custody / 板型、闪存布局、恢复工具、真实掉电与密钥托管 |

## Physical acceptance record / 实机验收记录

Keep one private record per target. No physical activation was selected for this batch. Follow the linked procedures before a future session. The following items are a worksheet, never an automatic permission to write media.

为每个目标单独保留私有记录。本批选择实机另验，后续按上述各手册复核。以下是台架核对项，不能自动授权写入介质。

1. Record the approved board revision and role, image and independently verified SHA-256, dedicated disposable media, permitted actions and operator. Keep identifiers out of public evidence. / 记录获准的板型与修订、职责、镜像与独立核验摘要、专用可覆盖介质、操作范围和执行人。公开记录不含设备标识。
2. Demonstrate recovery independently before the test. Preserve existing firmware policy. Stop on a shared recovery dependency, uncertain target, missing input or unexpected write. / 先独立验证恢复路径，保留现有固件策略。恢复依赖重叠、目标不明、输入缺失或意外写入时停止。
3. In a separately authorized bench session record cold start, expected screen or UART, restart and recovery as separate observations. Report failures and missing steps individually. Keep original evidence private. / 另行授权后分别记录冷启动、画面或串口、重启和恢复。逐项记录失败与未测项，原始记录私存。
4. Require an independent reviewer to reconcile the artifact, boot source, evidence and recovery result. An emulator trace, host inventory or user-entered label alone cannot establish a physical pass. / 由独立复核者核对制品、启动来源、记录和恢复结果。仿真轨迹、宿主清单或自填标签均不能单独证明实机通过。
