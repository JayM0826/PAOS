# Micro · Cortex-M3 / 微型节点

[Three-profile exchange / 三规格通信](../WIRE.md) · [Existing board layout / 复用的内存布局](../../indicator/layout.ld)

On a non-root Linux account with Bash, GNU coreutils, Clang, LLD, Python 3 and QEMU Arm, run from the repository root. The output directory must exist. A prior `micro.elf` is preserved and causes the build to fail.

在普通用户的 Linux 环境准备 Bash、GNU coreutils、Clang、LLD、Python 3 和 QEMU Arm，从仓库根目录执行。输出目录须已存在，若已含 `micro.elf` 则拒绝覆盖。

```sh
out=$(mktemp -d)
bash distribution/triad/micro/build.sh "$out"
python3 -B -m unittest -v distribution.triad.micro.test_micro
qemu-system-arm -machine mps2-an385 -cpu cortex-m3 -accel tcg -nic none \
  -display none -monitor none -serial stdio -kernel "$out/micro.elf"
```

Wait for `MICRO READY lux.read lamp.set`. Enter each line with Ctrl+J (LF), then wait for its reply. Stop QEMU from another terminal when finished. The tests automate cold boots with a fresh ELF, invalid frames, retries, reset and repeatable builds.

等到 `MICRO READY lux.read lamp.set`。每输入一行按 Ctrl+J 发送 LF，等回执后再发送下一行。结束时从另一终端停止 QEMU。测试使用新构建的 ELF 自动验证冷启动、错误帧、重试、复位和重复构建。

| UART input / 请求 | Reply / 回执 | Simulated state / 模拟状态 |
|---|---|---|
| `SET 1 ON` | `DENY` | No sample / 尚未采样 |
| `POLL 1` | `LUX 1 12` | Fixed sample / 固定光照样本 |
| `SET 1 ON` | `ACK 1 ON` | Applied once / 首次模拟开灯 |
| `SET 1 OFF` | `DENY` | Conflict refused / 拒绝冲突 |
| `SET 1 ON` | `ACK 1 ON` | Unchanged / 状态不变 |

[Board startup](mps2.c) uses UART0 only. The [runtime](runtime.h) accepts at most eight bytes before LF. It discards longer frames through LF and stays responsive, covering the size check in CTS-023 (REQ-023) only. A UART overrun halts the fixture. One task is permitted in RAM per boot. There is no durable replay protection across resets. Use only in a trusted local simulation. No credentials, authenticated transport, production enrollment, sensor hardware, GPIO writes or formal CTS verdicts are involved.

[板级启动](mps2.c)只使用串口 0。[运行时](runtime.h)只允许 LF 前最多八个字节，超长帧丢弃到 LF 后继续服务，仅覆盖 CTS-023（REQ-023）中的长度检查。串口硬件溢出时停止运行。每次启动仅在内存中处理一个任务，复位后无持久防重放能力。限受信本地仿真，未涉及凭证、认证传输、正式配对、传感器硬件、GPIO 写入或正式 CTS 判定。
