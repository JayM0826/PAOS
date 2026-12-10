# PAOS independent boot lab

WP-060 exercises the Linux PILOT-001 mock on an x86_64 QEMU guest. Its read-only ISO includes the GRUB bootloader, a Debian cloud kernel and an initramfs with PAOS. QEMU's BIOS boots the ISO from a virtual optical drive. BusyBox PID 1 mounts a separate virtual ext4 disk and starts PAOS commands under an ordinary guest account. The virtual machine has no network device.

1. The first boot creates the pilot database, issues one grant and records a simulated temperature receipt on the virtual disk. The fixture stops PAOS and unmounts the disk before shutdown.
2. The second boot uses the same disk and a new kernel boot ID. It retrieves the original receipt without a second quota charge, revokes the grant and verifies the next attempt is denied. A host-side checker compares both transcripts and verifies the audit sequence.
3. A separate pair uses QEMU's direct Linux boot with a fresh disk and an abrupt virtual power cut after the first receipt. The guest signals the cut point with its daemon running and a nonempty SQLite WAL. The host kills the QEMU process with SIGKILL, waits for its exit and boots a new guest with the same disk. This guest uses a new private socket pathname, since a crashed process may leave the original socket behind.

The [QEMU workflow](../.github/workflows/qemu-boot.yml) has the exact build and run commands. On x86_64 Linux, run them from the repository root with the pinned Rust toolchain, a C compiler, util-linux (`setpriv`), Docker and Python 3. Set `RUNNER_TEMP` to a new temporary directory and `GITHUB_SHA` to the checked-out commit. The build saves `$RUNNER_TEMP/paos-qemu/images/paos-bios.iso`. Use a newly created disposable data disk for the lab, which writes test state and revokes the test grant on the second boot. Public CI uploads four serial logs, the boot catalog, package versions and checksums. The image packages follow Debian Trixie updates, so reruns may use different package versions.

The workflow compiles the locked PAOS binaries in two fresh Cargo target directories. It also rebuilds the initramfs and ISO in separate work directories, using the source commit time for both images. The workflow compares the two initramfs files and the two ISO files byte-for-byte before booting. The evidence includes both sets of checksums. The comparison uses the same resolved host and container packages for both builds.

These runs cover parts of CTS-038 (REQ-038 and REQ-039) and CTS-049 (REQ-045). Pending storage cases include interruption before commit and nearly full storage. Physical power loss and ARM boards require hardware tests. A distributable image, repeatable package resolution across environments, update and rollback, and security review are open work under G6.

---

# PAOS 独立启动实验

WP-060 在 x86_64 QEMU 虚拟机中运行 Linux PILOT-001 模拟试点。只读 ISO 包含 GRUB 引导程序、Debian 云内核和带有 PAOS 的 initramfs。QEMU 的 BIOS 从虚拟光驱引导 ISO。BusyBox 作为 PID 1 挂载独立的 ext4 虚拟磁盘，再以虚拟机中的普通账户运行 PAOS 命令。虚拟机没有网络设备。

1. 首次启动创建试点数据库、签发一份授权，并把模拟温度回执写入虚拟磁盘。关机前停止 PAOS 并卸载磁盘。
2. 再次启动复用同一块虚拟磁盘，读取新的内核启动 ID，取回原回执且配额只扣一次。撤销授权后，再次调用须被拒绝。宿主侧检查程序比对两次串口日志，并核对审计事件顺序。
3. 虚拟断电实验使用另一块空白磁盘，由 QEMU 直接加载 Linux。第一次收到回执后模拟突然断电。虚拟机在后台仍运行、SQLite WAL 非空时发出就绪信号。宿主用 SIGKILL 结束 QEMU 进程，等待进程退出，再复用同一磁盘启动虚拟机。恢复时使用新的私有套接字路径，因为异常退出可能留下原路径。

[QEMU 工作流](../.github/workflows/qemu-boot.yml) 提供完整的构建和执行命令。在 x86_64 Linux 上，从仓库根目录运行这些命令，使用仓库锁定的 Rust 工具链、C 编译器、util-linux（`setpriv`）、Docker 和 Python 3。将 `RUNNER_TEMP` 设为新建的临时目录，将 `GITHUB_SHA` 设为当前提交。构建生成 `$RUNNER_TEMP/paos-qemu/images/paos-bios.iso`。实验使用新建的临时数据盘，首次启动写入测试状态，第二次启动撤销测试授权。公开 CI 上传四次启动的串口日志、引导目录、软件包版本和校验和。镜像依赖包跟随 Debian Trixie 更新，各次运行的软件包版本可能不同。

工作流在两个新建的 Cargo 目标目录分别编译锁定依赖的 PAOS 程序，然后在两个独立工作目录重建 initramfs 和 ISO，两份镜像均使用源码提交时间。启动前对两份 initramfs 以及两份 ISO 逐字节比对，并保存两组校验和。两次构建使用同一组已解析的宿主机和容器软件包。

这些实验覆盖 CTS-038（REQ-038、REQ-039）和 CTS-049（REQ-045）的一部分。存储实验还要覆盖提交前中断和接近满盘的情况。物理断电和 ARM 板仍需实物测试。可分发镜像、跨环境复现依赖解析、更新与回滚及安全审查仍属于 G6 后续工作。
