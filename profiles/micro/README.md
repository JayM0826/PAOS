# Micro · Firmware / 微型固件规格

[Profile requirements · REQ-005](../../spec/en/PAOS-Architecture-v0.5-en.md#s04) · [规格要求](../../spec/zh/PAOS-Architecture-v0.5-zh.md#s04) · [Full](../full/README.md) · [Edge](../edge/README.md)

Micro executes preinstalled capabilities within a firmware boundary. A node can act as a sensor, indicator or actuator. The profile still requires a distinct device identity and scoped permissions even with a gateway.

Micro 在固件边界内执行预装能力。节点可承担传感器、指示器或执行器等角色。即使通过网关通信，规格仍要求设备具备独立身份和限定范围的权限。

## Triad · Simulated lighting / 模拟照明

[Role · BSP · Boot files / 角色、板级支持与启动文件](../../distribution/triad/build.py) · `simulated-lamp` · `mps2-an385` · `micro.elf`

The [three-profile lab](../../distribution/triad/README.md) boots [bare-metal Cortex-M3 firmware](../../distribution/triad/micro/README.md) on QEMU MPS2-AN385. It announces two capabilities, returns a fixed light sample and acknowledges a simulated lamp change. It rejects a change before sampling and repeats the acknowledgment for an identical retry. State lasts one boot. The isolated UART fixture controls no physical outputs.

[三规格实验](../../distribution/triad/README.md)在 QEMU MPS2-AN385 上启动 [Cortex-M3 裸机固件](../../distribution/triad/micro/README.md)。固件声明两项能力，返回固定光照样本，确认模拟开灯。采样前拒绝开灯，重试相同请求时返回原回执。状态只保留到本次启动结束。隔离串口实验不控制物理输出。

## Earlier experiments / 既有实验

[Forge](../../distribution/forge/PROFILES.md) selects a [status indicator](../../distribution/indicator/README.md) used by [Fabric](../../distribution/fabric/README.md). The [BME280 bench](bench/README.md) links the same [C temperature SDK](../../sdk/README.md) into ESP-IDF/FreeRTOS and Zephyr for local read-only sensing. Pairing, authenticated transport, durable replay defense and Micro system acceptance remain open under WP-021 and WP-022.

[Forge](../../distribution/forge/PROFILES.md)可选 [Fabric](../../distribution/fabric/README.md) 使用的[状态指示器](../../distribution/indicator/README.md)。[BME280 台架](bench/README.md)将同一套 [C 温度 SDK](../../sdk/README.md) 链接到 ESP-IDF/FreeRTOS 和 Zephyr，用于本地只读传感。设备配对、认证传输、持久防重放和 Micro 系统验收仍由 WP-021、WP-022 跟踪。
