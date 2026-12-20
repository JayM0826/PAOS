# ESP32-S3 · Persistent status checkpoints / 持久化状态检查点

[ESP-IDF app / 应用](esp-idf/main/main.c) · [Oracle / 验证器](verify.py) · [CI / 自动检查](../../../.github/workflows/bench-micro.yml) · [Read-only board probe / 只读板级探测](../../../distribution/triad/rtos/README.md)

The ESP-IDF bench runs one UART0 request per boot. It keeps a 16-byte public handle and a sequence number in NVS. The status command verifies the board model, flash configuration and saved state before reporting the new checkpoint. Use only private, disposable emulator copies. The [prior probe](../../../distribution/triad/rtos/probe.h) remains read-only.

本 ESP-IDF 台架每次启动只处理一条 UART0 请求。NVS 保存 16 字节公开标记和序号。状态命令核验芯片型号、闪存配置和保存状态，再报告新检查点。仅使用仿真器的私有一次性副本。原板级探测保持只读。

## UART0 protocol / 串口协议

Wait for `PAOS HANDLE READY`. Send one of these exact ASCII commands with a single LF terminator. The firmware accepts at most eight printable characters and waits up to five seconds per byte. After its one reply it prints `PAOS HANDLE END` and suspends. A bad command, incompatible store or failed check returns `DENY`.

等待 `PAOS HANDLE READY`，发送下列 ASCII 命令之一并以单个 LF 结束。最多八个可打印字符，每字节最多等待五秒。固件回复一次后输出 `PAOS HANDLE END` 并挂起。命令不合法、存储不兼容或核验失败时返回 `DENY`。

| Request / 请求 | Behavior / 行为 |
| --- | --- |
| `CREATE 1` | Require completely blank NVS. Generate a handle with `esp_fill_random`, save checkpoint zero and return `HANDLE` with 32 lowercase hex digits. 仅在 NVS 完全空白时生成标记、保存零号检查点并返回 32 位小写十六进制标记。 |
| `READ 1` | Validate both records and return the same handle without advancing the counter. 核验两条记录并读回相同标记，不增加计数。 |
| `STATUS 1` | Advance the checkpoint, commit, reopen and verify before replying. The first response is `STATUS 1 ESP32S3 FLASH 2097152 NVS OK`. 检查点递增后提交、重新打开并回读核对。首次回复如左，后续仅序号递增。 |

The counter tracks committed status checkpoints. A reset before the command leaves it unchanged. A lost reply after the commit can leave it advanced. Stop on uncertain delivery. At 4,294,967,295 further increments are refused. The [ESP-IDF flash API](https://github.com/espressif/esp-idf/blob/v5.5.6/components/spi_flash/include/esp_flash.h#L142-L165) reports the **configured** 2 MiB capacity here. `NVS OK` means the expected record was read back. Physical flash capacity, lifetime and wear remain untested.

计数器记录已提交的状态检查点。尚未执行命令就重启不会增加计数。提交后若回复丢失，序号可能已经递增。结果未明时停止。序号达 4,294,967,295 后拒绝继续递增。此处 ESP-IDF 闪存接口报告的是**配置容量** 2 MiB。`NVS OK` 仅表示成功回读预期记录。物理容量、寿命和磨损尚未测试。

## Persistence and limits / 持久化与边界

The `paos` namespace holds `handle_v1` and a 28-byte `status_v1` blob. On ESP32-S3 the latter contains `PS95`, a copy of the handle, the little-endian 32-bit sequence and its bitwise complement. Both records must agree. The earlier handle-only format is refused and never silently migrated. The app never requests an NVS erase. Recovery by the NVS library may still modify damaged metadata.

`paos` 命名空间保存 `handle_v1` 和 28 字节的 `status_v1`。后者依次为 `PS95`、标记副本、32 位小端序号及其按位取反值。两份记录必须一致。旧版仅含标记的存储会被拒绝，不做静默迁移。应用不请求擦除 NVS。NVS 库执行恢复时仍可能修改损坏的元数据。

A copied flash image can reproduce or roll back the state. A fully erased partition looks new. Do not grant access based on the handle or sequence. No device secret is embedded. No authentication, unique hardware identity, entropy guarantee or unexpected power-loss tolerance was tested. CI retains only the pristine firmware, redacted result and checksums.

复制闪存可以重现或回滚状态。完全擦除的分区看起来与新分区相同。禁止凭标记或序号授权。固件不预装设备秘密。此实验未验证身份认证、硬件唯一性、随机源强度或意外断电耐受性。CI 仅保留空白固件、脱敏结果和校验清单。

| Boot / 启动 | Verification / 核查 |
| --- | --- |
| 1–2 | Empty read and wrong creation version denied, flash unchanged. 空白读取和错误创建版本被拒，闪存不变。 |
| 3–6 | Create once, read twice, reject intervening replacement. Only NVS changes on creation. 创建一次、读回两次、中途拒绝替换。仅创建时改写 NVS。 |
| 7–8 | Zero-filled NVS copy rejects creation and read. NVS 全零副本拒绝创建和读取。 |
| 9–11 | Flip one bit of the initial status marker on a copy. Status, read and replacement denied. 在副本上翻转初始状态标记的一位，拒绝状态、读取和替换请求。 |
| 12 | Restore the valid copy. Reject `STATUS 10` without writing. 恢复有效副本，拒绝超长请求且不写入。 |
| 13–18 | Alternate status and read across six boots. Verify saved checkpoints 1, 2, 3, unchanged handle and stable bytes outside NVS. 六次启动交替执行状态更新与读取，核对已保存的检查点 1、2、3，标记和 NVS 外字节保持不变。 |

## Reproduce / 复现

Use Linux x86-64, Python 3.11+, a trusted checkout and the pinned ESP-IDF v5.5.6 environment from the workflow. Run from the repository root. The verifier checks the executable SHA-256 before starting esp-emu 1.5.0. The test uses a raw merged ESP32-S3 image with a 2 MiB flash geometry and default NVS starting at 0x9000 with length 0x6000. All eighteen boots run as separate emulator processes. This exercises orderly flash saves.

在 Linux x86-64、Python 3.11 及以上版本的可信检出目录，使用工作流固定的 ESP-IDF v5.5.6 环境，从仓库根目录执行。验证器在启动 esp-emu 1.5.0 前核对可执行文件的 SHA-256。实验采用 ESP32-S3 原始合并镜像，闪存 2 MiB，默认 NVS 起点 0x9000，长度 0x6000。十八次启动各用独立进程，验证正常退出时保存闪存。

```sh
set -eu
out=$(mktemp -d)
cp -a hardware/bench/micro/esp-idf "$out/bench"
(cd "$out/bench" && IDF_TARGET=esp32s3 idf.py merge-bin -f raw --flash-offset 0x0 -o "$out/bench.bin")
python3 -B -m unittest hardware.bench.micro.test_verify
emu=$(bash profiles/micro/bench/install_esp_emu.sh "$out/emu")
python3 -B hardware/bench/micro/verify.py "$emu" "$out/bench.bin" > "$out/report.json"
(cd "$out" && sha256sum bench.bin report.json > SHA256SUMS)
```

For an existing CI package, unpack `micro-bench-esp32s3` into a fresh directory and set `out` to its absolute path. Run `(cd "$out" && sha256sum -c SHA256SUMS)`, then rerun the verifier with the pinned emulator. Expect `boots=18`, `denials=9`, `reads_after_creation=5`, `checkpoint_sequence=[1, 2, 3]` and `hardware=not_run`. The unsigned artifact expires after one day. No flashing, physical activation or release is included.

使用已有 CI 包时，把 `micro-bench-esp32s3` 解压到新目录，将 `out` 设为绝对路径。执行 `(cd "$out" && sha256sum -c SHA256SUMS)`，用固定版本仿真器复跑验证器。预期启动 18 次、拒绝 9 次、创建后成功读回 5 次，检查点序号为 1、2、3，实机状态仍为未运行。未签名产物保留一天，不涉及烧录、设备激活或公开发布。
