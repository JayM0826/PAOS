# Developer SDK and bindings

The [Micro C temperature SDK](c/micro_temperature.h) normalizes a BME280 driver result for both [RTOS benches](../profiles/micro/bench/README.md). It uses no heap or platform API. A successful result contains signed hundredths of a degree Celsius. The accepted temperature range is −40 to +85 °C and half-cent ties round away from zero. Missing reads return `UNAVAILABLE`. Non-finite values and out-of-range reads return `INVALID_READING`. Callers use the numeric field only for `OK`. [BME280 datasheet](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bme280-ds002.pdf)

This is a local C result type for the WP-020 bench. The Micro wire protocol, grants and device authentication remain under review.

---

# 开发者 SDK 与语言绑定

[Micro C 温度 SDK](c/micro_temperature.h)统一[两个实时系统台架](../profiles/micro/bench/README.md)的 BME280 驱动结果，无需堆内存或平台 API。成功时返回有符号的百分之一摄氏度整数。接受 −40 至 +85 °C，恰好落在两档中间时向远离零的方向取整。无法读取时返回 `UNAVAILABLE`，非有限数或超范围时返回 `INVALID_READING`。仅在 `OK` 时使用温度字段。[BME280 数据手册](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bme280-ds002.pdf)

这是 WP-020 台架使用的本地 C 数据类型。Micro 通信协议、授权和设备认证仍待评审。
