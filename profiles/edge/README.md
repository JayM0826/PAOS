# Edge · Delegated workflows / 委托工作流规格

[Profile requirements · REQ-005](../../spec/en/PAOS-Architecture-v0.5-en.md#s04) · [规格要求](../../spec/zh/PAOS-Architecture-v0.5-zh.md#s04) · [Full](../full/README.md) · [Micro](../micro/README.md)

Edge requires local execution and recovery of delegated tasks. Collector and lighting controller are example roles. A board type or the absence of a screen cannot establish Edge conformance.

Edge 要求在本地运行和恢复委托任务。采集器、照明控制器是两种角色。仅凭板卡型号或无屏运行无法判定设备符合 Edge 规格。

## Triad · Lighting controller / 照明控制器

[Role · BSP · Boot files / 角色、板级支持与启动文件](../../distribution/triad/build.py) · `controller` · `virt` · `Image` + `edge.cpio.gz`

In the [three-profile lab](../../distribution/triad/README.md), the [headless ARM64 Linux guest](../../distribution/triad/edge/init.c) accepts one fixed delegation. The harness holds the poll until Full has powered off. Edge checks the light sample against a threshold of 30, requests simulated lighting below that threshold, and keeps the acknowledged result in RAM for a returning Full guest.

在[三规格实验](../../distribution/triad/README.md)中，[无屏 ARM64 Linux 访客](../../distribution/triad/edge/init.c)接受一项固定委托。实验程序等 Full 关机后才转交采样请求。Edge 比较光照读数和阈值 30，低于阈值时请求模拟开灯，收到确认后将结果保存在内存中，供重新启动的 Full 查询。

The receipt is lost on an Edge restart. Durable local recovery, general workflow execution, authenticated links in this fixture and physical ARM board qualification remain open.

Edge 自身重启会丢失回执。本地持久恢复、通用工作流、此实验中的链路认证和真实 ARM 板卡适配仍待验证。

## Earlier experiments / 既有实验

[Forge](../../distribution/forge/PROFILES.md) selects an x86_64 collector. [Constellation](../../distribution/constellation/README.md) samples guest memory on request. [Fabric](../../distribution/fabric/README.md) verifies the classification and relays a status to the Micro indicator over UART. Those builds remain independent of the ARM64 lighting experiment.

[Forge](../../distribution/forge/PROFILES.md)可选 x86_64 采集节点。[Constellation](../../distribution/constellation/README.md)按请求采集访客内存数据。[Fabric](../../distribution/fabric/README.md)复核分级结果，通过串口转发状态给 Micro 指示器。这些构建与 ARM64 照明实验相互独立。
