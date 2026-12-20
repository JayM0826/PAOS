// SPDX-License-Identifier: Apache-2.0
#include <zephyr/drivers/uart.h>
#include <zephyr/kernel.h>
#include "runtime.h"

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
    micro_run(take_byte, emit);
    return 0;
}
