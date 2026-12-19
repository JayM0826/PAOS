# PAOS Live · PC integration contract / PC 集成约定

[Acceptance plan and limits / 验收计划与边界](../../docs/PAOS-LIVE-ROADMAP.md) · [Interface / 接口](live.h)

## English

* **System page.** Key 4 invokes only `/bin/paos pc-status` under the guest account. The fixed ASCII response reports non-loopback interfaces, mounts with nonzero major number, swap entries and configured /state tmpfs KiB. It contains no device names or addresses. Treat invalid or incomplete output as unavailable. R repeats the read. L and T reuse the snapshot.
* **Confirmation.** A suggestion grants no read. Input queued on a local Linux terminal when the prompt finishes rendering invalidates the pending choice. A standalone Q can still shut down. After a rejected repeat, use 0 before A. The existing deadline starts at A. Terminal bytes cannot establish when a physical key was released.

This is an internal agreement for the PC experiment. The 118 system CTS cases remain unrun. The existing two lab architectures keep their own boot paths.

* **Build.** CI uses a pinned Debian snapshot for build tools, kernel and drivers. From the source root run `bash distribution/pc/build.sh /out /inputs/paos` offline as an unprivileged user. Only write ordinary files in the new output and scratch directories. Produce `paos-live-x86_64.img` (raw GPT, FAT32 ESP, removable UEFI x64 path, kernel, RAM root), a component manifest and checksums. Two clean runs with identical inputs must match. No signing or physical media operations.
* **Session.** PID 1 initializes volatile state and the local terminal. Use static C for the restricted guest console, with a separate unprivileged operator. No shell or dynamic command strings. Pass the reviewed Rust CLI as /bin/paos. Compile guest.c with ui.c and PAOS_GUI when present, query.c and PAOS_QUERY when present. Keep manual navigation working on failure. Samples must come from the guest. Use zero-initialized data before the first explicit read.
* **Input.** 0 home, 1 device, 2 tasks, 3 services, 4 system, R refresh, L language, T text fallback, Q power off. A asks “Show memory usage”, Y confirms, N cancels. In the A flow, show a suggestion and require confirmation before a new read. On the live terminal, L or T at the prompt cancels the pending question. Display the same sample on return to device details until explicit refresh.
* **Evidence.** Use [ci.sh](ci.sh) for the full set including no_uart.py and system_probe.py. For the original path alone, run `python3 -B distribution/pc/boot_test.py /out` with read-only inputs and writable /out/evidence. Require fresh firmware variables, USB mass storage, keyboard events, framebuffer screenshots, bounded logs and controlled shutdown. No direct kernel argument for USB acceptance. Isolate negative controls and independent rescue. Keep physical activation blocked and untested.

## 简体中文

* **系统页。** 按 4 仅以访客账户执行 `/bin/paos pc-status`。固定 ASCII 回包依次给出非回环接口数、主设备号非零的挂载记录数、交换项和 /state 内存卷配置容量（KiB）。不返回设备名或地址。输出异常或不完整时显示不可用。R 重新读取，L 和 T 复用原快照。
* **确认。** 建议本身没有读取权限。在本地 Linux 终端绘制完确认提示时，已有排队输入会使本次选择失效。单独 Q 仍可关机。连发被拒后先按 0，再按 A。原有时限从按下 A 开始。终端字节不能证明实体按键的松开时间。

本约定仅用于 PC 实验内部集成。118 项系统 CTS 均未运行。两种实验室架构继续使用各自的启动流程。

* **构建。** CI 使用固定 Debian 快照提供构建工具、内核和驱动。在源码根目录以普通用户离线运行 `bash distribution/pc/build.sh /out /inputs/paos`。只在新建输出目录和临时目录写入普通文件。产出原始磁盘镜像 `paos-live-x86_64.img`、组件清单和校验值。镜像包含 GPT、FAT32 系统分区、UEFI x64 可移动介质入口、内核和内存根文件系统。相同输入的两次干净构建必须一致。禁止签名和实物写盘。
* **会话。** PID 1 初始化易失状态和本地终端。受限控制台使用静态链接的 C 程序，操作者独立降权。禁止开放命令行和动态拼接命令。已审核的 Rust 程序放在 /bin/paos。编译 guest.c 时检测 ui.c 和 query.c，分别启用 PAOS_GUI 和 PAOS_QUERY。失败时仍可手动浏览。采样来自访客系统，首次显式读取前使用零初始化数据。
* **输入。** 0 主页，1 设备，2 任务，3 服务，4 系统，R 刷新，L 语言，T 文本回退，Q 关机。A 选择“显示内存使用情况”，Y 确认，N 取消。通过 A 提问时，先展示建议，仅在授权并确认后采样一次。实际终端的确认页按 L 或 T 均取消待确认请求。返回设备详情时沿用同一快照，直至显式刷新。
* **证据。** 完整流程使用 [ci.sh](ci.sh)，包括 no_uart.py 和 system_probe.py。单独核验原始路径时运行 `python3 -B distribution/pc/boot_test.py /out`，只读挂载输入，可写目录为 /out/evidence。使用全新固件变量、USB 存储设备、键盘事件、帧缓冲截图、有限日志和受控关机。USB 验收禁止直接加载内核。反例与独立救援分开验证。实机仍禁止激活且未测试。
