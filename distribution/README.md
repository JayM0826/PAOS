# PAOS independent boot lab

WP-060 exercises the Linux PILOT-001 mock on an x86_64 QEMU guest. QEMU directly boots a Debian cloud kernel and a small initramfs. BusyBox PID 1 mounts a dedicated virtual ext4 disk and starts PAOS commands under an ordinary guest account. The virtual machine has no network device.

1. The first boot creates the pilot database, issues one grant and records a simulated temperature receipt on the virtual disk. The fixture stops PAOS and unmounts the disk before shutdown.
2. The second boot uses the same disk and a new kernel boot ID. It retrieves the original receipt without a second quota charge, revokes the grant and verifies the next attempt is denied. A host-side checker compares both transcripts and verifies the audit sequence.
3. A separate pair repeats the test on a fresh disk with an abrupt virtual power cut after the first receipt. The guest signals the cut point with its daemon running and a nonempty SQLite WAL. The host kills the QEMU process with SIGKILL, waits for its exit and boots a new guest with the same disk. This guest uses a new private socket pathname, since a crashed process may leave the original socket behind.

The [QEMU workflow](../.github/workflows/qemu-boot.yml) has the exact build and run commands. On an x86_64 Linux development machine, run them from the repository root with the pinned Rust toolchain, a C compiler, util-linux (`setpriv`), Docker and Python 3. Set `RUNNER_TEMP` to a new temporary directory and `GITHUB_SHA` to the checked-out commit. The workflow records four serial logs, guest kernel and tool versions, build inputs and checksums. It uploads evidence files only. The image packages follow Debian Trixie updates, so reruns may use different package versions.

These runs cover parts of CTS-038 (REQ-038 and REQ-039) and CTS-049 (REQ-045). Pending storage cases include interruption before commit and nearly full storage. Physical power loss and ARM boards require hardware tests. A distributable image, reproducible package inputs, update and rollback, and security review are open work under G6.

---

# PAOS 独立启动实验

WP-060 在 x86_64 QEMU 虚拟机中运行 Linux PILOT-001 模拟试点。QEMU 直接启动 Debian 云内核和一个小型 initramfs。BusyBox 作为 PID 1 挂载专用的 ext4 虚拟磁盘，再以普通访客账户运行 PAOS 命令。虚拟机没有网络设备。

1. 首次启动创建试点数据库、签发一份授权，并把模拟温度回执写入虚拟磁盘。关机前停止 PAOS 并卸载磁盘。
2. 再次启动复用同一块虚拟磁盘，读取新的内核启动 ID，取回原回执且配额只扣一次。撤销授权后，再次调用须被拒绝。宿主侧检查程序比对两次串口日志，并核对审计事件顺序。
3. 使用另一块空白磁盘重复两次启动，第一次收到回执后模拟突然断电。虚拟机在后台仍运行、SQLite WAL 非空时发出就绪信号。宿主用 SIGKILL 结束 QEMU 进程，等待进程退出，再复用同一磁盘启动虚拟机。恢复时使用新的私有套接字路径，因为异常退出可能留下原路径。

[QEMU 工作流](../.github/workflows/qemu-boot.yml) 提供完整的构建和执行命令。在 x86_64 Linux 开发机上，从仓库根目录运行这些命令，使用仓库锁定的 Rust 工具链、C 编译器、util-linux（`setpriv`）、Docker 和 Python 3。将 `RUNNER_TEMP` 设为新建的临时目录，将 `GITHUB_SHA` 设为当前提交。工作流保留四次启动的串口日志、虚拟机内核和工具版本、构建输入及校验和，仅上传证据文件。镜像依赖包跟随 Debian Trixie 更新，各次运行的软件包版本可能不同。

这些实验覆盖 CTS-038（REQ-038、REQ-039）和 CTS-049（REQ-045）的一部分。存储实验还要覆盖提交前中断和接近满盘的情况。物理断电和 ARM 板仍需实物测试。可分发镜像、可复现的软件包输入、更新与回滚及安全审查仍属于 G6 后续工作。
