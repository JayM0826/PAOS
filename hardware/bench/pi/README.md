# Pi 3B bench · 树莓派 3B 台架

[Board build / 板级构建](../../armboard/README.md) · [Review checklist / 评审清单](../../ports/README.md) · [Raspberry Pi boot files / 厂商引导文件说明](https://www.raspberrypi.com/documentation/computers/configuration.html#boot-folder-contents)

**Local batch 82 evidence / 第 82 批本地记录** · A separate private candidate was assembled from the [Debian trixie package](https://packages.debian.org/trixie/raspi-firmware) `1.20240424+ds-6` after two reviewers checked the signed archive index. The [copyright notice](https://metadata.ftp-master.debian.org/changelogs/non-free-firmware/r/raspi-firmware/raspi-firmware_1.20240424%2Bds-6_copyright) accompanies the local image. No vendor binaries are stored here. The candidate passed readback and direct kernel emulation. No firmware boot or device qualification.

另有一份本地私用候选镜像，使用两名复核者分别核对签名归档索引后的 Debian 同版配套文件组装。版权说明与本地镜像一同保存。仓库不含厂商二进制。回读与内核直启仿真通过，未验证厂商固件引导或实机兼容性。

| SHA-256 | Value / 值 |
|---|---|
| Debian archive / 软件包 | `f95a3d3c41df10bac33580be91b595efa1e126ad5e4b7eca75ce26fbbc69af06` |
| Vendor manifest / 厂商文件清单 | `341fe4f6c4212be41efec19c95f10e025e0cd7230a8e4634378567c135d12901` |
| Board manifest / 板级清单 | `a40f65ad6c915e14cbb2fdc51c1815c3ed7c6a7631362f76e568b320d7f426b0` |
| Local volume / 本地卷 | `ad8d2cc3a96a7d63f735c2e4673f969bcf4c51e91d9b6bbb8d69b4401b9d2eab` |

The hashes identify these particular inputs and output. Review other revisions independently. / 摘要仅标识本次输入输出，其他版本另行复核。

This tool creates a **local candidate image file** for the BCM2837 Raspberry Pi 3 Model B. Output is a 64 MiB MBR disk with one FAT32 partition beginning at sector 2048. No physical device is opened for writing. A successful build confirms the partition, file readback and direct QEMU probe only. It never approves activation.

本工具仅为 BCM2837 树莓派 3B 生成**本地候选镜像文件**。镜像为 64 MiB，采用 MBR，唯一的 FAT32 分区从扇区 2048 开始。工具不打开实物设备写入。通过仅表示分区、文件回读和 QEMU 直启探测符合预期，不授予激活权限。

## Inputs / 输入

Use an isolated Linux account without elevation, Python 3.11+, dosfstools, mtools, QEMU with `raspi3b`, and a private local working directory. Run from the repository root. Stop all concurrent writers. Keep the destination outside both input trees. Use an ordinary file path that does not exist yet.

使用隔离的 Linux 普通账户、Python 3.11 及以上、dosfstools、mtools、支持 `raspi3b` 的 QEMU 和私有本地目录。在仓库根目录运行，停止并发写入。目标必须是两个输入目录之外尚不存在的普通文件路径。

1. `BUNDLE` is the complete [Pi 3B output](../../armboard/README.md). Obtain the trusted SHA-256 of its `SHA256SUMS` separately as `BOARD_PIN`. Only its five `boot/` files enter the image. The emulated controller stays outside the card.
2. `VENDOR` must contain exactly `bootcode.bin`, `fixup.dat`, `start.elf` and `SHA256SUMS`. Supply these locally from an independently reviewed, authorized Pi 3B firmware set. Keep the matching base firmware and fixup from one revision. No automatic download or redistribution. The manifest contains three lowercase SHA-256 digests in that file order, each followed by two spaces, the bare filename and LF.
3. Obtain `VENDOR_PIN`, the SHA-256 of this vendor manifest, through an independent trusted channel. Computing a pin from arbitrary files at assembly time does not establish provenance. The tool verifies bytes and bounds. A reviewer must establish permission and compatibility. Without these inputs the build must stop. Keep the resulting image private.

1. `BUNDLE` 是[树莓派 3B 的完整构建产物](../../armboard/README.md)。从独立可信渠道取得其 `SHA256SUMS` 的 SHA-256，填入 `BOARD_PIN`。镜像只含其中 `boot/` 下的五个文件，仿真控制器不入卡。
2. `VENDOR` 仅含 `bootcode.bin`、`fixup.dat`、`start.elf` 和 `SHA256SUMS`。使用本地提供、独立评审且获授权的 3B 固件，基础固件和修正文件须来自同一配套版本。不自动下载或再分发。清单按上述顺序列出三个文件，每行由小写 SHA-256、两个空格、纯文件名及 LF 组成。
3. 通过独立可信渠道取得厂商清单的 SHA-256，填入 `VENDOR_PIN`。组装时自行对任意文件取摘要不能证明来源。工具负责核对字节和大小，授权及兼容性须由评审确认。缺少输入即停止，镜像仅供私下台架使用。

```sh
python3 -B -m hardware.bench.pi build "$BUNDLE" "$VENDOR" "$WORK/pi3b.img" \
  --board-sha256 "$BOARD_PIN" --vendor-sha256 "$VENDOR_PIN"
```

The temporary file passes read-only filesystem checks, then the program reads all eight files through the disk partition offset. It boots the extracted kernel, DTB and probe initramfs through [the existing guest](../../armboard/check.py). QEMU attaches a separate empty virtual SD card and bypasses the vendor firmware. Only after the expected serial sequence does the tool publish the new private file. Save its `image_sha256` separately. The report always sets `physical_evidence=not_run`, `firmware_boot_verified=false` and `activation_allowed=false`.

临时文件通过只读文件系统检查，再按镜像分区偏移回读全部八个文件。从中提取内核、设备树及探测内存盘，交给[原有来宾](../../armboard/check.py)启动。QEMU 使用单独的空白虚拟 SD 卡，跳过厂商固件。串口序列符合预期后才生成私有目标文件。请另存报告中的 `image_sha256`。报告始终标明实物未测、固件启动未验、激活未获授权。

## Serial evidence and recovery / 串口证据与恢复

For a later, separately authorized test, review the exact board revision, power, GPIO14/15 PL011 routing and 115200 UART configuration, isolated logging and an independent known-good recovery card. Preserve the original card untouched. If the probe stalls, reports an unknown card or emits an unexpected label, stop. Follow the approved board shutdown procedure before returning to the known-good medium. Do not retry by modifying the original card. No physical activation steps are automated here.

后续若另获实机授权，先核对板型修订、供电、GPIO14/15 的 PL011 路由和 115200 串口配置、隔离记录环境及独立可靠的救援卡。保留原卡不动。探测停滞、卡状态未知或标签异常均须停止。按获批的板级关机流程恢复到可靠介质。不要修改原卡重试。这里不自动执行任何设备激活步骤。

Validate only the following three consecutive lines from a previously reviewed, complete capture. Use consistent LF or CRLF including the final newline. Retain the original evidence privately. The excerpt and digest cannot establish board identity, boot source or absence of errors elsewhere.

仅校验已经完整审阅的采集记录中连续出现的以下三行。统一使用 LF 或 CRLF，末尾也须换行。原始证据私下保留。摘录和摘要不能证明板卡身份、引导来源或其他位置无报错。

```text
PAOS BOARD pi3b ttyAMA0
PAOS MMC seen
PAOS PROBE DONE
```

```sh
python3 -B -m hardware.bench.pi serial "$EXCERPT" --sha256 "$EXCERPT_PIN"
```

## Reproduction / 复验

```sh
PAOS_PI3B_OUT="$BUNDLE" PAOS_PI3B_SHA256="$BOARD_PIN" \
  python3 -B -m unittest -v hardware.bench.pi.test_pi
```

Without `PAOS_PI3B_OUT` the integrated test skips. It uses disposable **synthetic vendor data** to test assembly failures, FAT readback and the real extracted QEMU guest. The synthetic card never leaves the test directory. No vendor firmware or physical boot was tested.

缺少 `PAOS_PI3B_OUT` 会跳过集成测试。测试使用一次性**厂商文件替身**检查组装拒绝、FAT 回读和真实提取的 QEMU 来宾。替身镜像仅存在于测试目录。不代表厂商固件或实机引导测试。
