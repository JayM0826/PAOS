# Full · Two cold boots / Full · 两次冷启动

The [Triad](../WIRE.md) controller lives in a separate, serial-only image. It uses the same [GPT and FAT builder](../../pc/disk.py) as PC Live. The EFI loader reads the kernel and a gzip initramfs from the boot device. The guest mounts devtmpfs, proc and an 8 MiB tmpfs. It neither mounts a host disk nor opens a network interface. The older desktop and assistant images remain available.

[三规格联验](../WIRE.md)的 Full 控制器使用独立串口镜像，沿用 PC Live 的 [GPT 和 FAT 构建程序](../../pc/disk.py)。EFI 引导程序从启动盘读取内核及 gzip 压缩的初始文件系统。访客挂载 devtmpfs、proc 和 8 MiB 的 tmpfs，不挂载宿主磁盘，也不开启网络接口。原有桌面与助理镜像继续保留。

## Build and check / 构建和检查

Use a trusted non-root x86-64 Linux build environment. The script takes an existing private output directory containing the [kernel](../kernel/build.sh) build's `bzImage`. Supply a trusted dynamically linked Rust CLI built with this checkout. The recipe calls `ldd` to include its loader and libraries. It needs GCC with static libc, cpio, gzip, GRUB x86-64 EFI tools, Python 3, dosfstools and mtools.

使用可信的 x86-64 Linux 非特权构建环境。在已有私有输出目录中放入[内核构建](../kernel/build.sh)的 `bzImage`，使用本次源码构建的可信动态链接 Rust CLI。脚本调用 `ldd` 确认并打包加载器和依赖库。需要带静态 libc 的 GCC、cpio、gzip、GRUB x86-64 EFI 工具、Python 3、dosfstools 和 mtools。

```sh
cargo build --release --locked -p paos-cli
export PAOS_CLI="$PWD/target/release/paos"
python3 -B distribution/triad/full/test_full.py -v
bash distribution/triad/full/build.sh "$OUT"
```

The output is a fresh 192 MiB `full.img`. Boot it read-only as a removable USB disk in QEMU q35 with OVMF and a private variables copy. The [relay](../run.py) uses the first serial port. Each boot accepts exactly one operation after `FULL READY`.

输出为新建的 192 MiB 文件 `full.img`。用 QEMU q35、OVMF 和私有固件变量副本，以只读 USB 可移动盘方式启动。[联验程序](../run.py)通过第一串口通信。每次启动在 `FULL READY` 之后只接受一次操作。

| Request / 请求 | Local Core service / 本机服务 | Action / 操作 | Completion / 完成 |
| --- | --- | --- | --- |
| `START` | `light.delegate` | `DELEGATE 1 30` → `ACCEPT 1` | `FULL OFFLINE` |
| `RESUME` | `light.fetch` | `FETCH 1` → `RESULT 1 12 ON` | `FULL DONE 1 12 ON` |

## Authority and lifetime / 授权与生命周期

PID 1 drops the worker to UID and GID 65534, clears supplementary groups and sets no-new-privileges. In a private pipe the worker asks Rust Core to register a fixed lab service, grant the local operator one task, submit, claim and check it before sending a frame. It records the matching reply with `finish`, then checks `inspect` and a clean Core exit before reporting completion. Unexpected frames or missing replies fail closed with no automatic retry. The worker has a 120-second deadline.

PID 1 将工作进程的用户和组降为 65534，清空附加组并禁止获取新权限。工作进程通过私有管道调用 Rust Core，登记固定实验服务，为本机操作员授权一项任务，提交、领取并核验后才发送消息。收到相符回复后，通过 `finish` 记录，再核对 `inspect` 和 Core 正常退出，最后才报告完成。收到异常消息或丢失回复时停止，不自动重试。工作进程时限为 120 秒。

Each boot starts a **fresh local Core database**. The first receipt confirms delegation only. Edge retains the simulated result in memory across Full's shutdown. The second boot requests that result with separate read authorization. The public test namespace and UART strings provide no peer authentication or replay protection across runs. Keep this fixture isolated. No physical lamp, model request, persistent Full identity or real PC boot is tested here.

每次启动都使用**全新的本机 Core 数据库**。第一份回执只证明委托被接收。Full 关机期间，Edge 在内存中保留模拟结果。Full 再次启动后，单独申请读取权限取回结果。公开实验域标记和串口文本不提供对端认证与跨轮次防重放能力。请隔离运行。本实验未测试实物灯具、模型调用、Full 持久身份或真实电脑启动。
