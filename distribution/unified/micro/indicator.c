/* QEMU MPS2 AN385, Cortex-M3. CMSDK APB UART0 with interrupt wake.
 * 仅用于仿真，串口 0 中断唤醒，不驱动物理设备。 */
#include "session.h"

struct uart {
    uint32_t data, state, control, interrupt_status, baud_divisor;
};
static volatile struct uart *const uart0 = (volatile struct uart *)0x40004000;
enum { TX_FULL = 1, RX_FULL = 2, TX_ENABLE = 1, RX_ENABLE = 2, RX_IRQ = 8, RX_CLEAR = 2 };
static volatile uint32_t *const enable_irq = (volatile uint32_t *)0xe000e100;
static volatile uint32_t *const clear_pending = (volatile uint32_t *)0xe000e280;

static uint8_t receive(void)
{
    while (!(uart0->state & RX_FULL)) {
        /* Clear stale IRQ0, then check again. A new byte before WFI leaves IRQ0 pending.
         * 清空旧中断后复查。休眠前若收到新字节，IRQ0 仍处于挂起状态。 */
        uart0->interrupt_status = RX_CLEAR;
        *clear_pending = 1;
        if (!(uart0->state & RX_FULL)) __asm__ volatile ("dsb; wfi" ::: "memory");
    }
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
    /* Use the pending interrupt as a wake source without dispatching an ISR.
     * PRIMASK 保持置位，仅用挂起中断唤醒内核，不进入中断处理程序。 */
    __asm__ volatile ("cpsid i" ::: "memory");
    *enable_irq = 1;
    uart0->control = TX_ENABLE | RX_ENABLE | RX_IRQ;
    /* Re-arm the emulator's input watch after enabling RX. The host must
     * wait for READY, so no request may be pending at this point.
     * 启用后读一次数据寄存器，唤醒仿真接收端。主机须等到就绪帧才可发送。 */
    (void)uart0->data;
    session(receive, send);
    while (uart0->state & TX_FULL) {}
    uart0->control = 0;
    uart0->interrupt_status = RX_CLEAR;
    *clear_pending = 1;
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
