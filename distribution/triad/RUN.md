# Full offline, Edge still running / Full 已关机，Edge 仍在运行

The [relay](run.py) boots one Full USB image on an x86-64 PC, one ARM64 Edge kernel and initramfs on `virt`, and one Cortex-M3 Micro ELF on `mps2-an385`. All three are QEMU guests. The operator should see the result of an earlier delegation after a second Full cold boot. [UART frames](WIRE.md) carry a single simulated lighting task.

[联验程序](run.py)在 QEMU 中分别引导 x86-64 电脑的 Full U 盘镜像、`virt` 上的 ARM64 Edge 内核与内存根文件系统、`mps2-an385` 上的 Cortex-M3 Micro 固件。Full 再次冷启动后，操作者可以读取先前委托的结果。[串口协议](WIRE.md)仅用于一次模拟照明任务。

## Run / 运行

Use an ordinary Linux account with Python 3.11+, QEMU system emulators for x86, AArch64 and Arm, and OVMF. On Debian or Ubuntu, install `qemu-system-x86`, `qemu-system-arm` and `ovmf` in the build environment. The runner looks for a matching `OVMF_CODE_4M.fd` and `OVMF_VARS_4M.fd` pair under `/usr/share/OVMF`, then the pair without `_4M`.

在 Linux 普通账户下准备 Python 3.11 及以上版本、x86、AArch64、Arm 三种 QEMU 系统仿真器和 OVMF。Debian 或 Ubuntu 构建环境使用 `qemu-system-x86`、`qemu-system-arm` 和 `ovmf`。程序优先查找 `/usr/share/OVMF` 中配套的 `OVMF_CODE_4M.fd` 和 `OVMF_VARS_4M.fd`，其次选择不带 `_4M` 的配套文件。

From the same source tree, set `out` to a completed [all-profile build](build.py) and `pin` to the independently retained `manifest_sha256` from that build. Stop all writers. Keep the report outside the build directory.

在构建时的源码树根目录，将 `out` 设为已完成的[三规格构建](build.py)目录，将 `pin` 设为该次构建时独立留存的 `manifest_sha256`。停止向构建目录写入，报告另存。

```sh
python3 -B -m unittest -v distribution.triad.test_run
python3 -B -m distribution.triad.run "$out" --sha256 "$pin"
```

The unit tests use subprocess fixtures. The second command starts real emulators. With no pin, verification checks local consistency only. Use trusted, private lab inputs. The manifest does not certify provenance. No elevated permissions, host disks, guest network peers, physical devices or external model calls are required.

单元测试使用替身进程，第二条命令实际启动仿真器。省略预期摘要时只检查本地一致性。请使用可信、独占的实验输入，清单无法证明来源。无需特权、宿主磁盘挂载、访客网络对端、实体设备或外部模型调用。

## Inspect the report / 读懂报告

* Three separate boots must deny `START 2`, a premature `FETCH 1` and a premature `SET 1 ON`, respectively. / 三次独立启动分别拒绝 `START 2`、提前查询 `FETCH 1` 和提前开灯 `SET 1 ON`。
* On fresh boots, Full delegates a threshold of 30 and receives acceptance. Edge may already have queued its poll. Look for `full> FULL OFFLINE`, Linux power-down and a clean QEMU exit before the relay delivers `micro< POLL 1`. The trace records relay order. / 新一轮启动后，Full 委托阈值 30 并收到接受回执。Edge 可能已经发出采样请求。程序验证 `full> FULL OFFLINE`、Linux 关机消息和 QEMU 正常退出后才转交 `micro< POLL 1`。记录顺序代表转发器读取和发送的次序。
* Edge compares 12 against 30, receives the simulated lamp acknowledgment and holds the receipt in RAM. A fresh Full retrieves `RESULT 1 12 ON`. The relay compares and forwards frames unchanged. / Edge 将读数 12 与阈值 30 比较，收到模拟灯的确认并在内存保留回执。重新启动的 Full 取回 `RESULT 1 12 ON`。程序校验并原样转发报文。

Success prints one JSON object with `boots` (Full 3, Edge 2, Micro 2), `offline` true, `result` equal to `FULL DONE 1 12 ON`, `trace`, elapsed milliseconds and hashes. A timeout, altered frame or failed boot exits nonzero. The runner disposes of guests and private RAM copies on exit. Boot waits are limited to 180 seconds per guest and replies to 30 seconds each.

通过后输出单个 JSON 对象，含启动次数 `boots`（Full 3、Edge 2、Micro 2）、`offline` 为真、`result` 为 `FULL DONE 1 12 ON`、轨迹 `trace`、耗时毫秒数和摘要。超时、报文不符或启动失败返回非零退出码。退出时清理来宾和私有内存副本。单次启动最多等待 180 秒，单次回复最多等待 30 秒。

This exercise assumes trusted private serial pipes. It covers loss of the Full process only. Edge and Micro keep running. Their reset, authenticated network delivery, real lighting and formal system acceptance are outside this check.

本实验假设专用串口管道受信，只验证 Full 进程退出。Edge 和 Micro 保持运行。两者复位、认证网络传输、真实照明和正式系统验收均未覆盖。
