# Two USB boots and one task / 两次 USB 启动，一项任务

Run in the trusted Debian Linux builder as an ordinary user. Use the [assistant image](image.sh), reviewed [Micro firmware](../indicator/README.md), Python 3.11+, Pillow and the builder's fonts, QEMU x86 and Arm, OVMF, OpenSSL and e2fsprogs. Prepare two empty, private output directories. All paths must be absolute and free of symlinks. The examples assume `$USB` and `$ELF` name those regular files. No host network, administrative privileges or physical drive is required.

以普通用户在受信 Debian Linux 构建环境运行。使用[助理镜像](image.sh)和已复核的 [Micro 固件](../indicator/README.md)，需要 Python 3.11 以上、Pillow、构建字体、x86 与 Arm 版 QEMU、OVMF、OpenSSL 及 e2fsprogs。路径均须为绝对路径且不经过符号链接。以下命令假定 `$USB` 与 `$ELF` 已指向对应普通文件，并分别创建私有空目录。无需宿主网络、管理权限或实物磁盘。

```sh
normal=$(mktemp -d)
cut=$(mktemp -d)
python3 -B -m distribution.assistant.run "$USB" "$ELF" "$normal" --approve
python3 -B -m distribution.assistant.run "$USB" "$ELF" "$cut" --approve --cut --query 'show memory usage'
python3 -B -m distribution.assistant.evidence "$normal"
python3 -B -m distribution.assistant.evidence "$cut" --cut
python3 -B -m unittest distribution.assistant.test_run distribution.fabric.test_run
```

1. `--approve` authorizes one automated simulation, including temporary device enrollment and the virtual keyboard's confirmation. Three isolated guests cold-boot the same read-only USB image. The Edge guest connects to Cortex-M3 over a dedicated local channel.
2. After checking the initial display, QMP types `compare device memory` by default or `show memory usage`, then Enter. Only after the confirmation display matches the requested query does QMP press `y`. The runner may resample stale pixels. It never resends keystrokes or tasks.
3. The desktop alone gets a new anonymous 32 MiB RAM file as its virtual state disk. The formatter has no caller-supplied target path. The runner never mounts the volume. With `--cut`, a guest marker prevents result display after the durable commit. The runner requires that commit, kills just the desktop VM and verifies the termination signal. Otherwise it captures the visible result and requires clean shutdown.
4. After the peers exit and Micro stops, a fresh VM boots the USB again with the same state disk, fresh firmware variables and the public enrollment CA. It receives no NIC, peer key or Micro. The restored winner must match the first boot. The RAM file disappears after this experiment.

1. `--approve` 仅批准本轮自动仿真，包括临时设备登记和虚拟键盘确认。三台隔离来宾从同一份只读 USB 镜像冷启动，Edge 经专用本地通道连接 Cortex-M3。
2. 核对初始画面后，QMP 默认输入 `compare device memory`，也可指定 `show memory usage`，然后按回车。只有确认画面与指定问题一致，才单独按下 `y`。允许重读未刷新的画面，绝不重复按键或派发任务。
3. 仅桌面来宾挂入一个全新的 32 MiB 匿名内存文件作为虚拟状态盘。格式化目标不能通过参数指定，宿主不挂载文件系统。使用 `--cut` 时，来宾提交持久记录后暂停显示结果。驱动仅在收到提交事件后强制终止桌面虚拟机并核对终止信号。普通流程则截取结果画面，要求正常关机。
4. 其他来宾退出并停止 Micro 后，全新虚拟机使用同一 USB 镜像和状态盘再次启动，使用新的固件变量，仅提供首轮公开 CA。恢复启动不接网卡、对端私钥或 Micro。恢复的推荐设备必须与首轮一致。实验结束即释放匿名状态盘。

The [verifier](evidence.py) checks four logs and the query, confirmation and restored frames, plus the result frame only on normal shutdown. The runner also compares the requested query and fresh enrollment digest. This tests guest restart under emulation with automated consent. Hardware power loss, long-term storage, a human approval ceremony and live provider inference remain unverified.

[核验工具](evidence.py)检查四份日志及查询、确认、恢复画面，正常关机时还检查结果画面。驱动另行比对指定问题和当次登记摘要。验证范围为仿真来宾在自动确认后的重启恢复。真实硬件掉电、长期存储、真人授权体验及真实线上模型推理仍待验证。

## Compare runtime behavior / 比对运行行为

After both trials, run the [profile check](../corelab/PROFILES.md) with the reviewed CLI used for the image, `/usr/bin/clang` and an executable temporary directory. It verifies both recordings and exercises a new five-step task against the C indicator session on the host. The original [guest task](CORE.md) also includes inference. The checker never contacts the guests or repeats inference. Collect the image and firmware digests separately. Recordings alone cannot identify which build ran.

两次实验结束后，使用构建该镜像时经审核的 CLI、`/usr/bin/clang` 和允许执行文件的临时目录运行[规格核查](../corelab/PROFILES.md)。工具先核对两份记录，再在宿主新建五步任务，联验 C 指示器状态机。原[来宾任务](CORE.md)还包括推理步骤。核查过程不连接来宾、不重复推理。镜像和固件摘要须另外留存，仅凭记录无法判定运行了哪一版构建。

```sh
python3 -B -m distribution.corelab.profiles /inputs/paos "$normal" "$cut"
```
