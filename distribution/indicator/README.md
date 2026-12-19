# Micro status indicator / Micro 状态指示器

The [firmware](indicator.c) boots directly on QEMU's
[MPS2 AN385](https://github.com/qemu/qemu/blob/master/hw/arm/mps2.c) (Cortex-M3).
It stores one status in volatile RAM and acknowledges it over
[CMSDK APB UART0](https://github.com/qemu/qemu/blob/master/hw/char/cmsdk-apb-uart.c).
The ELF includes the reset vectors, polling driver and [command handler](session.h).
It uses no kernel, runtime libraries, heap, GUI, network, semihosting or physical outputs.

[固件](indicator.c)直接在 QEMU 的 MPS2 AN385（Cortex-M3）上启动，
将一次状态写入易失内存，通过 CMSDK APB UART0 返回回执。
ELF 包含复位向量、轮询驱动和[命令处理逻辑](session.h)。
运行时无需内核、运行库、堆、图形界面、网络或半主机服务，不驱动物理设备。

## Build and check / 构建与验证

Run from the repository root with Bash, coreutils, Clang with the ARM backend,
and `ld.lld`. Use a separate existing, empty, absolute directory for each image.
Each build writes only `indicator.elf`. The tests also require Python 3.11+
and a native C toolchain. They exercise the same parser on the host and compare
two builds of each variant byte for byte with the same tools.

在仓库根目录使用 Bash、coreutils、带 ARM 后端的 Clang 和 `ld.lld`。
每次构建传入独立、已存在的空目录绝对路径，只生成 `indicator.elf`。
测试还需要 Python 3.11 及以上版本及宿主 C 工具链。
测试会在宿主上运行同一解析器，并用相同工具对每个版本构建两次，逐字节比较结果。

```bash
set -euo pipefail
full=$(mktemp -d)
trim=$(mktemp -d)
bash distribution/indicator/build.sh "$full"
bash distribution/indicator/build.sh "$trim" --omit-diagnostics
python3 -B distribution/indicator/test_firmware.py -v
```

For the [emulator check](LINK.md), keep the same shell open on Linux.
Use a regular user account, `qemu-system-arm`, procfs and Python with `os.memfd_create`.
The host enforces deadlines and terminates QEMU after the final reply.

在 Linux 上沿用同一终端进行[仿真验证](LINK.md)。
使用普通用户账户、`qemu-system-arm`、procfs 和支持 `os.memfd_create` 的 Python。
宿主负责限时，收到结束回执后终止 QEMU。

```bash
python3 -B -m distribution.indicator.link "$full/indicator.elf"
python3 -B -m distribution.indicator.link "$trim/indicator.elf" --omit-diagnostics
```

## Serial exchange / 串口交互

Wait for `READY MICRO` once per boot. Send one ASCII command at a time.
Every command and reply ends with LF only. A request can contain up to 13 bytes before LF.
The first valid `SHOW` sets the value until reset. Diagnostics never consume a write.

每次启动先等待一次 `READY MICRO`。每次发送一条 ASCII 命令。
命令和回复均仅以 LF 结束，命令正文最多 13 字节。
第一次合法的 `SHOW` 写入状态，保持到复位。诊断不占用写入次数。

| Request / 请求 | Reply / 回复 |
| --- | --- |
| `SHOW 1 NORMAL` | `ACK 1 NORMAL` |
| `SHOW 1 LOW` | `ACK 1 LOW` |
| `VERSION` | `INFO PAOS-MICRO 1` by default, `DENIED` with `--omit-diagnostics` / 默认返回固定版本，裁剪后拒绝 |
| Repeat, unknown, empty, CRLF, embedded NUL or oversized / 重复写入、未知、空行、回车换行、内嵌零字节或超长 | `DENIED` |
| `STOP` | `BYE MICRO`, then halt / 回复后停机 |

Each bad frame is discarded through LF and gets one denial. A partial frame
has no effect. The [linker script](layout.ld) reserves 64 KiB for code and vectors
and 16 KiB for the stack. These limits do not measure peak use.

错误帧一直丢弃到 LF，每帧只拒绝一次。未结束的帧不会生效。
[链接脚本](layout.ld)为代码和向量划出 64 KiB，为栈划出 16 KiB。
这些上限不能代表实测峰值。

This trusted local lab covers a small part of [§4](../../spec/en/PAOS-Architecture-v0.5-en.md#s04)
and [§40](../../spec/en/PAOS-Architecture-v0.5-en.md#s40).
The fixed `1` is a test label. There is no device authentication, authorization,
revocation, persistent replay protection, firmware update path or CTS verdict.

本实验信任本地操作者，只涉及[第 4 章](../../spec/zh/PAOS-Architecture-v0.5-zh.md#s04)
和[第 40 章](../../spec/zh/PAOS-Architecture-v0.5-zh.md#s40)的部分要求。
固定的 `1` 只是测试标记。实验不提供设备认证、授权、撤权、持久防重放或固件更新，
不作 CTS 判定。
