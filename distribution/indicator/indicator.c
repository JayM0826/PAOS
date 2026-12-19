/* QEMU MPS2 AN385, Cortex-M3. Polled CMSDK APB UART0 only.
 * 仅用于仿真，轮询串口 0，不驱动物理设备。 */
#include "session.h"

struct uart {
    uint32_t data, state, control, interrupt_status, baud_divisor;
};
static volatile struct uart *const uart0 = (volatile struct uart *)0x40004000;
enum { TX_FULL = 1, RX_FULL = 2, TX_ENABLE = 1, RX_ENABLE = 2 };

static uint8_t receive(void)
{
    while (!(uart0->state & RX_FULL)) {}
    return (uint8_t)uart0->data;
}

static void send(const char *text)
{
    while (*text) {
        while (uart0->state & TX_FULL) {}
        uart0->data = (uint8_t)*text++;
    }
}

static _Noreturn void halt(void)
{
    for (;;) __asm__ volatile ("wfi");
}

_Noreturn void reset(void)
{
    uart0->baud_divisor = 217; /* 25 MHz / 115200 */
    uart0->control = TX_ENABLE | RX_ENABLE;
    /* Re-arm the emulator's input watch after enabling RX. The host must
     * wait for READY, so no request may be pending at this point.
     * 启用后读一次数据寄存器，唤醒仿真接收端。主机须等到就绪帧才可发送。 */
    (void)uart0->data;
    session(receive, send);
    while (uart0->state & TX_FULL) {}
    uart0->control = 0;
    halt();
}

/* Reset loads the initial stack pointer and Thumb entry from address zero.
 * 复位时从零地址读取初始栈指针和 Thumb 入口。异常统一停机。 */
extern uint8_t stack_top;
__attribute__((section(".vectors"), used))
const uintptr_t vectors[16 + 32] = {
    (uintptr_t)&stack_top,
    (uintptr_t)reset,
    [2 ... 47] = (uintptr_t)halt,
};
