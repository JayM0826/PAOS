// SPDX-License-Identifier: Apache-2.0
#include <stdlib.h>
#include <string.h>

#include "driver/uart.h"
#include "esp_err.h"
#ifdef PAOS_PROBE
#include "esp_chip_info.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "../../probe.h"
#else
#include "runtime.h"
#endif

static uint8_t take_byte(void)
{
    uint8_t byte;
    if (uart_read_bytes(UART_NUM_0, &byte, 1, portMAX_DELAY) != 1) abort();
    return byte;
}

static void emit(const char *line)
{
    size_t length = strlen(line);
    if (uart_write_bytes(UART_NUM_0, line, length) != (int)length) abort();
}

void app_main(void)
{
    // Keep the boot console's UART configuration, bypass VFS newline translation.
    ESP_ERROR_CHECK(uart_driver_install(UART_NUM_0, 512, 0, 0, NULL, 0));
#ifdef PAOS_PROBE
    esp_chip_info_t chip;
    esp_chip_info(&chip);
    int64_t start = esp_timer_get_time();
    vTaskDelay(2);
    if (chip.model != CHIP_ESP32S3 || start < 0 || esp_timer_get_time() <= start) {
        emit("PROBE FAILED\n");
        return;
    }
    probe_run(take_byte, emit, "PROBE 1 ESP32S3 FREERTOS CHIP_API UART0 CLOCK\n");
#else
    micro_run(take_byte, emit);
#endif
}
