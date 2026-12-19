# Four guests, one memory check / 四台来宾完成一次内存检查

Open `replay/demo.html` in the checked `paos-constellation` archive to view the [offline replay](REPLAY.md). To repeat the checks, use `images/`, `minimal/indicator.elf` and `four/` from the same archive. The `evidence/` folder belongs to the earlier, separate three-guest run.

核实 `paos-constellation` 归档后，打开其中的 `replay/demo.html` 查看[离线回放](REPLAY.md)。用同一归档中的 `images/`、`minimal/indicator.elf` 和 `four/` 复查。另一个目录 `evidence/` 保存独立的三机运行记录。

[Batch 40 / 第 40 批](https://github.com/JayM0826/PAOS/issues/216) · [Build choices / 构建选择](../forge/PROFILES.md) · [Three-guest walkthrough / 三机演示](../../docs/THREE-GUEST-DEMO.md) · [ADR-032](../../spec/adr/ADR-032-ui-independence.md)

Desktop starts task 1, then closes its graphical panel. Edge samples its own memory once. Server classifies the sample. A bare-metal Cortex-M3 indicator acknowledges the classification **before** Desktop stores the result. A new panel reads the same task without resubmitting it.

Desktop 发起任务 1，随后关闭图形面板。Edge 采集一次自身内存数据，Server 根据样本分级。先由 Cortex-M3 裸机指示器确认分级，再由 Desktop 保存结果。新面板读取原任务，无需重新提交。

## Run on Linux / 在 Linux 上运行

Use the repository root of the trusted build revision, Python 3.11+, Pillow and an unprivileged account in an isolated x86_64 Linux environment. The live test needs `qemu-system-x86_64`, `qemu-system-arm`, local `/proc` and [the lab font](../pc/Dockerfile). Both emulators use TCG with no disks or network connections. The Linux guests use 768 MiB each. The ARM guest uses the `mps2-an385` board defaults.

进入可信构建版本的仓库根目录，在隔离的 x86_64 Linux 环境中用普通账户执行，准备 Python 3.11 以上版本、Pillow、两种 QEMU、本地 `/proc` 与实验字体。各台来宾使用 TCG，不挂载磁盘或连接网络。三台 Linux 来宾各分配 768 MiB 内存，ARM 来宾使用 `mps2-an385` 开发板默认配置。

Verify the source revision and [build records](../forge/RECORD.md) independently. Set `PAOS_IMAGES` to the [Linux image directory](README.md) containing only `vmlinuz`, `desktop.gz`, `edge.gz` and `server.gz`. Set `PAOS_ELF` to the separate `minimal/indicator.elf` from the [firmware build](../indicator/README.md) with `--omit-diagnostics`. Both the live run and offline check require this trimmed variant. Use absolute local paths without links. Keep inputs read-only.

单独核实源码版本和[构建记录](../forge/RECORD.md)。`PAOS_IMAGES` 指向仅含 `vmlinuz`、`desktop.gz`、`edge.gz` 和 `server.gz` 的 [Linux 镜像目录](README.md)。`PAOS_ELF` 指向该目录外的 `minimal/indicator.elf`，由[固件构建](../indicator/README.md)加上 `--omit-diagnostics` 生成。实际仿真和离线复核都要求使用此裁剪版。输入保持只读，使用不含链接的本地绝对路径。

```bash
set -euo pipefail
test "$(id -u)" -ne 0
evidence=$(mktemp -d /tmp/paos-four.XXXXXXXX)
printf '%s\n' "$evidence"
python3 -B -m distribution.constellation.four "${PAOS_IMAGES:?}" "${PAOS_ELF:?}" "$evidence"
cat "$evidence/receipt.json"
```

The command drives the keys automatically. Look for `ACK 1 NORMAL` or `ACK 1 LOW` in its final line. The panel's `3 Linux` label counts the three Linux guests. Micro boots after the panel closes and stops before it reopens. The terminal and receipt show its acknowledgment.

命令会自动发送按键。最后一行应显示 `ACK 1 NORMAL` 或 `ACK 1 LOW`。面板上的 `3 Linux` 统计三台 Linux 来宾。Micro 在面板关闭后启动、重新打开前停止，确认信息见终端与回执。

## Follow the exchange / 核对顺序

| Evidence / 证据 | What to verify / 检查内容 |
| --- | --- |
| `ready.png` → S → `pending.png` | The original panel starts task 1. / 原面板发起任务 1。 |
| X → `detached.png` | The panel exits and the display clears before the ARM guest starts. / 面板退出并清屏，随后才启动 ARM 来宾。 |
| `READY MICRO` → `READ 1` | Local policy must allow sampling. Edge replies with total and available KiB. / 本地策略允许后才采样。Edge 返回总量与可用量，单位为 KiB。 |
| `SAMPLE` → `RESULT` | Server reports LOW when 5 × available < total. Exactly 20% is NORMAL. / 可用量的五倍小于总量时判为 LOW，恰好 20% 判为 NORMAL。 |
| `SHOW` → `ACK` → `STOP` → `BYE MICRO` | Micro receives only task 1 and the classification, then the stop command. The host terminates the emulator after the farewell. / Micro 仅收到任务编号 1、分级和后续停止命令。告别握手完成后由宿主结束该仿真进程。 |
| `STORED 1` → R → `restored.png` | Desktop stores the original Server result with no panel running. Its service PID stays fixed and the new panel PID differs. / Desktop 在无面板时保存 Server 的原始结果，服务进程号保持不变，新面板进程号与原来不同。 |
| Q | All three Linux guests must report normal shutdown. / 三台 Linux 来宾均须正常关机。 |

The relay rechecks local policy after each UART becomes writable, before pressing R and before publishing the receipt. A denial, revocation or expired deadline stops further data delivery. Already dispatched data cannot be recalled. Shutdown commands carry no task data.

每次串口可写后、按 R 恢复面板前和发布回执前，中继都会复核本地策略。拒绝、撤权或过期会阻止后续数据交付。已经发出的数据无法收回。停机命令不携带任务数据。

## Replay offline / 离线复核

With the same inputs and source revision, set `evidence` to the recorded directory. The second command runs separate synthetic host tests.

使用同版本的源码和输入，将 `evidence` 指向原记录目录。第二条命令单独运行合成的宿主测试。

```bash
python3 -B -m distribution.constellation.four --check "$PAOS_IMAGES" "$PAOS_ELF" "$evidence"
python3 -B -m unittest -v distribution.constellation.test_four
```

Keep the six files together. `four.json` records ordered host-side sends and receives, process IDs, memory readings and SHA-256 digests of the inputs, four screenshots and `receipt.json`. Replay reruns the policy and recomputes the receipt. A wrong task, reordered or missing reply, duplicate JSON field, swapped screen phases or digest mismatch fails verification. Retain errors and incomplete output for diagnosis. An uncertain acknowledgment must never trigger an automatic retry.

六份文件保存在同一目录。`four.json` 记录宿主视角的收发顺序、进程号、内存读数，以及输入、四张截图和 `receipt.json` 的 SHA-256 摘要。回放会重新运行策略并复算回执。任务号错误、回包错序或缺失、JSON 字段重复、不同阶段截图对调或摘要不符均须拒绝。保留错误与不完整输出以便排查，确认结果不明时禁止自动重试。

Offline replay checks the ELF layout, recording consistency, screen transitions, black frame and status colors. It accepts opaque RGB8 PNG captures without metadata or trailing data. Only the live run checks guest boot, timing, shutdown and selected glyphs against the expected readings. A replacement screenshot from another run with the same status and an updated digest can pass offline. Verify the archive digest against an independent trusted source. Local serial messages establish no peer identity. State is volatile. Physical hardware, Profile conformance and system CTS remain unverified.

离线回放核对 ELF 布局、记录内部一致性、画面变化、清屏与状态颜色。截图只接受无元数据和尾随内容的不透明 RGB8 PNG。只有实际仿真会核验来宾启动、时限、停机过程，并按预期读数比对指定区域的字形。若换入另一次运行中状态相同的截图并同步更新摘要，仍可能通过离线检查。请通过独立可信来源核实归档摘要。本地串口消息不能证明对端身份，状态仅驻留内存。实机、运行规格合规性与系统 CTS 均未验证。
