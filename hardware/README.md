# PAOS ONE · Open reference terminal / 开放参考终端

[中文](#zh) · [Draft v0.4](../spec/en/PAOS-Architecture-v0.4-en.md#s36) · [ADR-028](../spec/adr/ADR-028-open-hardware.md)

**Engineering concept · no validated physical board.** Start with a desk device that can boot independently, ask for one bounded action, remember a receipt across a restart and respect revocation. Use fictional tasks until an actual service and confirmation path have passed review.

| Subsystem | First experiment | What to record before committing to a board |
| --- | --- | --- |
| Compute and storage | Replaceable ARM64 module, 8 GB RAM and 256 GB local storage as test points | Boot chain, board revision, documented drivers, recovery access, write endurance and thermals |
| Carrier and enclosure | External power, removable display and accessible ports | Mechanical drawing, connector identification, power envelope, versioned parts list and alternatives |
| Privacy and consent | Physical microphone disconnect, stop control, separate trusted indication and confirmation | Signal path and failure states, including an unavailable display, stale request and app-generated input |
| Standby | Measure the processor's own wake paths before adding a controller | Idle, sleep, wake latency, missed events and energy per completed task on a fixed workload |
| Extensions | Start with a removable, read-only sensor | Interface limits, driver and firmware provenance, disconnect behavior and new grants after replacement |

### Build order

1. **G6 / WP-060–062** — Exercise both existing [virtual boot targets](../distribution/README.md). Link each lab image to its build inputs and recorded guest evidence. A generic ARM64 VM cannot qualify an ARM board.
2. **G6 / WP-062** — Select an actual module and evaluation carrier after checking driver maintenance and recovery access. Capture cold boot, storage, display, audio and safe shutdown on that exact revision. Keep a recovery path independent of the candidate image.
3. **G7 / WP-070** — Measure suspend, wake and offline resume. Prototype physical controls. Run a power interruption and rollback campaign on disposable test devices before enabling unattended updates.
4. **Independent build** — Have another team recreate the image and adapt a second carrier. Publish changes, capability limits, license inventory and evidence for each variant. Identify unsupported features explicitly.

A complete hardware release needs editable schematics, PCB and enclosure sources, BOM and alternatives, firmware and drivers, build instructions, test points, revision history and redistribution rights. None of the listed parts is a purchase requirement. No fabrication files, signed images or hardware compatibility badges are issued here.

---

<a id="zh"></a>
## 中文 · 第一代样机

**工程概念，尚无通过验证的实物板卡。** 首先做一台可独立启动的桌面设备。让用户确认一项范围明确的操作，重启后可查回执，撤权后拒绝再次执行。真实服务与确认路径通过评审前，任务使用虚构数据。

| 子系统 | 第一轮实验 | 确定板卡前应记录 |
| --- | --- | --- |
| 计算与存储 | 可更换 ARM64 模组，以 8 GB 内存和 256 GB 本地存储作为验证点 | 启动链、板卡修订版、驱动文档、恢复入口、写入寿命与温升 |
| 底板与外壳 | 外接电源、可换屏幕、便于接入的端口 | 机械图、连接器识别、供电范围、版本化物料清单和替代件 |
| 隐私与确认 | 麦克风物理断开、停止控制、独立可信提示与确认 | 信号路径和故障表现，覆盖屏幕不可用、请求过期和应用模拟按键 |
| 待机 | 先测处理器本身的唤醒路径，再决定是否增加控制器 | 固定负载下的空闲功耗、休眠、唤醒时延、遗漏事件和每项任务能耗 |
| 扩展 | 从可移除的只读传感器开始 | 接口限值、驱动与固件来源、拔出后的行为，以及替换后重新授权 |

### 开发顺序

1. **G6 / WP-060–062** — 使用现有[两种虚拟启动目标](../distribution/README.md)验证镜像、构建输入和虚拟机记录之间的关系。通用 ARM64 虚拟机无法证明具体 ARM 板卡已适配。
2. **G6 / WP-062** — 核对驱动维护和恢复入口后选实际模组与评估底板。按确切修订版记录冷启动、存储、显示、音频与安全关机结果。保留独立于待测镜像的恢复路径。
3. **G7 / WP-070** — 测量休眠、唤醒和离线恢复，验证物理控制。在专用测试设备上完成掉电和回退实验，再考虑无人值守更新。
4. **独立复现** — 由另一团队复现镜像、移植第二块底板，逐版公开改动、能力限制、许可清单和证据，标清不支持的特性。

完整硬件发布需提供可编辑原理图、PCB 与外壳源文件、物料与替代件、固件与驱动、构建说明、测试点、版本历史和再分发权利。表中的配置不构成采购要求。当前没有发布可用于生产的图纸、签名镜像或硬件兼容认证。
