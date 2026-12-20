// SPDX-License-Identifier: Apache-2.0
#include <zephyr/drivers/uart.h>
#include <zephyr/kernel.h>
#ifdef PAOS_PROBE
#include "../probe.h"
#else
#include "runtime.h"
#endif

static const struct device *const serial = DEVICE_DT_GET(DT_NODELABEL(uart0));

static uint8_t take_byte(void)
{
    uint8_t byte;
    while (uart_poll_in(serial, &byte) != 0) k_msleep(1);
    return byte;
}

static void emit(const char *line)
{
    while (*line) uart_poll_out(serial, (unsigned char)*line++);
}

int main(void)
{
    if (!device_is_ready(serial)) return 1;
#ifdef PAOS_PROBE
    int64_t start = k_uptime_get();
    k_msleep(20);
    if (start < 0 || k_uptime_get() <= start) {
        emit("PROBE FAILED\n");
        return 1;
    }
    probe_run(take_byte, emit, "PROBE 1 ESP32S3 ZEPHYR BOARD_TARGET UART0 CLOCK\n");
#else
    micro_run(take_byte, emit);
#endif
    return 0;
}
