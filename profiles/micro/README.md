# Micro embedded SDK profile

**Partial implementation; device authorization and PAOS transport remain unimplemented.**

The [BME280 bench](bench/README.md) links the same [C temperature SDK](../../sdk/README.md) into ESP-IDF/FreeRTOS and Zephyr. It validates a local, read-only sensor path and temperature conversion; it does not enroll a device or authenticate network calls. Device pairing, authenticated transport and Micro system acceptance are tracked under WP-021 and WP-022. The [first-device review](../../docs/WP-020-FIRST-DEVICE-REVIEW.md) records the proposed integration and open security decisions.

---

# Micro 嵌入式 SDK 规格

**部分实现；设备授权与 PAOS 通信尚未实现。**

[BME280 台架](bench/README.md)在 ESP-IDF/FreeRTOS 和 Zephyr 中链接同一套 [C 温度 SDK](../../sdk/README.md)，用于验证本地只读传感器路径和温度换算；它尚未实现设备入网或网络调用认证。设备配对、认证传输和 Micro 系统验收由 WP-021、WP-022 跟踪。[首台设备评审](../../docs/WP-020-FIRST-DEVICE-REVIEW.md)记录了集成提案及尚待评审的安全决策。
