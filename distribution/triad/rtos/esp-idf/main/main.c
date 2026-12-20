// SPDX-License-Identifier: Apache-2.0
#include <stdlib.h>
#include <string.h>

#include "driver/uart.h"
#include "esp_err.h"
#include "runtime.h"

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
    micro_run(take_byte, emit);
}
