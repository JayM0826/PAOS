# Full · Complete system / 完整系统规格

[Profile requirements · REQ-005](../../spec/en/PAOS-Architecture-v0.5-en.md#s04) · [规格要求](../../spec/zh/PAOS-Architecture-v0.5-zh.md#s04) · [Edge](../edge/README.md) · [Micro](../micro/README.md)

Full defines system obligations including task scheduling, service management and trusted consent. A deployment assigns roles such as desktop, headless server or coordinator. Full alone grants no authority over another device.

Full 规定任务调度、服务管理和可信确认等系统要求。部署时可分配桌面、无屏服务器或协调节点等角色。选择 Full 不会自动取得其他设备的控制权。

## Triad · Delegator / 委托发起方

[Role · BSP · Boot files / 角色、板级支持与启动文件](../../distribution/triad/build.py) · `delegator` · `q35` · `full.img`

In the [three-profile lab](../../distribution/triad/README.md), the [x86_64 UEFI guest](../../distribution/triad/full/init.c) uses the Rust Core to check a fixed lighting delegation, then powers off after acceptance. On a new boot it checks a separate fetch action and reads the receipt from Edge. Each boot uses a fresh in-memory database. The trusted serial fixture exercises neither durable Full task recovery nor authenticated device enrollment. Physical PC compatibility and full profile acceptance remain open.

在[三规格实验](../../distribution/triad/README.md)中，[x86_64 UEFI 访客](../../distribution/triad/full/init.c)通过 Rust Core 检查固定照明委托，收到接受回执后关机。再次启动后单独检查查询操作，从 Edge 取回执行结果。每次启动都使用新的内存数据库。受信串口实验未验证 Full 任务持久恢复或设备身份认证。普通电脑实机兼容性和完整规格验收仍待验证。

## Earlier experiments / 既有实验

[Forge](../../distribution/forge/PROFILES.md) selects fixed builds. [Constellation](../../distribution/constellation/README.md) runs separate desktop and server guests with serial relaying. [Fabric](../../distribution/fabric/README.md) boots one disk under several roles and tests discovery and peer authentication on a private virtual network. These paths have separate evidence.

[Forge](../../distribution/forge/PROFILES.md)选择固定构建方案。[Constellation](../../distribution/constellation/README.md)通过串口转发连接独立的桌面和服务器访客。[Fabric](../../distribution/fabric/README.md)以同一磁盘启动不同角色，在隔离虚拟网络验证发现和对端认证。各实验分别记录证据。
