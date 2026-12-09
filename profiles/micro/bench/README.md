# ESP32-S3 and BME280 bench | ESP32-S3 与 BME280 台架

This bench uses the upstream Zephyr BME280 sample and a PAOS board overlay. It builds for the ESP32-S3-DevKitC primary core with Zephyr 4.5.0 and Zephyr SDK 1.0.1. The overlay enables the board's default I²C0 bus, with SDA on GPIO1, SCL on GPIO2 and the BME280 at address `0x76`. With power off, connect a 3.3 V-compatible breakout using its pinout and wire the ground in common. For a breakout configured at `0x77`, change the node address and `reg` together. [Board source](https://github.com/zephyrproject-rtos/zephyr/blob/v4.5.0/boards/espressif/esp32s3_devkitc/esp32s3_devkitc-pinctrl.dtsi) · [Zephyr sample](https://docs.zephyrproject.org/latest/samples/sensor/bme280/README.html)

台架复用 Zephyr 的 BME280 官方示例和 PAOS 的板卡配置。编译目标是 ESP32-S3-DevKitC 主核，使用 Zephyr 4.5.0 和 Zephyr SDK 1.0.1。配置启用板卡默认的 I²C0，总线 SDA 为 GPIO1，SCL 为 GPIO2，BME280 地址为 `0x76`。请先断电，再依照模块引脚说明连接支持 3.3 V 的模块并共地。若模块配置为 `0x77`，需同时修改节点地址和 `reg`。[板卡源码](https://github.com/zephyrproject-rtos/zephyr/blob/v4.5.0/boards/espressif/esp32s3_devkitc/esp32s3_devkitc-pinctrl.dtsi) · [Zephyr 示例](https://docs.zephyrproject.org/latest/samples/sensor/bme280/README.html)

## Download the bench image | 下载台架固件

Sign in to GitHub, open a successful run on `main`, and download `paos-esp32s3-bme280-bench`. The package includes the source revisions, checksum file and the options exported from the generated Zephyr flash configuration. It is retained for 30 days. Use the reference board and `0x76` wiring described above. [Build runs](https://github.com/JayM0826/PAOS/actions/workflows/micro-sensor-bench.yml?query=branch%3Amain) · [GitHub artifact download](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts)

登录 GitHub，打开 `main` 的一次成功构建，再下载 `paos-esp32s3-bme280-bench`。包里包含源码版本、校验文件，以及从 Zephyr 生成的配置提取的刷写参数，保留 30 天。请使用上面指定的开发板与 `0x76` 接线。[构建记录](https://github.com/JayM0826/PAOS/actions/workflows/micro-sensor-bench.yml?query=branch%3Amain)

In the extracted directory, verify the checksum on Linux or WSL. With Espressif esptool 5 installed and an authorized bench board connected to the USB-to-UART port, replace `/dev/ttyUSB0` with the board's actual port. The serial console uses 115200 baud. [Espressif flashing instructions](https://docs.espressif.com/projects/esptool/en/latest/esp32s3/esptool/basic-commands.html) · [Board connection guide](https://docs.zephyrproject.org/latest/boards/espressif/esp32s3_devkitc/doc/index.html)

在 Linux 或 WSL 中解压后先校验文件。安装 Espressif esptool 5，用 USB 转串口接上可刷写的台架板后，把 `/dev/ttyUSB0` 换成实际端口。串口输出波特率为 115200。[Espressif 刷写说明](https://docs.espressif.com/projects/esptool/en/latest/esp32s3/esptool/basic-commands.html) · [板卡连接说明](https://docs.zephyrproject.org/latest/boards/espressif/esp32s3_devkitc/doc/index.html)

```sh
sha256sum -c SHA256SUMS &&
  esptool --chip esp32s3 --port /dev/ttyUSB0 write-flash @flash.args
```

## Build from source | 从源码构建

With the matching [Zephyr workspace](https://docs.zephyrproject.org/latest/develop/getting_started/index.html) active, run the build from its root. Set `PAOS_ROOT` to the absolute path to your PAOS checkout.

准备好对应版本的 [Zephyr 工作环境](https://docs.zephyrproject.org/latest/develop/getting_started/index.html)后，在其工作区根目录执行构建。将 `PAOS_ROOT` 设为 PAOS 仓库的绝对路径。

```sh
west build -b esp32s3_devkitc/esp32s3/procpu zephyr/samples/sensor/bme280 -- \
  -DDTC_OVERLAY_FILE="$PAOS_ROOT/profiles/micro/bench/esp32s3-bme280.overlay"
```

The separate workflow checks that the target firmware builds. Hardware runs use an authorized development board and the [board flashing instructions](https://docs.zephyrproject.org/latest/boards/espressif/esp32s3_devkitc/doc/index.html). Report serial observations in [PAOS issue #26](https://github.com/JayM0826/PAOS/issues/26). PAOS pairing and authorization are tracked in [the first-device review](https://github.com/JayM0826/PAOS/pull/25).

独立的自动检查负责核验目标固件构建。实物测试请使用有权刷写的开发板，参考[官方刷写说明](https://docs.zephyrproject.org/latest/boards/espressif/esp32s3_devkitc/doc/index.html)，并将串口记录发到 [PAOS 任务 #26](https://github.com/JayM0826/PAOS/issues/26)。PAOS 配对与授权见[首台设备评审](https://github.com/JayM0826/PAOS/pull/25)。

## ESP-IDF bench | ESP-IDF 台架

Download `paos-esp32s3-bme280-esp-idf-bench` from a [successful build on main](https://github.com/JayM0826/PAOS/actions/workflows/micro-sensor-bench.yml?query=branch%3Amain). The archive contains the same complete flash image that passed the emulator checks, together with checksums, build configuration, and source references. To run it on a dedicated bench board, verify the package and flash the image from the extracted directory using esptool 5. Replace `/dev/ttyUSB0` with the actual board port, such as `COM3` on Windows. The image includes the bootloader and partition table and replaces the existing application.

从 [main 分支的成功构建](https://github.com/JayM0826/PAOS/actions/workflows/micro-sensor-bench.yml?query=branch%3Amain)下载 `paos-esp32s3-bme280-esp-idf-bench`。压缩包内含通过仿真验证的完整刷写镜像、校验文件、构建配置和源码链接。请在解压后的目录校验文件，然后用 esptool 5 刷写专用台架板，把 `/dev/ttyUSB0` 换成实际串口，例如 Windows 下的 `COM3`。镜像包含引导程序和分区表，刷写会替换板上的应用。

```sh
sha256sum -c SHA256SUMS &&
  esptool --chip esp32s3 --port /dev/ttyUSB0 write-flash 0x0 bench-flash.bin
```

The ESP-IDF application uses the same physical wiring and address as the Zephyr bench above, with Espressif's BME280 and I²C components. It logs Celsius samples at one-second intervals and reports sensor initialization or read errors. With ESP-IDF 5.5.6 active, run the following from the PAOS checkout. For a bench report, record which firmware you ran and capture a connected log and a second log after powering off, removing the sensor and restarting. [Espressif BME280 driver](https://components.espressif.com/components/espressif/bme280/versions/0.1.1/readme)

ESP-IDF 台架沿用上面的接线及传感器地址，使用 Espressif 的 BME280 和 I²C 组件。程序每秒记录一次摄氏温度，并报告传感器初始化或读取错误。启用 ESP-IDF 5.5.6 后，在 PAOS 仓库中运行以下命令。提交台架报告时请注明固件版本，分别记录传感器已连接，以及关机拔掉传感器再重启时的日志。[Espressif BME280 驱动](https://components.espressif.com/components/espressif/bme280/versions/0.1.1/readme)

```sh
idf.py -C profiles/micro/bench/esp-idf set-target esp32s3
idf.py -C profiles/micro/bench/esp-idf build
```

CI also boots the ESP-IDF firmware with [Espressif esp-emu](https://github.com/espressif/esp-emulator/releases/tag/v1.5.0). It checks two I²C failure cases: an empty address and a device reporting the wrong chip ID. Each run must log an initialization failure and return from the application without reporting a sample. Physical measurements still use the bench in issue #26.

CI 还使用 [Espressif esp-emu](https://github.com/espressif/esp-emulator/releases/tag/v1.5.0) 启动 ESP-IDF 固件，覆盖 I²C 地址无设备和设备芯片 ID 不匹配两种故障。两次都应记录初始化失败并退出应用，不能输出温度样本。实物测量仍通过任务 #26 采集。

For the successful read, the emulator exposes a BME280 chip ID, fixed calibration words and a fixed raw temperature over I²C. The unchanged firmware must log `temperature_c=25.08` as its first sample. This checks the driver's temperature compensation and the bench's serial output against a known input. [Bosch BME280 datasheet, Appendix A](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bme280-ds002.pdf)

在成功读取场景中，仿真器通过 I²C 提供 BME280 芯片 ID、固定校准参数和原始温度值。原固件输出的首个样本应为 `temperature_c=25.08`。这用已知输入验证驱动的温度补偿和台架的串口输出。[Bosch BME280 数据手册附录 A](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bme280-ds002.pdf)
