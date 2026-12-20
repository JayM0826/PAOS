# Full · x86-64 UEFI bench candidate / x86-64 UEFI 台架候选镜像

[Board criteria / 板级条件](../../ports/README.md) · [Probe kernel / 探测内核](../../probe/README.md)

The unsigned candidate answers two questions in a separate diagnostic boot. Can the kernel observe the expected controllers? Can a USB keyboard drive the local EFI console and end observation? It uses the [probe kernel](../../probe/kernel.sh), its own initramfs and its own GRUB configuration. The normal Full task runtime stays separate. Physical boot and recovery remain `not_run`.

此未签名候选镜像通过独立诊断启动回答两个问题。内核能否观察预期控制器？USB 键盘能否操作本机 EFI 控制台并结束观察？它使用[探测内核](../../probe/kernel.sh)，单独构建初始内存文件系统和 GRUB 配置。常规 Full 任务运行环境保持独立。实机启动与恢复均未测试。

## Reproduce in QEMU / 仿真复现

Use the same trusted non-root Linux environment and kernel build as the [lab probe](../../probe/README.md#reproduce--复现). Run from the repository root with `kernel` set to its directory containing `bzImage` and `x86.config`. Keep the verified pair together. Checking the configuration does not authenticate the binary. Use a new private directory on a local filesystem.

使用[实验探测镜像](../../probe/README.md#reproduce--复现)的可信非特权 Linux 构建环境和同一次构建的内核。将 `kernel` 指向包含 `bzImage` 和 `x86.config` 的可信目录，在仓库根目录运行。配置检查无法证明二进制来源。使用本地文件系统内新建的私有目录。

~~~sh
set -eu
work=$(mktemp -d)
python3 -B -m unittest -v hardware.bench.pc.test_pc
bash hardware/bench/pc/image.sh "$kernel" "$work/pc"
pin=$(sha256sum < "$work/pc/bench.img" | cut -d' ' -f1)
python3 -B -m hardware.bench.pc.run "$work/pc/bench.img" "$work/pc-shots" --sha256 "$pin" --late-keyboard
~~~

The builder creates a 192 MiB GPT file with FAT32 ESP and `EFI/BOOT/BOOTX64.EFI`. It verifies readback of the boot files and retains `bench.config`. Preserve the original digest separately. The harness checks the pinned RAM copy, GPT and both candidate mode markers. It rejects a mixed or lab image. A marker is a mix-up check only. Use trusted builds exclusively.

构建器生成 192 MiB GPT 文件，含 FAT32 ESP 和 `EFI/BOOT/BOOTX64.EFI`，回读核对启动文件并保留 `bench.config`。原摘要应另行保管。验证器在内存副本上核对摘要、GPT 和两处候选标识，拒绝混用或实验镜像。标识仅防误用，只能运行可信构建。

The two standard cold boots use fresh OVMF variables, no NIC and a read-only emulated USB image. Compare `summary.png`, `2-guide.png`, `4-confirm.png`, `7-stopped.png` and `no_keys.png` in `pc-shots`. Fixed UART page transitions, framebuffer changes, category rows and USB read/write counters are checked. The second boot omits the keyboard. JSON describes QEMU evidence only.

两次标准冷启动分别使用新的 OVMF 变量副本，禁用网卡，只读挂接虚拟 USB 镜像。可在 `pc-shots` 中对比上述概览、指南、确认、停止与无键盘画面。验证涵盖固定串口页面序列、画面变化、类别状态行及虚拟 USB 读写计数。第二次启动不接键盘。JSON 只记录仿真证据。

The optional `--late-keyboard` adds a third cold boot. QMP attaches the keyboard two seconds after OVMF announces `BdsDxe: starting Boot` on the serial console. This interval excludes firmware startup. The same key sequence and display checks must pass, with separate screenshots under `pc-shots/late`. For silent firmware the fallback trigger is 2 MiB of reads on the same virtual USB device. The trigger wait is limited to 45 seconds and the report identifies the trigger used. Early read-only mounting of the shared devtmpfs can leave a USB keyboard visible in sysfs without an openable event node. The candidate waits for enumeration before mounting devtmpfs.

可选的 `--late-keyboard` 增加第三次冷启动。OVMF 通过串口报告 `BdsDxe: starting Boot` 两秒后，QMP 才接入键盘，计时不包含固件启动耗时。此项要求通过相同的按键序列和显示检查，另存截图至 `pc-shots/late`。若固件无串口提示，则以同一虚拟 USB 设备读取累计 2 MiB 为备用触发条件。触发等待上限 45 秒，报告标明实际触发方式。过早只读挂载共享 devtmpfs 可能导致 sysfs 已能观察到 USB 键盘但无法打开事件节点。候选镜像先等待枚举再挂载 devtmpfs。

## Local console / 本地控制台

| Action / 操作 | Result / 结果 |
|---|---|
| H | Read the limits of this observation. / 查看观察范围与限制。 |
| R | Refresh the same bounded hardware categories from the overview or guide. / 从概览或指南重新扫描同一组有限硬件类别。 |
| Q → N | Cancel stop and return to the overview. / 取消停止并刷新概览。 |
| Q → Y | End the observer permanently for this boot. The machine stays on. / 本次启动永久停止观察，设备仍然通电。 |

Linux omits the block and network layers and disables EFI runtime services. PID 1 prepares read-only sysfs and devtmpfs, disables normal console keyboard translation and waits 3–9 seconds for USB enumeration. It selects the first USB input device among event0–63 supporting all five keys. The observer drops privileges and processes key presses only. No raw keys or identifiers are logged. COM1 at 115200 baud carries fixed categories and page names. A missing keyboard ends the observer after one report. Disconnect, event loss, 4,096 input events or about five minutes also end observation. There is no login, installer, reboot or power command.

Linux 未编入块设备和网络层，禁用 EFI 运行时服务。PID 1 准备只读 sysfs 与 devtmpfs，禁用控制台常规键盘转换，等待 USB 枚举 3–9 秒。在 event0–63 中选择首个支持五个操作键的 USB 输入设备。观察器降权后仅处理按下事件，不记录原始按键或设备标识。COM1 以 115200 波特率输出固定类别和页面名。无键盘时报告一次后结束观察。断开键盘、事件丢失、累计 4096 个输入事件或约五分钟到时也会结束观察。无登录、安装、重启或电源命令。

## Recovery boundary / 恢复边界

This procedure runs entirely in emulation. It grants no permission to prepare media or boot a physical PC. Future physical validation requires a separately authorized isolated test machine, disposable media, a reviewed firmware policy and an independently tested recovery path. Keep Secure Boot policy intact. Firmware may write its own variables. A blank display, missing controls or ambiguous result is a stop condition. Use the approved recovery procedure. A controller match cannot establish disk availability, acceleration or safe recovery.

本流程仅限仿真，不授权写入介质或启动实机。实机验证需另行批准隔离测试机、可覆盖介质、经审核的固件策略和已独立验证的救援路径。保留原安全启动策略。固件可能自行更新变量。黑屏、无控制键或结果不明确时须停止并按批准的方案恢复。控制器匹配无法证明磁盘可用、图形加速或安全恢复。
