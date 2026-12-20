# ESP32-S3 · Keep a bench handle across boots / 跨启动保留台架标记

[ESP-IDF app / 应用](esp-idf/main/main.c) · [Oracle / 验证器](verify.py) · [CI / 自动检查](../../../.github/workflows/bench-micro.yml) · [Read-only board probe / 只读板级探测](../../../distribution/triad/rtos/README.md)

One ESP32-S3 application creates a 16-byte public handle in an empty NVS partition and reads it on subsequent boots. Use only a disposable emulator copy. The [prior probe](../../../distribution/triad/rtos/probe.h) remains read-only. This bench intentionally writes to its private virtual flash when initialized. Neither a physical board nor a provider is required.

此 ESP32-S3 应用在空白 NVS 分区创建 16 字节公开标记，后续启动可读回。仅对仿真器的一次性副本操作。原有板级探测保持只读。本台架初始化时需要写入私有虚拟闪存，无需实物板卡或模型服务。

## What the check establishes / 检查边界

The handle tests storage continuity. Anyone with a copied flash image or an observed value can reproduce it. No authentication, private-key possession, device uniqueness, entropy guarantee, anti-rollback or resistance to power loss is claimed. A fully erased partition looks new. Do not use this handle to grant access. The firmware contains no preinstalled device secret. CI keeps neither the handle nor the written image.

标记用于验证存储连续性。复制闪存或观察到标记的人也能复现它。此测试不验证身份认证、私钥持有、设备唯一性、随机源强度、防回滚或掉电耐久性。完全擦除的分区看起来与新分区相同。禁止凭该标记授权。固件不预装设备秘密。CI 不保留生成的标记和写入后的镜像。

Each boot processes one ASCII request through UART0 after `PAOS HANDLE READY`. Use a single LF terminator. Only `CREATE 1` on a completely blank default NVS partition may initialize a handle via `esp_fill_random`. The app commits the blob, closes the store and reads back the saved value before replying. `READ 1` requests the stored record. Invalid requests and failed checks return `DENY`. The app never requests an NVS erase. NVS initialization may still modify metadata during recovery.

每次启动在 `PAOS HANDLE READY` 后通过 UART0 处理一条 ASCII 请求，用单个 LF 结束。仅当默认 NVS 分区完全空白时，`CREATE 1` 才能通过 `esp_fill_random` 初始化标记。应用提交记录、关闭存储并读回核对后才回复。`READ 1` 请求已存记录。无效请求或检查不通过返回 `DENY`。应用不请求擦除 NVS，初始化恢复仍可能修改分区元数据。

| Boot / 启动 | Input / 输入 | Expected observation / 预期结果 |
|---|---|---|
| 1–2 | `READ 1`, `CREATE 2` | Empty read and wrong version denied / 空白读取和错误版本被拒 |
| 3 | `CREATE 1` | Save state on emulator exit. Only NVS bytes may change / 退出时保存状态，只有 NVS 字节可变 |
| 4–6 | `READ 1`, `CREATE 1`, `READ 1` | Same handle twice, intervening replacement denied and saved bytes unchanged / 两次读回同一标记，中途拒绝替换，保存内容不变 |
| 7–8 | `CREATE 1`, `READ 1` | Zero-filled NVS, both denied / NVS 副本全部填零，两次均拒绝 |

## Reproduce / 复现

Use Linux x86-64, Python 3.11+, a trusted checkout and the pinned ESP-IDF v5.5.6 environment from the workflow. Run from the repository root. The verifier checks the executable SHA-256 before starting esp-emu 1.5.0. The test uses a raw merged ESP32-S3 image with a 2 MiB flash geometry and default NVS starting at 0x9000 with length 0x6000. All eight boots run as separate emulator processes. This exercises orderly flash saves.

在 Linux x86-64、Python 3.11 及以上版本的可信检出目录，使用工作流固定的 ESP-IDF v5.5.6 环境，从仓库根目录执行。验证器在启动 esp-emu 1.5.0 前核对可执行文件的 SHA-256。实验采用 ESP32-S3 原始合并镜像，闪存 2 MiB，默认 NVS 起点 0x9000，长度 0x6000。八次启动各用独立进程，验证正常退出时保存闪存。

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

For an existing CI package, unpack `micro-bench-esp32s3` into a fresh directory and set `out` to its absolute path. Run `(cd "$out" && sha256sum -c SHA256SUMS)`, then rerun the verifier with the pinned emulator. Expect `boots=8`, `denials=5`, `reads_after_creation=2` and `hardware=not_run`. The unsigned artifact expires after one day. No flashing, physical activation or release is included.

使用已有 CI 包时，把 `micro-bench-esp32s3` 解压到新目录，将 `out` 设为绝对路径。执行 `(cd "$out" && sha256sum -c SHA256SUMS)`，用固定版本仿真器复跑验证器。预期启动 8 次、拒绝 5 次、创建后成功读回 2 次，实机状态仍为未运行。未签名产物保留一天，不涉及烧录、设备激活或公开发布。
