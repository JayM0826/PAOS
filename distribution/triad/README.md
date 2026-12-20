# PAOS · Three boots, one task / 三种规格，一项任务

[Build / 统一构建](BUILD.md) · [Run / 联合启动](RUN.md) · [Protocol / 串口时序](WIRE.md) · [Design / 设计](../../spec/adr/ADR-039-triad.md) · [Evidence / 实测](https://github.com/JayM0826/PAOS/issues/267)

Can an edge controller finish a delegated task after the computer switches off? Start three isolated emulators. Full asks Edge to control a simulated light, then powers off. Micro reports 12 lux. Edge compares the reading with the 30 lux threshold and waits for Micro to confirm the simulated change. After a fresh boot, Full retrieves the result without repeating the action.

电脑关机后，边缘控制器还能完成已接收的任务吗？启动三台隔离的仿真设备。Full 委托 Edge 控制模拟灯，随后关机。Micro 报告 12 勒克斯。Edge 将读数与 30 勒克斯的阈值比较，等待 Micro 确认模拟灯已点亮。Full 再次开机，只取回结果，整个过程只执行一次开灯动作。

| Profile / 规格 | Independent start / 独立启动 | Responsibility / 本次职责 |
|---|---|---|
| [Full](full/README.md) | x86-64 q35 · GRUB UEFI · `full.img` | Local Rust Core grant and receipt lookup / 本机 Rust Core 授权与回执查询 |
| [Edge](edge/README.md) | ARM64 virt · `Image` + `edge.cpio.gz` | Headless threshold decision and in-memory reconciliation / 无屏判断和内存对账 |
| [Micro](micro/README.md) | Cortex-M3 MPS2 · `micro.elf` | Simulated light sensor and actuator / 模拟光照传感与执行 |

Full and Edge build [Linux from source](kernel/README.md) with different board settings. A separate [ESP32-S3 check](rtos/README.md) boots the same Micro command handler on ESP-IDF/FreeRTOS and Zephyr. Only the Cortex-M3 firmware takes part in the three-guest run.

Full 和 Edge 从同一份 [Linux 源码](kernel/README.md)按板型分别编译。[ESP32-S3 单独验证](rtos/README.md)在 ESP-IDF/FreeRTOS 与 Zephyr 上启动相同的 Micro 指令处理程序。三机联验采用 Cortex-M3 固件。

## Evidence boundary / 验证边界

The relay uses private emulator pipes. Edge must stay powered and within the session limit. Full uses a new local database on each boot. No network authentication, cross-boot Edge durability, physical compatibility or live model inference is claimed. The existing [network](../fabric/README.md), [desktop](../assistant/README.md) and [recovery](../continuity/README.md) tests remain separate.

中继使用仿真器私有管道，Edge 须持续运行且在会话时限内。Full 每次启动都使用新的本地数据库。本实验不验证网络认证、Edge 自身重启后的持久性、实物兼容性或真实模型推理。现有[网络](../fabric/README.md)、[桌面](../assistant/README.md)和[恢复](../continuity/README.md)分别验证。

## View a completed run / 查看已完成的联验

After [building](BUILD.md), keep the manifest digest outside the image directory. Run the following commands in the same shell. Open `report.html` locally. The bilingual view checks the expected seven boots and frame order. It displays reported hashes. Verify the actual files separately and protect the original logs.

按[构建说明](BUILD.md)生成镜像后，另存清单摘要，在同一终端执行下列命令。本地打开 `report.html` 即可查看双语记录。页面生成器检查七次启动和消息顺序，展示报告里的摘要。产物完整性需另行核验，原始日志须妥善保管。

```sh
python3 -B -m distribution.triad verify "$work/system" --profile all --sha256 "$pin"
python3 -B -m distribution.triad.run "$work/system" --sha256 "$pin" > "$work/report.json"
python3 -B -m distribution.triad.view "$work/report.json" --sha256 "$pin" > "$work/report.html"
```
