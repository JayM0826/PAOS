# First physical port review / 首轮实机移植评审

2026-12-18 · G6 · WP-062 · REQ-089/090 · CTS-100/101 · [ADR-028](../../spec/adr/ADR-028-open-hardware.md) · [Batch 4 / 第四批](https://github.com/JayM0826/PAOS/issues/140)

**Desktop first, subject to availability.** Review an existing x86_64 UEFI PC first. The NUC below is a concrete example with a documented board identifier and a recovery menu. The current lab already exercises an x86_64 EFI loader. A Raspberry Pi 5 needs a separate boot layout. Both examples are unselected. No purchase, hardware operation or firmware change is requested. `physical_evidence=not_run`, `activation_allowed=false`.

**优先评审已有的 x86_64 UEFI 电脑。** 下方 NUC 仅作具体样例，厂商资料可核对主板标识和恢复菜单。现有实验已经覆盖 x86_64 EFI 加载程序，树莓派 5 则需要单独设计启动布局。两款设备均未定型。本次无需采购、实机操作或固件修改。实机证据未运行，禁止激活。

Run the [offline PC review](README.md) on the [NUC worksheet](nuc11-review.json) to list the missing revision, firmware, drivers and recovery evidence. Its blocked result cannot qualify this board. / 按[离线电脑评审说明](README.md)检查 [NUC 样表](nuc11-review.json)，列出欠缺的修订号、固件、驱动与恢复证据。此项仍阻塞，不能确认该板卡达标。

## What is known / 已有依据

| Candidate / 候选 | Independent evidence / 外部依据 | PAOS work still required / PAOS 尚需完成 |
|---|---|---|
| Intel NUC 11 Pro Kit NUC11TNKi5 | The [NUC11TN product identification table](https://dlcdnets.asus.com/pub/ASUS/NUC/NUC_11_Pro_Kit/NUC_11_Pro_Kit_NUC11TN_TechProdSpec.pdf?model=NUC11TNKI5#page=5) associates this kit with NUC11TNBi5. [Sections 5.3.1–5.3.2 and Table 22](https://dlcdnets.asus.com/pub/ASUS/NUC/NUC_11_Pro_Kit/NUC_11_Pro_Kit_NUC11TN_TechProdSpec.pdf?model=NUC11TNKI5#page=46) describe the boot selection menu and firmware capsule recovery. / 型号表将该套件对应到 NUC11TNBi5 主板。第 5.3.1–5.3.2 节及表 22 给出了启动选择菜单和固件恢复机制。 | Record the actual board revision and installed firmware, firmware policy, boot medium, storage controller, input and display. Check a PC-specific kernel, driver set, EFI path and trusted boot policy separately. / 核实主板修订号、现有固件及策略、介质、存储控制器、输入与显示。单独核验 PC 内核、驱动、EFI 路径及可信启动策略。 |
| Raspberry Pi 5 Model B | The [bootloader documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#reflash-the-bootloader) covers EEPROM recovery via a separate card. The [kernel guide](https://www.raspberrypi.com/documentation/computers/linux_kernel.html) describes `bcm2712_defconfig`. The [firmware reference](https://www.raspberrypi.com/documentation/computers/config_txt.html#kernel) describes the default `kernel_2712.img` selection. / 官方资料说明了用独立卡恢复 EEPROM 的途径、BCM2712 内核配置以及固件选择默认内核镜像的逻辑。 | Record the exact board revision, memory, EEPROM release and boot order. Review a board-specific support package, firmware files, kernel, DTB, overlays, power, console and storage. / 确认板卡修订号、内存、EEPROM 版本及启动顺序。评审板级支持包、固件文件、内核、设备树及其叠加层、供电、控制台和存储。 |

## Recovery and evidence / 恢复与证据

1. Record a candidate against the physical revision and official documentation. Keep serial numbers, keys and device paths out of public evidence. Reserve separate, known-good recovery media for the operating system. Firmware recovery serves a different purpose and cannot by itself restore data or a trusted PAOS state.
2. Prepare a [separate build target](../targets/) for the board after review. Reuse reviewed source and tests where possible. The [lab ISO](../../distribution/README.md) assumes virtual devices and a separate ext4 state disk. Even a renamed ISO or matching architecture cannot qualify it as a board image. Keep the device's security policy intact.
3. When a board-specific image and independent digest are available, run the [offline preparation check](README.md) against copies outside this repository. Record unresolved drivers, rollback dependencies and blocking risks. The check cannot demonstrate bootability.
4. Require a separate owner decision for the target and physical test plan. Only a later authorized bench run can produce revision-specific evidence for boot, local authorization, trusted input, suspend/resume, interrupted updates and independent recovery. Leave every untested capability open.

1. 依据实物修订号和官方资料记录候选，不在公开证据中包含序列号、密钥或设备路径。单独准备经核实可用的系统恢复介质。固件恢复本身无法恢复数据或可信的 PAOS 状态。
2. 评审后为板卡建立[独立构建目标](../targets/)，按需复用已核验的源代码和测试。[实验镜像](../../distribution/README.md)依赖虚拟设备及单独的 ext4 状态盘。改名或指令集一致都不能把它认定为板卡镜像。保留设备现有安全策略。
3. 取得板卡专用镜像和独立摘要后，使用仓库外的副本运行[离线准备检查](README.md)。列明驱动缺口、回退依赖与阻塞风险。此项检查无法证明可启动。
4. 目标与实机测试方案须另行决定。经授权的后续台架测试才能为具体修订版提供启动、本地授权、可信输入、休眠唤醒、更新中断和独立恢复证据。未测能力保持待验。
