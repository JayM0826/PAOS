/* One local lab run. The same byte stream drives host tests and UART0.
 * 单次本地实验。宿主测试和 UART0 使用相同的逐字节处理逻辑。 */
#ifndef PAOS_INDICATOR_SESSION_H
#define PAOS_INDICATOR_SESSION_H

#include <stdint.h>

enum status { BLANK, NORMAL, LOW };

/* Compare the full frame, including any embedded zero bytes.
 * 比较整帧，内嵌零字节不能提前结束匹配。 */
static int matches(const uint8_t *line, unsigned length, const char *command)
{
    for (unsigned i = 0; i < length; ++i)
        if (!command[i] || line[i] != (uint8_t)command[i]) return 0;
    return command[length] == '\0';
}

static enum status session(uint8_t (*receive)(void), void (*send)(const char *))
{
    volatile enum status displayed = BLANK;
    uint8_t line[sizeof("SHOW 1 NORMAL") - 1];
    send("READY MICRO\n");
    for (;;) {
        unsigned length = 0;
        int overflow = 0;
        uint8_t byte;
        /* Drain a rejected frame through LF. Never parse its tail as a command.
         * 超长帧一直丢弃到换行，尾部不能成为另一条命令。 */
        while ((byte = receive()) != '\n') {
            if (length < sizeof line) line[length++] = byte;
            else overflow = 1;
        }
        if (overflow) {
            send("DENIED\n");
        } else if (matches(line, length, "STOP")) {
            send("BYE MICRO\n");
            return displayed;
#ifndef OMIT_DIAGNOSTICS
        } else if (matches(line, length, "VERSION")) {
            send("INFO PAOS-MICRO 1\n");
#endif
        } else if (displayed == BLANK && matches(line, length, "SHOW 1 NORMAL")) {
            displayed = NORMAL;
            send("ACK 1 NORMAL\n");
        } else if (displayed == BLANK && matches(line, length, "SHOW 1 LOW")) {
            displayed = LOW;
            send("ACK 1 LOW\n");
        } else {
            send("DENIED\n");
        }
    }
}

#endif
