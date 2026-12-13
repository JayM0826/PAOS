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

The Zephyr archive includes `IMAGE.txt`, which records the ROM-visible segments and the checksum validated by esptool in CI. Zephyr Simple Boot uses a one-byte checksum for those segments and its header declares no appended SHA-256 digest. The ESP32-S3 ROM log may still show `SHA-256 comparison failed` followed by `Attempting to boot anyway...`. Verify the downloaded file against `SHA256SUMS`, then look for the Zephyr boot banner and a sensor reading or explicit driver error in the serial log. [Zephyr build configuration](https://github.com/zephyrproject-rtos/zephyr/blob/v4.5.0/soc/espressif/common/CMakeLists.txt#L64-L77) · [Espressif Simple Boot format](https://developer.espressif.com/blog/2025/06/simple-boot-explained/#image-build)

Zephyr 固件包内的 `IMAGE.txt` 记录了 ROM 可见的镜像段和 CI 中由 esptool 验证的校验值。Zephyr Simple Boot 使用一字节校验，镜像头声明未附加 SHA-256 摘要。ESP32-S3 的 ROM 日志仍可能显示 `SHA-256 comparison failed`，随后显示 `Attempting to boot anyway...`。请先用 `SHA256SUMS` 核对下载的整个镜像，再看串口中是否出现 Zephyr 启动标识，以及温度读数或明确的驱动报错。[Zephyr 构建配置](https://github.com/zephyrproject-rtos/zephyr/blob/v4.5.0/soc/espressif/common/CMakeLists.txt#L64-L77) · [Espressif Simple Boot 格式](https://developer.espressif.com/blog/2025/06/simple-boot-explained/#image-build)

## Build from source | 从源码构建

With the matching [Zephyr workspace](https://docs.zephyrproject.org/latest/develop/getting_started/index.html) active, run the build from its root. Set `PAOS_ROOT` to the absolute path to your PAOS checkout.

准备好对应版本的 [Zephyr 工作环境](https://docs.zephyrproject.org/latest/develop/getting_started/index.html)后，在其工作区根目录执行构建。将 `PAOS_ROOT` 设为 PAOS 仓库的绝对路径。

```sh
git -C zephyr apply "$PAOS_ROOT/profiles/micro/bench/zephyr-bme280-bench.patch"
west build -b esp32s3_devkitc/esp32s3/procpu zephyr/samples/sensor/bme280 -- \
  -DDTC_OVERLAY_FILE="$PAOS_ROOT/profiles/micro/bench/esp32s3-bme280.overlay" \
  -DEXTRA_CONF_FILE="$PAOS_ROOT/profiles/micro/bench/zephyr-runtime.conf" \
  -DPAOS_MICRO_SDK="$PAOS_ROOT/sdk/c"
```

The patch uses Zephyr's six-place fixed-point format so the serial log preserves leading zeros in the fraction. The separate workflow builds and boots the image in emulation. Hardware runs use an authorized development board and the [board flashing instructions](https://docs.zephyrproject.org/latest/boards/espressif/esp32s3_devkitc/doc/index.html). Report serial observations in [PAOS issue #26](https://github.com/JayM0826/PAOS/issues/26). PAOS pairing and authorization are tracked in [the first-device review](https://github.com/JayM0826/PAOS/pull/25).

补丁使用 Zephyr 的六位定点数格式，保留串口输出中小数部分的前导零。独立的自动检查会构建目标固件并在仿真中启动。实物测试请使用有权刷写的开发板，参考[官方刷写说明](https://docs.zephyrproject.org/latest/boards/espressif/esp32s3_devkitc/doc/index.html)，并将串口记录发到 [PAOS 任务 #26](https://github.com/JayM0826/PAOS/issues/26)。PAOS 配对与授权见[首台设备评审](https://github.com/JayM0826/PAOS/pull/25)。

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

CI boots both images with the same I²C fixtures in [Espressif esp-emu](https://github.com/espressif/esp-emulator/releases/tag/v1.5.0). Each firmware reports initialization failure without a sample for an empty address or an unsupported chip ID. Physical measurements still use the bench in issue #26.

CI 使用 [Espressif esp-emu](https://github.com/espressif/esp-emulator/releases/tag/v1.5.0) 和同一套 I²C 测试数据启动两种固件。地址无设备或芯片 ID 不受支持时，两种固件都应记录初始化失败，且不输出样本。实物测量仍通过任务 #26 采集。

Both builds link the [same C SDK source](../../../sdk/README.md) and run its shared WP-020 numeric vectors before sensor initialization. They emit `paos_micro_temperature status=OK centi_celsius=2508` for each of five calibrated reads. An absent sensor or unsupported chip ID emits `UNAVAILABLE`. A responding sensor with a compensated reading below −40 °C emits `INVALID_READING`. The emulator checks the numeric vectors and that failed reads carry no temperature field. Both archives include the verified serial records and vector result in `MICRO-RESULTS.txt`.

两个固件链接[同一份 C SDK 源码](../../../sdk/README.md)，并在初始化传感器前运行共用的 WP-020 数值向量。五次有效校准读数均输出 `paos_micro_temperature status=OK centi_celsius=2508`。没有传感器或芯片 ID 不受支持时输出 `UNAVAILABLE`。传感器有响应但温度补偿值低于 −40 °C 时输出 `INVALID_READING`。仿真会检查数值向量，也会检查失败记录中没有温度字段。两个固件包都用 `MICRO-RESULTS.txt` 保存经过验证的串口记录和向量结果。

For the successful read, the emulator exposes a BME280 chip ID, fixed calibration words, and raw temperature and pressure registers over I²C. The first ESP-IDF sample must read `temperature_c=25.08`, and the first Zephyr sample must round to 25.08 °C. This checks temperature compensation and the serial output against a known input. [Bosch BME280 datasheet, Appendix A](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bme280-ds002.pdf)

在成功读取场景中，仿真器通过 I²C 提供 BME280 芯片 ID、固定校准参数和原始温度及压力值。ESP-IDF 的首个样本应为 `temperature_c=25.08`，Zephyr 的首个样本按两位小数四舍五入也应为 25.08 °C。这用已知输入验证温度补偿和串口输出。[Bosch BME280 数据手册附录 A](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bme280-ds002.pdf)

## Firmware footprint | 固件资源占用

Both archives record the flash image size in bytes in `BUILD.txt`. For ESP-IDF, the merged flash image includes the bootloader, partition table and address gaps, and the file also records the smaller application image size. `FOOTPRINT.txt` contains the Zephyr linker memory regions or the ESP-IDF application size report. These are build-time measurements for the bench configuration. Use the reports to track changes within each firmware. Runtime heap, task stack peaks and Micro protocol overhead require separate measurements. [ESP-IDF size reporting](https://docs.espressif.com/projects/esp-idf/en/v5.5/esp32s3/api-guides/tools/idf-size.html)

两个固件包的 `BUILD.txt` 都记录刷写镜像的字节数。ESP-IDF 的合并镜像包含引导程序、分区表和地址间的填充，该文件还记录体积较小的应用镜像。`FOOTPRINT.txt` 分别提供 Zephyr 链接器的内存区域表和 ESP-IDF 的应用大小报告。数据来自当前台架配置的构建，可用来跟踪每套固件自身的体积变化。运行时堆、任务栈峰值和 Micro 协议开销需要另行实测。[ESP-IDF 大小报告说明](https://docs.espressif.com/projects/esp-idf/en/v5.5/esp32s3/api-guides/tools/idf-size.html)

The ESP-IDF bench emits a memory snapshot after every five successful reads. It reports current free internal byte-addressable heap, the SDK's per-region minimum free heap aggregate, the largest available block and the main task's smallest unused stack space since launch, all in bytes. CI saves the first snapshot from emulation in `RUNTIME.txt`. Include one such serial line in an ESP-IDF hardware report along with the firmware revision. [Heap measurement](https://docs.espressif.com/projects/esp-idf/en/v5.5.6/esp32s3/api-reference/system/mem_alloc.html) · [Task stack measurement](https://docs.espressif.com/projects/esp-idf/en/v5.5.6/esp32s3/api-reference/system/freertos_idf.html)

ESP-IDF 台架每成功读取五次就输出一条内存记录，单位均为字节。记录含当前可按字节访问的内部空闲堆、SDK 汇总各内存区域所得的最小空闲堆、最大可分配连续块，以及主任务启动以来的最小剩余栈空间。CI 把仿真的首条记录保存到 `RUNTIME.txt`。提交 ESP-IDF 真机报告时，请附上一条这样的串口记录及固件版本。[堆测量](https://docs.espressif.com/projects/esp-idf/en/v5.5.6/esp32s3/api-reference/system/mem_alloc.html) · [任务栈测量](https://docs.espressif.com/projects/esp-idf/en/v5.5.6/esp32s3/api-reference/system/freertos_idf.html)

The Zephyr bench uses the same five-read cadence. Its `RUNTIME.txt` captures the first emulated report of free, allocated and peak allocated bytes in the common C library's `malloc` arena, plus the main thread's unused stack watermark. This heap is distinct from the kernel's `k_malloc` heap. The report is suitable for tracking Zephyr builds with this configuration. Include one `paos_memory` serial line in a Zephyr hardware report. [Zephyr common C library](https://docs.zephyrproject.org/latest/develop/languages/c/common_libc.html)

Zephyr 台架也每成功读取五次输出一条记录。`RUNTIME.txt` 保存首条仿真报告，包含通用 C 库 `malloc` 内存池的空闲、已分配和峰值分配字节数，以及主线程的剩余栈水位。该内存池和内核的 `k_malloc` 池各自独立。可用此报告跟踪相同配置下的 Zephyr 构建。提交 Zephyr 真机报告时，请附上一条 `paos_memory` 串口记录。[Zephyr 通用 C 库](https://docs.zephyrproject.org/latest/develop/languages/c/common_libc.html)
