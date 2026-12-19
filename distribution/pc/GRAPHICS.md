# PAOS Live · Guest graphics / 访客图形界面

[PC Live](README.md) · [Console / 控制台](guest.c) · [Renderer / 渲染器](ui.c) · [Screen checks / 画面验收](visual.py)

Batches 24 and 28 · x86_64 UEFI · QEMU q35/TCG · WP-053A · G6 partial / 第 24、28 批 · G6 局部证据

## Keyboard walkthrough / 键盘演示

Start at the guest home screen. Give the virtual PC keyboard focus and press one key at a time. Press `L L 1 2 3 1 R T 2 0 Q` to check both languages, reuse a memory sample, refresh it and finish in the text console.

从访客系统首页开始，将键盘焦点切到虚拟电脑。依次单击 `L L 1 2 3 1 R T 2 0 Q`，检查中英文切换、内存快照复用与刷新，最后从文本控制台关机。

| Key / 按键 | Guest action | 访客操作 |
| --- | --- | --- |
| `0` | Return home. | 回到首页。 |
| `1` | Open Device. The first visit reads guest memory. Returning keeps the sample. | 打开设备页。首次读取访客内存，返回时沿用快照。 |
| `2` | Show the visible process count and console PID. | 查看可见进程数和控制台进程号。 |
| `3` | Check the console, PID 1 and whether `/bin/paos` is executable. | 查看控制台、初始化进程以及 `/bin/paos` 是否可执行。 |
| `4` | Since batch 28, read four system values through the restricted Rust command. Failure clears old readings. | 自第 28 批起，通过受限 Rust 命令读取四项系统数据。读取失败会清除旧值。 |
| `R` | Refresh the current data page. | 刷新当前数据页。 |
| `L` | Switch between English and Chinese in graphics mode. | 在图形界面切换中英文。 |
| `T` | Leave graphics for the rest of this session. Keep the current sample. | 本次会话切至文本模式，保留当前快照。 |
| `Q` | Request an orderly guest shutdown. | 请求访客系统正常关机。 |

## Display and recovery / 显示与恢复

The renderer uses a 32-bit true-color Linux framebuffer, 800–1920 pixels wide and 600–1080 high. The [font builder](font.py) rasterizes printable ASCII and the non-ASCII characters present in `ui.c` from WenQuanYi Micro Hei. Missing glyphs fail the build. The text console uses ASCII.

渲染器使用 Linux 32 位真彩色帧缓冲，宽 800–1920 像素，高 600–1080 像素。[字库生成器](font.py)从文泉驿微米黑提取可打印 ASCII 和 `ui.c` 中的非 ASCII 字符。缺少字形时构建失败。文本控制台使用 ASCII。

If `/dev/fb0` is absent or unsupported, or the renderer fails or times out, the console attempts text mode on `tty1`. Check that `2` and `0` still work. This requires a working text display and keyboard. A blank screen fails acceptance even if the serial log continues.

缺少 `/dev/fb0`、显示格式不支持、渲染失败或超时时，控制台尝试在 `tty1` 恢复文本模式。用 `2` 和 `0` 检查响应。恢复依赖可用的文本显示和键盘。即使串口仍有输出，黑屏也不能通过验收。

## Check one CI archive / 核对同一次 CI 归档

1. **Screen consistency.** In `evidence/`, compare `visual-*.png`, `visual.json` and `main-serial.log`. Switching languages twice restores the original home pixels. Compare the task count, PID, service status and four memory fields with the guest records. Refresh advances the sample ID by one and increases uptime. Total KiB stays fixed and available KiB stays within that total.
2. **Automatic recovery.** The [crash probe](crash_probe.py) links a signal fixture into a separate disposable image. It never presses `T`. In `crash-serial.log`, require `PC TEST RENDER SIGBUS`, `PC TEST REAP SIGBUS` and `PC TEXT` in order. Cross-check `crash.json` and `crash-*.png` for the same sample, continued navigation and shutdown. A console restart fails the probe.

1. **画面一致性。** 在 `evidence/` 下对照 `visual-*.png`、`visual.json` 和 `main-serial.log`。切换语言两次后，首页像素应还原。按访客记录核对任务数、进程号、服务状态和四项内存数据。刷新后快照编号加一，运行时间增加，总内存不变，可用内存在零与总量之间。
2. **自动恢复。** [崩溃探针](crash_probe.py)只在独立的一次性镜像中链接信号注入代码，全程不按 `T`。`crash-serial.log` 中应依次出现 `PC TEST RENDER SIGBUS`、`PC TEST REAP SIGBUS` 和 `PC TEXT`。结合 `crash.json` 与 `crash-*.png` 核对快照保留、后续导航和关机。控制台重启判为失败。

[Run 50486359599](https://github.com/JayM0826/PAOS/actions/runs/50486359599) covers the early fault-image experiment only. Verify each integrated candidate separately. Physical GPU, keyboard and mouse tests remain `not_run`.

[运行 50486359599](https://github.com/JayM0826/PAOS/actions/runs/50486359599) 只对应早期故障镜像实验。集成候选需单独复验。实体显卡、键盘和鼠标均未实测。
