# Micro indicator UART check / Micro 指示器串口核验

[Batch 37 / 第 37 批](https://github.com/JayM0826/PAOS/issues/213) · REQ-005/006/091–093 · [ADR-032](../../spec/adr/ADR-032-ui-independence.md)

## Run / 运行

Use a reviewed local build. From the repository root, set `full` and `trim` to the **absolute** output directories for the standard build and the build without diagnostics. The first command runs host tests with synthetic replies. The next two require an unprivileged Linux account, Python 3.11+ with `os.memfd_create`, procfs and `qemu-system-arm` in `/usr/bin` or `/bin`.

使用经过审查的本地构建。在仓库根目录，将 `full` 和 `trim` 分别设为标准版与裁剪诊断功能版输出目录的**绝对路径**。首条命令只用模拟回复做宿主单测。后两条命令需要普通 Linux 账户、支持 `os.memfd_create` 的 Python 3.11 或更高版本、procfs，以及位于 `/usr/bin` 或 `/bin` 的 `qemu-system-arm`。

```bash
python3 -B -m unittest distribution.indicator.test_link
python3 -B -m distribution.indicator.link "$full/indicator.elf"
python3 -B -m distribution.indicator.link "$trim/indicator.elf" --omit-diagnostics
```

Each CLI check cold-boots the same ELF twice, once per status. Exit 0 prints `PASS indicator`, the ELF SHA-256 digest and both transcripts. Any mismatch, unsolicited output, timeout, premature exit or incomplete shutdown fails the run. The CLI flag changes the expected reply only. Rebuild the firmware to remove diagnostics.

每次命令行核验使用同一份 ELF 冷启动两次，每种状态一次。退出码 0 时输出 `PASS indicator`、ELF 的 SHA-256 摘要和两次交互记录。回复不符、额外输出、超时、提前退出或停止握手不完整均判为失败。命令行选项只改变预期回复。裁剪诊断功能须重新编译固件。

| Request in order / 按序请求 | Required UART reply / 必需串口回复 |
| --- | --- |
| Boot / 启动 | `READY MICRO` once / 仅一次 |
| `VERSION` | `INFO PAOS-MICRO 1` or `DENIED` with `--omit-diagnostics` / 裁剪版须拒绝 |
| `SHOW 2 LOW` | `DENIED` |
| `SHOW 1 NORMALXSHOW 1 LOW` | One `DENIED` for the whole oversized line / 超长行整体仅拒绝一次 |
| `SHOW 1 NORMAL` or / 或 `SHOW 1 LOW` | Matching `ACK 1 NORMAL` or `ACK 1 LOW` / 对应状态的回执 |
| Repeat, then change the status / 原样重复，再换状态 | `DENIED` twice / 两次均拒绝 |
| `STOP` | `BYE MICRO` |

## Using the controller / 调用控制器

```python
from distribution.indicator.link import Indicator

with Indicator(elf_path) as micro:
    if micro.receive() != "READY MICRO":
        raise RuntimeError("start failed")
    micro.send("SHOW 1 LOW")
    if micro.receive() != "ACK 1 LOW":
        raise RuntimeError("wrong receipt")
    micro.send("STOP")
    if micro.receive() != "BYE MICRO":
        raise RuntimeError("stop failed")
```

Read the greeting explicitly. Alternate one send and one receive. Compare each reply with the requested operation and status. `send` appends LF to 0–127 printable ASCII bytes, allowing negative tests beyond the firmware's 13-byte limit. The controller accepts replies of up to 17 bytes before LF. It checks a 240-second session deadline at each exchange, 16 requests including STOP, 10 seconds per write and 15 per read. `quiet()` checks for unexpected pending output. On normal exit the host terminates QEMU after BYE and checks its exit status and the end of the stream. It kills and reaps the process on failure.

先显式读取就绪帧，再交替收发，逐项核对请求与回执的操作和状态。`send` 接收 0 至 127 个可打印 ASCII 字节并追加 LF，便于测试超过固件 13 字节上限的报文。回复在 LF 前最多 17 字节。每次交互均检查会话 240 秒时限，含 STOP 最多 16 次请求，单次写入限 10 秒、读取限 15 秒。`quiet()` 检查是否存在额外输出。正常退出时宿主在 BYE 后终止 QEMU，核对退出码和串口流末尾。失败时强制结束并回收进程。

For a policy-controlled transfer, call `micro.send(line, before_write=check)`. After the UART becomes writable, the controller calls the trusted local `check()` once with no arguments. Recheck the exact request and current grant there. Return `None` to allow the write. Raise on denial. Any other return value also blocks the write. Keep this check synchronous and brief. A later revocation cannot recall bytes already sent.

受策略约束的传输使用 `micro.send(line, before_write=check)`。串口可写后，控制器调用一次可信本地无参函数 `check()`，由它复核本次请求和当前授权。允许时返回 `None`，拒绝时抛出异常。其他返回值也会阻止写入。复核应当同步且短暂。事后撤权无法收回已经发出的字节。

## Limits / 边界

The host checks a single regular file (52 bytes–1 MiB, no links) and its ELF32 little-endian ARM executable header fields. A memory file passes those bytes to QEMU. Use trusted firmware and a trusted emulator. The [MPS2 AN385](https://www.qemu.org/docs/master/system/arm/mps2.html) runs one emulated Cortex-M3 under TCG. The controller uses local pipes on UART0 with [networking, display, monitor and semihosting disabled](https://www.qemu.org/docs/master/system/invocation.html). It attaches no disks or physical devices.

宿主检查单个普通文件（52 字节至 1 MiB，禁止链接）及其 32 位小端 ARM 可执行 ELF 头部标识。通过内存文件将所检字节交给 QEMU。仅使用可信固件和仿真器。MPS2 AN385 使用 TCG 模拟一个 Cortex-M3 内核。控制器只用本地管道连接 UART0，禁用网络、显示、监视器和半主机功能，不挂载磁盘或实体设备。

The receipt covers a volatile simulated status. The host closes the emulator explicitly, so BYE alone cannot prove a hardware halt. Peer authentication, secure updates, persistent replay defense, real device behavior and Micro Profile conformance remain unverified. CTS-005/102/103 remain `not_run`.

回执只覆盖仿真中的易失状态。仿真器由宿主显式终止，仅凭 BYE 无法证明硬件停机。对端认证、安全更新、跨重启防重放、实机行为和 Micro 规格合规性均未验证。CTS-005/102/103 保持 `not_run`。
