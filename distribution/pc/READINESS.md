# PC Live readiness review / PC Live 准入材料复核

Batch 23 / 第 23 批 · G6 WP-062 · REQ-089–093 · G3 WP-033A/B · [Roadmap / 路线图](../../docs/PAOS-LIVE-ROADMAP.md) · [PC target / PC 目标](../../hardware/targets/pc-live-x86_64.json)

**Physical activation stays blocked.** This packet reports missing prerequisites and checks records from an isolated x86_64 PC emulation run. It never approves a device, mounts an image, boots a guest, changes firmware or probes the host.

**实机激活始终受阻。** 本材料列出缺项，核对隔离的 x86_64 PC 仿真记录。工具不批准设备、不挂载镜像、不启动访客、不修改固件，也不探测宿主硬件。

## Read the packet / 读取材料

Run from a trusted source checkout with Python 3.11 or later. The first command prints a gap report and deliberately exits with code 1. For the second, replace the directory and both placeholders. Use the exact commit built by CI and the expected image SHA-256 from a trusted record independent of the extracted files. Both hashes must be lowercase hexadecimal.

在可信源码根目录使用 Python 3.11 或更高版本。第一条命令列出缺项，按设计返回 1。第二条命令需替换目录及两个占位符。从解压文件以外的可信记录取得 CI 实际构建的提交和预期镜像 SHA-256，两者均用小写十六进制。

```sh
python -B distribution/pc/readiness.py
python -B distribution/pc/readiness.py ./pc-live-x86_64 --commit COMMIT40 --image-sha256 SHA256
python -B -m unittest discover -s distribution/pc -p test_readiness.py
python -B -m unittest discover -s distribution/qemu -p test_rating_replay.py
```

Use a complete, extracted [CI export](ci.sh) in a private local directory that no process is modifying. Point to the directory containing `SHA256SUMS` and `paos-live-x86_64.img`. Use ordinary files without links or parent traversal. The verifier reads fixed filenames only. It never runs code from the export. Tests use synthetic records and a blank GPT partition.

将完整的 [CI 归档](ci.sh)解压至独占且内容稳定的本地目录。传入直接包含 `SHA256SUMS` 和 `paos-live-x86_64.img` 的目录。仅用普通文件，路径不含链接或上级目录跳转。工具只读固定文件名，不执行归档内的代码。测试使用合成记录和空白 GPT 分区。

| JSON field / JSON 字段 | Meaning / 含义 |
| --- | --- |
| `packet=incomplete` | No archive. Inspect `missing_physical`. Exit 1. / 未提供归档。查看 `missing_physical`，退出码 1。 |
| `packet=rejected` | Missing or inconsistent evidence or invalid arguments. Exit 1. Keep the original files and check the failing stage in CI. / 证据缺失、不一致或参数有误。退出码 1。保留原件，从 CI 分阶段排查。 |
| `packet=emulation_records_matched` | Checked records agree. Exit 0. The archive cannot authenticate its own provenance or prove screen behavior. / 受检记录一致，退出码 0。归档自身不能证明来源或画面行为。 |
| `activation_allowed=false`, `physical=blocked`, `physical_evidence=not_run` | Fixed for all three results. There is no authorization option. / 三种结果均固定返回上述值，不提供授权入口。 |

## Evidence required / 必要证据

- **Build.** Check the [target revision](target.py), source commit, successful result, two matching builds, declared drivers, packaged components, kernel and PAOS binary inputs. Verify checksums for consumed files, the 192 MiB image digest and both GPT copies. FAT contents and actual boot behavior require the original CI checks.
- **构建。** 核对[目标修订](target.py)、源码提交、成功结果、两次构建的一致性、声明驱动、打包组件、内核与 PAOS 二进制输入。校验读取文件的摘要、192 MiB 镜像摘要及两份 GPT。FAT 内容和真实启动行为仍需原 CI 检查。

- **Boot.** Match [boot evidence](boot_test.py) against OVMF code and initial variable digests, positive virtual USB reads, EFI and RAM markers, seven screenshot files and controlled shutdown. A repeated snapshot must match exactly. Refresh advances ID and time, preserves total memory and bounds available memory. A text fallback alone cannot satisfy graphical acceptance.
- **启动。** 将[启动记录](boot_test.py)与 OVMF 固件和初始变量摘要、虚拟 U 盘读取量、EFI 与内存标记、七张截图文件和受控关机结果交叉核对。同一快照逐项相同。刷新后编号与时间递增、内存总量一致、可用量在范围内。仅有文本回退无法通过图形验收。

- **Protection.** Require [protection records](protection.py) and the second boot log. Check zero writes and discards, unchanged simulated SATA contents, no block mounts or swap, tmpfs state, text fallback and shutdown. Separate initial firmware enumeration from the session. Boot order and entries must agree at readiness and shutdown. Missing and damaged USB cases each require ten seconds of firmware-only observation. Firmware fallback before PAOS starts is separate. Writes after another OS takes over belong to that OS.
- **保护。** 要求[保护记录](protection.py)和第二次启动串口日志。核对写入和丢弃均为零、模拟 SATA 内盘内容不变、无块设备挂载或交换空间、状态在 tmpfs、文本回退和关机。固件初次枚举单独记录，就绪与关机时的启动顺序及条目必须一致。缺盘和坏盘分别需观察十秒，仅看到固件行为。PAOS 启动前的固件回退单列，原系统接管后的写入归原系统。

- **Rescue.** Check the [diskless rescue](rescue.py) marker, normal exit and separate BusyBox initramfs. Direct kernel boot in q35/TCG bypasses the primary medium but shares the kernel and emulator. It cannot prove recovery through an independent physical boot chain.
- **救援。** 核对[无盘救援](rescue.py)标记、正常退出和独立的 BusyBox initramfs。q35/TCG 直接加载内核，绕开主介质，仍共用内核和模拟器。独立实机救援链尚待验证。

- **Rating.** [Offline replay](../qemu/rating_replay.py) recalculates six synthetic `status-v1` answers per profile. Scores of 50 and 66 exercise selection, reselection and refusal with zero dispatch and charge. `rating_replay=offline_fixture_only` leaves `model_measurement=not_run`. Actual model scores require separate raw predictions and provenance.
- **评级。** [离线复算](../qemu/rating_replay.py)按每个配置六条合成的 `status-v1` 答案重算。50 分与 66 分用于验证选择、重选和拒绝，派发与扣费均为零。`rating_replay=offline_fixture_only` 时 `model_measurement=not_run`。模型实测评分需另附原始预测及来源。

## Separate physical review / 实机另行验收

Record the dedicated machine model, board revision, firmware version, current Secure Boot trust and actual drivers. Preserve existing policy. Verify independent rescue media, controller, loader and state, and document shared firmware and power risks. A virtual Bochs display cannot establish physical display support. Require separate owner approval for the specific PC and removable medium, media readback, cold boot, write monitoring and recovery evidence. Keep hardware blocked for any unknown dependency, changed boot entry, unexplained write or failed recovery. No release or gate advancement follows from this report.

记录专用机器型号、主板修订、固件版本、现有安全启动信任关系和实际驱动。保留现有策略。核对独立救援介质、控制器、引导器与状态，列明共用固件和供电风险。Bochs 虚拟显示结果不能证明实体显示支持。指定 PC 和可移动介质需单独取得所有者授权，实机验收另需介质回读、冷启动、写入监测与恢复证据。依赖不明、启动项变化、写入无法解释或恢复失败时，实机仍受阻。本报告不触发发布或门槛推进。
