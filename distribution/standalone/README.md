# PAOS PC Live · Independent boot / 独立启动

[Build and reproduce / 构建复验](IMAGE.md) · [Screen and input / 显示与输入](PANEL.md) · [Design / 设计](../../spec/adr/ADR-043-independent-boot.md)

![Actual QEMU frame / 实际仿真画面](../../assets/paos-standalone.png)

Use 1 and 2 to switch pages. Enter starts a new local Core task and Q requests poweroff. Release each key before the next screen. An unusable keyboard, including a failed neutral-state check when rearming input, leaves the session read-only until restart. The virtual test harness stops the no-keyboard case. There is no unattended shutdown timer.

按 1、2 切页，回车发起一次核心任务，Q 请求关机。下一屏出现前请松开按键。无可用键盘或重新启用输入时未通过中性状态检查，会使本次会话保持只读直至重启。无键盘场景由仿真程序停止，系统不定时自动关机。

The removable build is unsigned and RAM-only. It deliberately omits the lab identity injector, remote model, peer and state disks. Use the separate [persistent lab](../resident/DURABLE.md) for device recovery. No physical boot or installation claim.

可移动版本未签名，仅在内存运行，不加载实验身份注入器、远端模型、对端或状态盘。设备恢复使用单独的[持久实验](../resident/DURABLE.md)。尚未验证实机启动和安装。
