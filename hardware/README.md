# PAOS hardware compatibility and PAOS ONE / 现有硬件适配与自有整机

[81–85 · Board-specific candidate images and recovery checklist / 板级候选镜像与救援清单](bench/README.md) · [Full](bench/pc/README.md) · [Edge](bench/pi/README.md) · [Micro](bench/micro/README.md)

[Full · UEFI](probe/README.md) · [Edge · Raspberry Pi 3B](armboard/README.md) · [Micro · ESP32-S3](../distribution/triad/rtos/README.md) · [Autonomy / 自治实验](../distribution/autonomy/README.md)

Read the board-specific limits before interpreting a result. Controller discovery, emulated boot and physical qualification are separate milestones. / 请先阅读各板型的验证边界。发现控制器、仿真启动和真实设备验收分别记录。

[WP-062 offline port preparation / 实机移植离线准备](ports/README.md) · Check a candidate description and local image digest before bench review. / 台架评审前核对候选设备描述和本地镜像摘要。

[中文](#zh) · [Draft v0.5](../spec/en/PAOS-Architecture-v0.5-en.md#s40) · [ADR-028](../spec/adr/ADR-028-open-hardware.md) · [Boot lab](../distribution/README.md)

**Boot PAOS directly on hardware people already own.** The product is a PAOS image or firmware. A bootloader starts its kernel and system services or a linked firmware build. No installed host OS, container, virtual machine or app is required. The Linux pilot tests the local mock during development. Both architecture boot results come from QEMU. No physical model has qualified yet.

## Where to start

| Candidate | First useful test | Evidence still needed |
| --- | --- | --- |
| Desktop, laptop, mini PC, server or NAS | Build a native image with the needed storage and network drivers. Omit a desktop UI on a headless target only if trusted controls remain available as required | Test boot, local authority, persistence and recovery without starting another OS |
| Existing x86_64 PC with a documented boot path | Test independent boot from separate media on a dedicated machine | Record firmware mode and versions, storage, display, input, network, shutdown and recovery |
| Off-the-shelf ARM64 board or computer | Reuse the PC task with a board-specific boot chain and drivers | Record exact revision, firmware, device tree where applicable, BSP, power and recovery. Repeat for each variant |
| Existing microcontrollers and peripherals | Test only the declared Micro or peripheral functions | Verify local control, disconnect and replacement behavior. Keep hardware permissions separate |
| Watch or camera | Select a qualifying Profile and build native firmware or an image with only the necessary modules. Add watch input and wake drivers or a camera sensor and capture controls | Test wake and offline operation on a watch. Verify capture authorization, cutoff and revocation on a camera |
| Locked boot or unavailable essential drivers | Mark native port unsupported until an authorized boot path and required drivers exist | A companion app or network connection cannot qualify a port |

These are candidates. A watch or camera names a build target. Full, Edge and Micro specify behavior. Reuse Core code where it fits. Small firmware can implement the shared contracts in C against the same applicable vectors. Trim optional modules only. Preserve mandatory authorization, revocation, state and local safety behavior even when a model or network is unavailable.

Expand by demand, reusable drivers, documented firmware, a safe recovery path and access to a maintainer with the actual device. Keep common logic in Core and platform interfaces. Reuse drivers across related machines and record the differences for each revision. A shared CPU alone cannot establish compatibility.

### How to report a port

1. Record model and revision, firmware, boot path, image or firmware digest, kernel, build configuration, driver versions, intended Profile and available resources. Exclude secrets and device serial numbers. Identify an independent recovery path before testing an image.
2. Under G6, keep the two virtual runs separate. For WP-062 use the same harmless task on both physical families. Grant access, read once, reboot, replay and verify one receipt and one quota charge. Revoke and check denial. Test recovery on disposable media. Reject a mismatched target before writing.
3. Report each feature with the procedure, evidence, limitations and result. Leave untested cases at `not_run`. Missing optional features return `UNSUPPORTED`. A missing mandatory feature blocks that Profile claim. Disable actions that lack a trusted path. Recheck affected tests after changes.
4. Under WP-070 measure wake latency, energy per task, thermal load, trusted input, capture cutoffs and interrupted update recovery. Independent boot alone cannot qualify any of these.

### Implication for future AI routing

Describe local acceleration, memory and measured performance separately from the intelligence a task needs. A CPU-only PC may still run deterministic tasks. A missing GPU grants no permission to send data elsewhere. Use another device or provider only within explicit authorization and budget. Otherwise defer or report the missing capability. Model scheduling remains a proposal.

## When to focus on our own device

After independent builders reproduce the task and recovery on both physical families, document a recurring shortfall such as wake latency or lack of independent controls. Compare software changes and off-the-shelf accessories with a custom design, including cost and maintenance. Set a measurable target and retest the same workload. Shift primary effort when the evidence justifies it. Keep existing ports and third-party tests open.

**PAOS ONE** is our long-term open desktop reference concept. The following experiments apply to that device only. No part is a purchase requirement or a minimum for an existing port.

| Subsystem | First experiment | What to record before committing to a board |
| --- | --- | --- |
| Compute and storage | Replaceable ARM64 module, 8 GB RAM and 256 GB local storage as test points | Boot chain, board revision, documented drivers, recovery access, write endurance and thermals |
| Carrier and enclosure | External power, removable display and accessible ports | Mechanical drawing, connector identification, power envelope, versioned parts list and alternatives |
| Privacy and consent | Physical microphone disconnect, stop control, separate trusted indication and confirmation | Signal path and failure states, including an unavailable display, stale request and app-generated input |
| Standby | Measure the processor's own wake paths before adding a controller | Idle, sleep, wake latency, missed events and energy per completed task on a fixed workload |
| Extensions | Start with a removable, read-only sensor | Interface limits, driver and firmware provenance, disconnect behavior and new grants after replacement |

A complete hardware release needs editable schematics, PCB and enclosure sources, BOM and alternatives, firmware and drivers, build instructions, test points, revision history and redistribution rights. None of the listed parts is a purchase requirement. No fabrication files, signed images or hardware compatibility badges are issued here.

---

<a id="zh"></a>
## 中文 · 先适配用户已有的设备

**让 PAOS 在用户已有的硬件上直接启动。** 交付物是 PAOS 系统镜像或固件，由启动程序引导内核和系统服务，或启动整体链接的固件。运行时无需预装宿主系统、容器、虚拟机或应用。Linux 原型仅用于开发时测试本地模拟任务。两种架构的启动证据均来自 QEMU，尚无通过验收的实物机型。

### 从哪些设备开始

| 候选设备 | 首先验证什么 | 还需什么证据 |
| --- | --- | --- |
| 台式机、笔记本、迷你电脑、服务器或 NAS | 构建包含对应存储和网络驱动的独立镜像。无屏设备须保留必需的可信控制才可裁剪桌面界面 | 验证无需启动其他操作系统即可启动、执行本地授权、持久化及恢复 |
| 启动方式有文档的 x86_64 电脑 | 在专用测试机上用独立介质验证自主启动 | 记录固件模式与版本、存储、显示、输入、网络、关机和恢复 |
| 市售 ARM64 板卡或电脑 | 使用对应启动链与驱动，复测电脑上的同一任务 | 记录确切修订版、固件、适用的设备树、板级支持包、供电和恢复。变体逐一复测 |
| 已有微控制器和外设 | 仅验证所声明的 Micro 或外设功能 | 核实本地控制、断连与更换行为，单独管理硬件权限 |
| 手表或摄像头 | 选择能满足的运行规格，按需裁剪并构建独立固件或镜像。手表适配输入与唤醒，摄像头适配图像传感器与采集控制 | 手表测试唤醒和离线工作，摄像头验证采集授权、切断及撤权 |
| 启动受限或缺少必需驱动的设备 | 在取得获准的启动路径和必需驱动前标明不支持原生移植 | 配套应用或联网接入不能取得移植认证 |

这些都是候选方向。手表和摄像头是构建目标，Full、Edge 和 Micro 定义运行规格。优先复用核心代码，资源紧张的固件可用 C 实现共享契约并通过同一套适用测试。只裁剪可选组件。即使模型不可用或断网，也要保留规格要求的授权、撤权、状态管理和本地安全行为。

结合用户需求、驱动复用程度、固件文档、恢复条件及真机维护者情况，逐步扩大适配范围。通用逻辑保留在核心与平台接口中。同系列设备复用驱动，逐版记录差异。仅凭处理器相同不能推定兼容。

### 每种设备如何验证

1. 记录型号与修订版、固件、启动路径、镜像或固件摘要、内核、构建配置、驱动版本、目标运行规格和可用资源。排除密钥及设备序列号。测试镜像前确认独立恢复路径。
2. 在 G6 分开记录两种虚拟机结果。WP-062 在两类实机上执行相同的无害任务。授权、读取一次、重启、重放，核实只有一份回执且只扣一次额度。撤权后验证拒绝执行。在专用测试介质上验证恢复。写入前拒绝不匹配的目标。
3. 逐项公布测试步骤、证据、限制及结果。未测用例保留 `not_run`。缺失可选功能时返回 `UNSUPPORTED`。缺少必需功能时不能宣称符合相应运行规格。缺少可信路径则停用依赖它的操作。配置变化后复测受影响的项目。
4. WP-070 实测唤醒时延、单项任务能耗、热负载、可信输入、物理采集切断与更新中断恢复。独立启动成功不能代替这些测试。

### 对后续智能调度的影响

设备声明本地加速器、内存和实测性能，任务另行声明需要的智能能力。只有 CPU 的电脑也可以执行确定性任务。缺少 GPU 不会自动获得数据外发权限。只有用户明确授权且预算允许时才可调用其他设备或厂商，否则延后任务或说明缺少的能力。模型调度仍在方案阶段。

### 何时把重心转向自有整机

独立团队在两类实机上复现任务与恢复流程后，记录反复出现的瓶颈，例如唤醒延迟过长、缺少独立控制。对比软件优化、市售配件和专用设计的收益、成本与维护负担。设定可测目标，并用同一负载复测。有证据支持后再将主要研发资源转向自有整机，继续维护现有移植并向第三方开放测试。

**PAOS ONE** 是长期规划的开放式桌面参考整机。以下实验只适用于该设计。现有设备无需购买这些部件或满足该配置。

| 子系统 | 第一轮实验 | 确定板卡前应记录 |
| --- | --- | --- |
| 计算与存储 | 可更换 ARM64 模组，以 8 GB 内存和 256 GB 本地存储作为验证点 | 启动链、板卡修订版、驱动文档、恢复入口、写入寿命与温升 |
| 底板与外壳 | 外接电源、可换屏幕、便于接入的端口 | 机械图、连接器识别、供电范围、版本化物料清单和替代件 |
| 隐私与确认 | 麦克风物理断开、停止控制、独立可信提示与确认 | 信号路径和故障表现，覆盖屏幕不可用、请求过期和应用模拟按键 |
| 待机 | 先测处理器本身的唤醒路径，再决定是否增加控制器 | 固定负载下的空闲功耗、休眠、唤醒时延、遗漏事件和每项任务能耗 |
| 扩展 | 从可移除的只读传感器开始 | 接口限值、驱动与固件来源、拔出后的行为，以及替换后重新授权 |

完整硬件发布需提供可编辑原理图、PCB 与外壳源文件、物料与替代件、固件与驱动、构建说明、测试点、版本历史和再分发权利。表中的配置不构成采购要求。当前没有发布可用于生产的图纸、签名镜像或硬件兼容认证。
