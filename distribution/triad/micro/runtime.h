/* One preselected, simulated task per boot in a trusted UART lab.
 * 受信串口实验，每次启动只处理一个限定的模拟任务。 */
#ifndef PAOS_TRIAD_MICRO_RUNTIME_H
#define PAOS_TRIAD_MICRO_RUNTIME_H

#include <stdint.h>

enum micro_phase { FRESH, SAMPLED, APPLIED };

static int exact(const uint8_t *line, unsigned length, const char *request)
{
    for (unsigned i = 0; i < length; ++i)
        if (!request[i] || line[i] != (uint8_t)request[i]) return 0;
    return request[length] == '\0';
}

static const char *dispatch(volatile enum micro_phase *phase, const uint8_t *line, unsigned length)
{
    if (exact(line, length, "POLL 1")) {
        if (*phase == FRESH) *phase = SAMPLED;
        return "LUX 1 12\n";
    }
    if (*phase != FRESH && exact(line, length, "SET 1 ON")) {
        /* APPLIED is the simulated lamp. Replay only returns the saved acknowledgment.
         * APPLIED 表示模拟灯已点亮。重复请求只返回相同回执。 */
        if (*phase == SAMPLED) *phase = APPLIED;
        return "ACK 1 ON\n";
    }
    return "DENY\n";
}

static void micro_run(uint8_t (*receive)(void), void (*send)(const char *))
{
    volatile enum micro_phase phase = FRESH;
    uint8_t line[sizeof("SET 1 ON") - 1];
    send("MICRO READY lux.read lamp.set\n");
    for (;;) {
        unsigned length = 0;
        int overflow = 0;
        uint8_t byte;
        /* Drain through LF, never interpret an oversized frame's suffix.
         * 超长帧丢弃到换行，禁止把尾部当成新指令。 */
        while ((byte = receive()) != '\n') {
            if (length < sizeof line) line[length++] = byte;
            else overflow = 1;
        }
        send(overflow ? "DENY\n" : dispatch(&phase, line, length));
    }
}
#endif
