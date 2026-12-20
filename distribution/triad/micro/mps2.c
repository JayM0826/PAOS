/* MPS2-AN385 UART0 bring-up follows distribution/indicator/indicator.c.
 * 沿用仿真指示器的 UART0 启动方式。除串口外不访问外设。 */
#include "runtime.h"

struct cmsdk_uart {
    uint32_t data, state, ctrl, interrupt_status, baud_div;
};
static volatile struct cmsdk_uart *const uart = (volatile struct cmsdk_uart *)0x40004000;
enum { TX_FULL = 1, RX_FULL = 2, OVERRUN = 12, ENABLE_TX_RX = 3 };

static _Noreturn void halt(void)
{
    for (;;) __asm__ volatile ("wfi");
}

static uint8_t receive(void)
{
    while (!(uart->state & RX_FULL)) {}
    uint8_t byte = (uint8_t)uart->data;
    if (uart->state & OVERRUN) halt();
    return byte;
}

static void send(const char *reply)
{
    while (*reply) {
        while (uart->state & TX_FULL) {}
        uart->data = (uint8_t)*reply++;
    }
}

_Noreturn void reset(void)
{
    uart->baud_div = 217;
    uart->ctrl = ENABLE_TX_RX;
    /* Re-arm QEMU input before announcing capabilities. / 发布能力前唤醒仿真接收端。 */
    (void)uart->data;
    micro_run(receive, send);
    while (uart->state & TX_FULL) {}
    uart->ctrl = 0;
    halt();
}

extern uint8_t stack_top;
__attribute__((section(".vectors"), used))
const uintptr_t vectors[48] = {
    (uintptr_t)&stack_top,
    (uintptr_t)reset,
    [2 ... 47] = (uintptr_t)halt,
};
