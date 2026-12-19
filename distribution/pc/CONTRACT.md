# PAOS Live · PC integration contract / PC 集成约定

[Acceptance plan and limits / 验收计划与边界](../../docs/PAOS-LIVE-ROADMAP.md) · [Interface / 接口](live.h)

## English

* **System page.** Key 4 invokes only `/bin/paos pc-status` under the guest account. The fixed ASCII response reports non-loopback interfaces, mounts with nonzero major number, swap entries and configured /state tmpfs KiB. It contains no device names or addresses. Treat invalid or incomplete output as unavailable. R repeats the read. L and T reuse the snapshot.
* **Confirmation.** A suggestion grants no read. Input queued on a local Linux terminal when the prompt finishes rendering invalidates the pending choice. A standalone Q can still shut down. After a rejected repeat, use 0 before A. The existing deadline starts at A. Terminal bytes cannot establish when a physical key was released.

This is an internal agreement for the PC experiment. The 118 system CTS cases remain unrun. The existing two lab architectures keep their own boot paths.

* **Build.** CI uses a pinned Debian snapshot for build tools, kernel and drivers. From the source root run `bash distribution/pc/build.sh /out /inputs/paos` offline as an unprivileged user. Only write ordinary files in the new output and scratch directories. Produce `paos-live-x86_64.img` (raw GPT, FAT32 ESP, removable UEFI x64 path, kernel, RAM root), a component manifest and checksums. Two clean runs with identical inputs must match. No signing or physical media operations.
* **Session.** PID 1 initializes RAM state and starts `/bin/sessiond`. Link `sessiond.c` with `query.c` and `PAOS_QUERY`. Build the console from `guest.c` with `PAOS_SESSION` and `PAOS_QUERY`, plus `ui.c` and `PAOS_GUI` for graphics. Both binaries use [session.h](session.h). The launcher starts only `/bin/guest`. Keep the reviewed Rust CLI at `/bin/paos`. No shell, dynamic command strings or external listener. The UI accepts input only after dropping privileges. Use zeroed data until an explicit read from the guest.
* **Lifetime.** The unprivileged worker keeps one ledger for eight launches per boot. Each UI receives a new private channel. An abandoned confirmation cannot carry over. If the worker fails, block further launches and keep manual views available. The launcher pairs a one-byte notice with the UI exit status. `x` with 65 restarts the UI and `q` with 64 permits shutdown. Other exits, including 0 and signals, trigger a delayed text restart.
* **Input.** 0 home, 1 device, 2 tasks, 3 services, 4 system, R refresh, L language, T text fallback, X restart UI, Q power off. A asks “Show memory usage”, Y confirms, N cancels. In the A flow, show a suggestion and require confirmation before a new read. On the live terminal, L, T or X at the prompt cancels the pending question. Returning to device details in the same UI keeps the sample until explicit refresh.
* **Restart check.** Review `session_probe.log` separately in CI. Check that `PC RESTART` precedes `PC SESSION` and the next `PC READY`. The worker PID stays fixed, the generation increases, and restarting the UI cannot restore credits. Keep the original PC archive layout unchanged.
* **Evidence.** Use [ci.sh](ci.sh) for the full set including no_uart.py and system_probe.py. For the original path alone, run `python3 -B distribution/pc/boot_test.py /out` with read-only inputs and writable /out/evidence. Require fresh firmware variables, USB mass storage, keyboard events, framebuffer screenshots, bounded logs and controlled shutdown. No direct kernel argument for USB acceptance. Isolate negative controls and independent rescue. Keep physical activation blocked and untested.

## 简体中文

* **系统页。** 按 4 仅以访客账户执行 `/bin/paos pc-status`。固定 ASCII 回包依次给出非回环接口数、主设备号非零的挂载记录数、交换项和 /state 内存卷配置容量（KiB）。不返回设备名或地址。输出异常或不完整时显示不可用。R 重新读取，L 和 T 复用原快照。
* **确认。** 建议本身没有读取权限。在本地 Linux 终端绘制完确认提示时，已有排队输入会使本次选择失效。单独 Q 仍可关机。连发被拒后先按 0，再按 A。原有时限从按下 A 开始。终端字节不能证明实体按键的松开时间。

本约定仅用于 PC 实验内部集成。118 项系统 CTS 均未运行。两种实验室架构继续使用各自的启动流程。

* **构建。** CI 使用固定 Debian 快照提供构建工具、内核和驱动。在源码根目录以普通用户离线运行 `bash distribution/pc/build.sh /out /inputs/paos`。只在新建输出目录和临时目录写入普通文件。产出原始磁盘镜像 `paos-live-x86_64.img`、组件清单和校验值。镜像包含 GPT、FAT32 系统分区、UEFI x64 可移动介质入口、内核和内存根文件系统。相同输入的两次干净构建必须一致。禁止签名和实物写盘。
* **会话。** PID 1 初始化内存状态并启动 `/bin/sessiond`。启用 `PAOS_QUERY`，将 `sessiond.c` 与 `query.c` 链接。控制台由 `guest.c` 启用 `PAOS_SESSION` 和 `PAOS_QUERY` 编译，图形版再加入 `ui.c` 和 `PAOS_GUI`。两个程序共用 [session.h](session.h)。启动器只启动 `/bin/guest`。已审核的 Rust 程序放在 `/bin/paos`。禁止开放命令行、动态拼接命令或对外监听。界面降权后才接收输入。采样来自访客系统，首次显式读取前使用零初始化数据。
* **生命周期。** 低权后台服务在本次开机期间共用一份账本，最多派发八次。每代界面使用新的私有通道。未决确认不能跨代生效。服务失效后禁止继续派发，保留手动浏览。启动器同时检查单字节通知和界面退出码。`x` 配合 65 重启界面，`q` 配合 64 才允许关机。其他退出情况包括 0 和信号终止，均稍候重启至文本模式。
* **输入。** 0 主页，1 设备，2 任务，3 服务，4 系统，R 刷新，L 语言，T 文本回退，X 重启界面，Q 关机。A 选择“显示内存使用情况”，Y 确认，N 取消。通过 A 提问时，先展示建议，仅在授权并确认后采样一次。实际终端的确认页按 L、T 或 X 均取消待确认请求。在同一界面中返回设备详情时沿用同一快照，直至显式刷新。
* **重启验收。** 在 CI 中单独检查 `session_probe.log`。确认 `PC RESTART`、`PC SESSION` 和下一次 `PC READY` 依次出现。服务进程号保持不变，界面代次递增，重启界面不能补充额度。原 PC 归档结构保持不变。
* **证据。** 完整流程使用 [ci.sh](ci.sh)，包括 no_uart.py 和 system_probe.py。单独核验原始路径时运行 `python3 -B distribution/pc/boot_test.py /out`，只读挂载输入，可写目录为 /out/evidence。使用全新固件变量、USB 存储设备、键盘事件、帧缓冲截图、有限日志和受控关机。USB 验收禁止直接加载内核。反例与独立救援分开验证。实机仍禁止激活且未测试。
