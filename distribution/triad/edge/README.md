# Edge on ARM64 / ARM64 边缘节点

The isolated QEMU guest owns one fixed delegated task. Start Full, Edge and Micro using the Triad harness. After Full shuts down the harness passes the pending poll to Micro. Edge alone evaluates the sample, issues at most one simulated lamp command and keeps its receipt in RAM while Full restarts.

隔离的 QEMU 访客只执行一项固定委托。用三规格联验程序启动 Full、Edge、Micro。Full 关机后，联验程序将已发出的采样请求转交给 Micro。Edge 自行判断读数，最多发送一次模拟开灯指令，并在 Full 重启期间把回执保存在内存中。

## Build and exercise / 构建与测试

On Linux, use a regular account with Python 3.11+, a native C compiler, GNU binutils, `gcc-aarch64-linux-gnu` and `libc6-dev-arm64-cross`. Run these commands from the repository root. The build verifies the ARM64 static executable and the initramfs, then publishes the archive without replacing an existing file.

在 Linux 普通账户下准备 Python 3.11 及以上版本、本机 C 编译器、GNU binutils、`gcc-aarch64-linux-gnu` 和 `libc6-dev-arm64-cross`。从仓库根目录执行下列命令。构建程序检查 ARM64 静态可执行文件和内存根文件系统，生成归档时拒绝覆盖已有文件。

```sh
out=$(mktemp -d)
bash distribution/triad/edge/build.sh "$out"
sha256sum "$out/edge.cpio.gz"
python3 -W error -B -m unittest discover -s distribution/triad/edge
```

The host tests drive the same parser and state machine through pipes. For a standalone boot, pair the archive with the Triad ARM64 Linux `Image`. QEMU `virt` needs PL011 at `ttyAMA0`, devtmpfs, multiuser support and gzip initramfs support. PID 1 configures the UART, drops groups and runs as UID/GID 1101 with no new privileges before emitting `EDGE READY`.

宿主测试通过管道运行相同的解析器与状态机。独立启动时，将归档与三规格构建生成的 ARM64 Linux `Image` 配套。QEMU `virt` 需要 PL011 串口 `ttyAMA0`、devtmpfs、多用户和 gzip 内存根文件系统支持。PID 1 配置串口、清空附加组、切换至 UID/GID 1101 并禁止获取新权限，之后才发出 `EDGE READY`。

## Boundaries / 边界

- [Lab messages](../WIRE.md) travel over trusted, harness-owned UARTs. No peer authentication or network exposure. The fixture grants no physical control. / [实验消息](../WIRE.md)仅通过联验程序独占的可信串口传递。无对端认证，不开放网络，不授权实物控制。
- One delegation per boot. A canonical decimal sample from 0 to 29 lux permits `SET 1 ON`. A reading from 30 to 65535 consumes the task with `DENY`. Malformed and out-of-order frames leave the task unchanged. / 每次启动只接受一次委托。规范十进制读数为 0 至 29 勒克斯时允许发送 `SET 1 ON`，30 至 65535 则返回 `DENY` 并结束委托。格式错误和乱序帧不改变任务状态。
- Only a matching ACK stores a result. Repeated fetches return the same sample and status. Rebooting Edge loses both task and receipt. / 只有对应的确认消息才能生成结果。重复取回返回相同读数和状态。Edge 重启会丢失任务和回执。
- Up to 32 incoming frames. Each frame has 60 seconds including idle time (240 while awaiting Full, 600 total) and at most 63 printable ASCII bytes before LF. A 1024-byte line without LF terminates service. PID 1 idles after the session ends. / 最多接收 32 帧。每帧限时 60 秒，等待 Full 时延长为 240 秒，总计不超过 600 秒，计入空闲时间，换行符 LF 之前最多 63 个可打印 ASCII 字节。连续 1024 字节未换行则结束服务。会话结束后 PID 1 保持空闲。
