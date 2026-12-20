# ESP32-S3 · Two RTOS ports / 两种 RTOS 适配

The [FreeRTOS task](esp-idf/main/main.c) and [Zephyr main thread](zephyr/main.c) attach UART0 to the same [Micro dispatcher](../micro/runtime.h) as the Cortex-M3 lab. They publish the same two capabilities at boot. The simulated lamp state lasts one boot. No GPIO, network service, authenticated transport or physical device is involved.

[FreeRTOS 任务](esp-idf/main/main.c)和 [Zephyr 主线程](zephyr/main.c)通过串口 0 接入 Cortex-M3 实验共用的 [Micro 指令处理程序](../micro/runtime.h)。启动后均发布两种能力。模拟灯状态仅在一次启动内有效，未涉及 GPIO、网络服务、认证传输或实物设备。

## Reproduce / 复现

[Triad Micro UART](../../../.github/workflows/triad-rtos.yml) runs two independent jobs. Each builds an ESP32-S3 image, logs its SHA-256 and boots twice in the same pinned esp-emu 1.5.0 as the [sensor lab](../../../profiles/micro/bench/README.md). This optional lane tests the Micro endpoint separately. The [three-node test](../WIRE.md) uses Cortex-M3.

[三规格 Micro 串口工作流](../../../.github/workflows/triad-rtos.yml)分两路独立构建 ESP32-S3 镜像，记录各自 SHA-256，用[传感器实验](../../../profiles/micro/bench/README.md)固定的 esp-emu 1.5.0 分别启动两次。这条可选测试线独立验证 Micro 端点。[三节点联验](../WIRE.md)使用 Cortex-M3。

On Linux x86-64, set `repo` to the absolute PAOS checkout. Run the first block in an activated ESP-IDF v5.5.6 environment, the second inside a Zephyr v4.5.0 west workspace with hal_espressif and SDK 1.0.1 for ESP32-S3. Use fresh output directories.

在 Linux x86-64 环境设置 `repo` 为 PAOS 仓库绝对路径。在已激活的 ESP-IDF v5.5.6 环境执行第一段。第二段在包含 hal_espressif 和 ESP32-S3 SDK 1.0.1 的 Zephyr v4.5.0 west 工作区执行。各自使用新输出目录。

```sh
out=$(mktemp -d)
cp -a "$repo/distribution/triad" "$out/triad"
cd "$out/triad/rtos/esp-idf"
IDF_TARGET=esp32s3 idf.py merge-bin -f raw --flash-offset 0x0 -o "$out/micro.bin"
```

```sh
out=$(mktemp -d)
west build -b esp32s3_devkitc/esp32s3/procpu -d "$out/build" "$repo/distribution/triad/rtos/zephyr"
cp "$out/build/zephyr/zephyr.bin" "$out/micro.bin"
```

After either build / 任一构建完成后执行

```sh
cd "$repo"
python3 -B -m unittest distribution.triad.rtos.test_verify
emu=$(bash profiles/micro/bench/install_esp_emu.sh "$out/emu")
python3 distribution/triad/rtos/verify.py "$emu" "$out/micro.bin"
```

Expect two `UART0 PASS` records. First reject an early command, another task and an oversized frame, then allow sampling and a simulated action. On a fresh boot, check identical replay and deny a conflicting command. Each prompt is injected after the ready message. An unexpected reply, timeout or missing capability line fails the run. This checks only the local fixture, with no formal CTS verdict or board qualification.

预期两条 `UART0 PASS` 记录。首次启动先拒绝过早指令、其他任务和超长帧，再允许采样及模拟操作。重新启动后验证相同请求返回相同回执，并拒绝冲突指令。各组输入均在就绪消息后注入。响应不符、超时或缺失能力声明均判失败。仅验证本地实验，正式 CTS 和实机认证仍待开展。
