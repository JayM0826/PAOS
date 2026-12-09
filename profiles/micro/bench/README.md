# ESP32-S3 and BME280 bench | ESP32-S3 与 BME280 台架

This bench uses the upstream Zephyr BME280 sample and a PAOS board overlay. It builds for the ESP32-S3-DevKitC primary core with Zephyr 4.5.0 and Zephyr SDK 1.0.1. The overlay enables the board's default I²C0 bus, with SDA on GPIO1, SCL on GPIO2 and the BME280 at address `0x76`. With power off, connect a 3.3 V-compatible breakout using its pinout and wire the ground in common. For a breakout configured at `0x77`, change the node address and `reg` together. [Board source](https://github.com/zephyrproject-rtos/zephyr/blob/v4.5.0/boards/espressif/esp32s3_devkitc/esp32s3_devkitc-pinctrl.dtsi) · [Zephyr sample](https://docs.zephyrproject.org/latest/samples/sensor/bme280/README.html)

台架复用 Zephyr 的 BME280 官方示例和 PAOS 的板卡配置。编译目标是 ESP32-S3-DevKitC 主核，使用 Zephyr 4.5.0 和 Zephyr SDK 1.0.1。配置启用板卡默认的 I²C0，总线 SDA 为 GPIO1，SCL 为 GPIO2，BME280 地址为 `0x76`。请先断电，再依照模块引脚说明连接支持 3.3 V 的模块并共地。若模块配置为 `0x77`，需同时修改节点地址和 `reg`。[板卡源码](https://github.com/zephyrproject-rtos/zephyr/blob/v4.5.0/boards/espressif/esp32s3_devkitc/esp32s3_devkitc-pinctrl.dtsi) · [Zephyr 示例](https://docs.zephyrproject.org/latest/samples/sensor/bme280/README.html)

With the matching [Zephyr workspace](https://docs.zephyrproject.org/latest/develop/getting_started/index.html) active, run the build from its root. Set `PAOS_ROOT` to the absolute path to your PAOS checkout.

准备好对应版本的 [Zephyr 工作环境](https://docs.zephyrproject.org/latest/develop/getting_started/index.html)后，在其工作区根目录执行构建。将 `PAOS_ROOT` 设为 PAOS 仓库的绝对路径。

```sh
west build -b esp32s3_devkitc/esp32s3/procpu zephyr/samples/sensor/bme280 -- \
  -DDTC_OVERLAY_FILE="$PAOS_ROOT/profiles/micro/bench/esp32s3-bme280.overlay"
```

The separate workflow checks that the target firmware builds. Hardware runs use an authorized development board and the [board flashing instructions](https://docs.zephyrproject.org/latest/boards/espressif/esp32s3_devkitc/doc/index.html). Report serial observations in [PAOS issue #26](https://github.com/JayM0826/PAOS/issues/26). PAOS pairing and authorization are tracked in [the first-device review](https://github.com/JayM0826/PAOS/pull/25).

独立的自动检查负责核验目标固件构建。实物测试请使用有权刷写的开发板，参考[官方刷写说明](https://docs.zephyrproject.org/latest/boards/espressif/esp32s3_devkitc/doc/index.html)，并将串口记录发到 [PAOS 任务 #26](https://github.com/JayM0826/PAOS/issues/26)。PAOS 配对与授权见[首台设备评审](https://github.com/JayM0826/PAOS/pull/25)。
