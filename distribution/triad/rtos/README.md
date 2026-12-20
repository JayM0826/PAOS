# ESP32-S3 · Two RTOS ports / 两种 RTOS 适配

The [FreeRTOS task](esp-idf/main/main.c) and [Zephyr main thread](zephyr/main.c) attach UART0 to the same [Micro dispatcher](../micro/runtime.h) as the Cortex-M3 lab. They publish the same two capabilities at boot. The simulated lamp state lasts one boot. No GPIO, network service, authenticated transport or physical device is involved.

[FreeRTOS 任务](esp-idf/main/main.c)和 [Zephyr 主线程](zephyr/main.c)通过串口 0 接入 Cortex-M3 实验共用的 [Micro 指令处理程序](../micro/runtime.h)。启动后均发布两种能力。模拟灯状态仅在一次启动内有效，未涉及 GPIO、网络服务、认证传输或实物设备。

## Read-only board probe / 只读板级探测

The [probe](probe.h) is a separate build for the ESP32-S3 DevKitC candidate. The ESP-IDF variant uses target `esp32s3`, installs the UART0 driver, checks the chip model reported by `esp_chip_info` and requires the ESP timer to advance across a FreeRTOS delay. The Zephyr variant targets `esp32s3_devkitc/esp32s3/procpu`, checks that the UART0 device is ready and that uptime advances across a sleep. Its chip family label comes from the board target. Neither variant identifies a particular device, checks a board revision or attests identity.

[探测程序](probe.h)为候选 ESP32-S3 DevKitC 单独构建。ESP-IDF 版本选用 `esp32s3` 目标，安装 UART0 驱动，检查 `esp_chip_info` 报告的芯片型号，并验证 FreeRTOS 延时期间 ESP 计时器前进。Zephyr 版本选用 `esp32s3_devkitc/esp32s3/procpu`，检查 UART0 设备已就绪、休眠期间系统计时前进。该版本的芯片系列标签取自板级构建目标。两个版本均不识别设备个体、不检查板卡版本或证明身份。

The application uses the board boot console on UART0, independent of USB CDC. It sends `PROBE READY` only after the checks. Send exactly the ASCII bytes `PROBE 1` followed by LF. A CR, wrong version, oversized frame or lighting command yields `DENY`. There is no command to change state. The application does not read sensor data or serial numbers, store data, actuate GPIO or start networking. Normal platform startup and serial I/O still occur.

应用复用板级引导控制台 UART0，与 USB CDC 独立。检查通过才发送 `PROBE READY`。输入 ASCII 字符 `PROBE 1` 和单个 LF 换行。回车字符、版本错误、超长帧或照明指令均返回 `DENY`。无状态修改指令。应用不读传感器或序列号，不保存数据、控制 GPIO 或启用网络。仍会进行常规平台启动和串口通信。

| Backend / 后端 | Expected reply / 预期回应 |
|---|---|
| ESP-IDF | `PROBE 1 ESP32S3 FREERTOS CHIP_API UART0 CLOCK` |
| Zephyr | `PROBE 1 ESP32S3 ZEPHYR BOARD_TARGET UART0 CLOCK` |

The CI artifacts `micro-probe-esp-idf` and `micro-probe-zephyr` contain only `probe.bin`, `report.json` and `SHA256SUMS`. They expire after one day. Use `sha256sum -c SHA256SUMS` from each unpacked directory to check the files. Artifacts are unsigned lab inputs. ESP-IDF provides a merged raw image at offset zero. Zephyr provides its board build's `zephyr.bin`. Keep their boot layouts separate. Physical wiring, flash geometry, board revision and recovery still require bench review before any real use. No device programming is part of this workflow.

CI 产物 `micro-probe-esp-idf` 和 `micro-probe-zephyr` 仅含 `probe.bin`、`report.json` 及 `SHA256SUMS`，保留一天。解压后在各自目录运行 `sha256sum -c SHA256SUMS` 核验。实验产物未签名。ESP-IDF 输出零偏移合并原始镜像，Zephyr 输出该板型的 `zephyr.bin`，两者引导布局不可混用。实物接线、闪存布局、板卡版本和恢复路径仍需台架评审。流程不包含设备烧录。

## Reproduce / 复现

[Triad Micro UART](../../../.github/workflows/triad-rtos.yml) runs two independent jobs. Each builds two ESP32-S3 images, records both SHA-256 digests and boots each twice in the same pinned esp-emu 1.5.0 as the [sensor lab](../../../profiles/micro/bench/README.md). This optional lane tests the Micro endpoint separately. The [three-node test](../WIRE.md) uses Cortex-M3.

[三规格 Micro 串口工作流](../../../.github/workflows/triad-rtos.yml)分两路各自构建两种 ESP32-S3 镜像，记录各自 SHA-256，用[传感器实验](../../../profiles/micro/bench/README.md)固定的 esp-emu 1.5.0 对每个镜像启动两次。这条可选测试线独立验证 Micro 端点。[三节点联验](../WIRE.md)使用 Cortex-M3。

On Linux x86-64, set `repo` to the absolute PAOS checkout. Run the first block in an activated ESP-IDF v5.5.6 environment, the second inside a Zephyr v4.5.0 west workspace with hal_espressif and SDK 1.0.1 for ESP32-S3. Use fresh output directories.

在 Linux x86-64 环境设置 `repo` 为 PAOS 仓库绝对路径。在已激活的 ESP-IDF v5.5.6 环境执行第一段。第二段在包含 hal_espressif 和 ESP32-S3 SDK 1.0.1 的 Zephyr v4.5.0 west 工作区执行。各自使用新输出目录。

```sh
out=$(mktemp -d)
cp -a "$repo/distribution/triad" "$out/triad"
cd "$out/triad/rtos/esp-idf"
IDF_TARGET=esp32s3 idf.py merge-bin -f raw --flash-offset 0x0 -o "$out/micro.bin"
IDF_TARGET=esp32s3 idf.py -B probe -D PAOS_PROBE=ON merge-bin -f raw --flash-offset 0x0 -o "$out/probe.bin"
backend=esp-idf
```

```sh
out=$(mktemp -d)
west build -b esp32s3_devkitc/esp32s3/procpu -d "$out/build" "$repo/distribution/triad/rtos/zephyr"
cp "$out/build/zephyr/zephyr.bin" "$out/micro.bin"
west build -b esp32s3_devkitc/esp32s3/procpu -d "$out/probe" "$repo/distribution/triad/rtos/zephyr" -- -DPAOS_PROBE=ON
cp "$out/probe/zephyr/zephyr.bin" "$out/probe.bin"
backend=zephyr
```

After either build / 任一构建完成后执行

```sh
cd "$repo"
python3 -B -m unittest distribution.triad.rtos.test_verify distribution.triad.rtos.test_probe
emu=$(bash profiles/micro/bench/install_esp_emu.sh "$out/emu")
python3 distribution/triad/rtos/verify.py "$emu" "$out/micro.bin"
python3 distribution/triad/rtos/verify_probe.py "$emu" "$out/probe.bin" "$backend"
```

Expect two `UART0 PASS` records. First reject an early command, another task and an oversized frame, then allow sampling and a simulated action. On a fresh boot, check identical replay and deny a conflicting command. Each prompt is injected after the ready message. An unexpected reply, timeout or missing capability line fails the run. This checks only the local fixture, with no formal CTS verdict or board qualification.

预期两条 `UART0 PASS` 记录。首次启动先拒绝过早指令、其他任务和超长帧，再允许采样及模拟操作。重新启动后验证相同请求返回相同回执，并拒绝冲突指令。各组输入均在就绪消息后注入。响应不符、超时或缺失能力声明均判失败。仅验证本地实验，正式 CTS 和实机认证仍待开展。

Expect one JSON record with `hardware` set to `not_run` after two probe boots. First check the version query alone. Then reject a lamp command, a different version, an oversized request and a poll before accepting the valid query. Physical results must be recorded separately.

探测程序两次启动后输出一条 JSON 记录，实机字段 `hardware` 为 `not_run`。首次单独查询版本。第二次先拒绝开灯、错误版本、超长请求和采样指令，再接受合法查询。实物结果必须单独记录。
