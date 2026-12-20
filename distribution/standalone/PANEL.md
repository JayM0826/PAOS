# PAOS PC Live · 本机桌面 / Local dashboard

## 使用 / Using the keyboard

| 按键 / Key | 操作 | Action |
| --- | --- | --- |
| 1 | 概览。查看可用内存、总量、任务数、本机 Rust Core 和逻辑 CPU 数 | Overview with available and total memory, task count, local Rust Core state and logical CPU count |
| 2 | 硬件。查看 x86-64 UEFI 环境及最近一次读数 | Hardware with the x86-64 UEFI environment and the last sample |
| Enter | 通过 Core 请求一次新的本机内存读数 | Request a fresh local memory measurement through Core |
| Q | 请求关机 | Request power off |

关闭大写锁定，等待画面刷新后单独按下并释放按键。输入来自系统接管的 USB 键盘。按键必须在本帧之后发生，并完成按下、释放及同步。提前输入、连发和过期事件都不能确认一次新任务。未取得有效键盘时，概览页底部会显示只读提示，也不会自动派发任务。

Turn Caps Lock off. Wait for the frame, then press and release one key on the USB keyboard assigned to the system. A complete press, release and synchronization must follow the new frame. Queued, repeated and stale events cannot start a new task. Without a usable keyboard the overview displays a read-only notice and no task is submitted automatically.

## 读数 / Reading the display

首次启动直接读取 Linux 的 `MemAvailable` 与 `MemTotal`，单位换算为整数 MiB。横条显示本次可用内存占总量的比例。逻辑处理器数来自 `os.cpu_count()`。切换页面保留最近读数。按 Enter 后，[控制器](guest.py)核对本机 Rust Core 的任务回执，确认完成后才更新读数与计数。不能完成新读取时保留上一次读数。会话只存在于内存中，关机后历史清空。界面无需联网、模型或其他设备。

The initial snapshot reads Linux `MemAvailable` and `MemTotal`, rounded down to whole MiB. The bar is the available fraction of total memory. The logical CPU count comes from `os.cpu_count()`. Page changes preserve the last sample. After Enter, the [controller](guest.py) checks the local Rust Core receipt before updating the sample and count. A failed reading leaves the last values visible. Session history lives in RAM and disappears on shutdown. The display needs no network, model or peer.

## 核验 / Verification

Linux 构建端使用 Pillow、文泉驿微米黑与[助理绘图组件](../assistant/assets.py)准备双语背景及字形。来宾只用 Python 标准库合成 800×600 或 1200×900 画面。[帧缓冲检查](../fabric/panel.py)限定 32 位真彩色格式、映射范围与 800×600 至 1920×1080 的画布。显示区域居中，边缘保留深色背景。

The Linux builder uses Pillow, WenQuanYi Micro Hei and the [assistant artwork tools](../assistant/assets.py) to prepare bilingual backgrounds and glyphs. The guest composes 800×600 or 1200×900 frames with the Python standard library. [Framebuffer checks](../fabric/panel.py) validate the mapping, 32-bit true color and a canvas between 800×600 and 1920×1080. Frames are centered with dark margins.

```sh
python3 -B -m unittest -v distribution.standalone.test_panel
python3 -B -m distribution.standalone.test_panel "$results"
```

第一条命令使用模拟输入与合成图像。第二条命令在同一版本的构建环境检查现有 QEMU 采集目录。它分别读取 `desktop/guest.log` 和 `readonly/guest.log`，核对五张键盘操作截图和一张只读截图。核验器限定 PNG 的尺寸、格式、文件及解压大小，并按事件重绘逐像素核对。假定单次仿真内总内存和 CPU 配置保持不变。通过表示画面与事件一致。实体键盘兼容性、显示器和实机启动仍需另验。

The first command uses synthetic input and images. The second checks an existing QEMU capture directory in the same build environment. It correlates `desktop/guest.log` and `readonly/guest.log` with five interactive screenshots and one read-only screenshot. The checker bounds PNG dimensions, format, file size and decompression, then compares each pixel with a render reconstructed from events. It assumes stable total memory and CPU configuration within each trial. A pass establishes agreement between frames and events. Physical keyboard compatibility, displays and hardware boot need separate validation.
