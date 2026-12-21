/* Unified Micro for one private emulated UART. No secrets, physical I/O or persistence.
 * 统一镜像的 Micro 仅用于专用仿真串口。不含密钥，不操作实物，不持久化。 */
#ifndef PAOS_UNIFIED_SESSION_H
#define PAOS_UNIFIED_SESSION_H

#include <stdint.h>

enum { ID = 32, COUNT = 8, LIMIT = 53 };
enum status { BLANK, NORMAL, LOW };

static int equal(const char *a, const char *b)
{
    while (*a && *a == *b) { ++a; ++b; }
    return *a == *b;
}

static int hex_digit(char c)
{
    return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f');
}

static void encode_count(char *out, uint32_t n)
{
    out[COUNT] = 0;
    for (unsigned i = COUNT; i; --i) {
        out[i-1] = "0123456789abcdef"[n & 15];
        n >>= 4;
    }
}

/* A rejected line consumes its LF, including bytes following a NUL or overflow.
 * 拒绝时仍读取到换行，内嵌空字节或溢出后的尾部不得单独执行。 */
static int read_line(uint8_t (*receive)(void), char *line)
{
    unsigned n = 0;
    int ok = 1;
    uint8_t ch;
    while ((ch = receive()) != '\n') {
        if (n == LIMIT || ch < 32 || ch > 126) ok = 0;
        else line[n++] = (char)ch;
    }
    line[n] = 0;
    return ok && n >= 5 + ID && line[4] == ' ';
}

static int bind_id(char *id, const char *line)
{
    if (!equal(line, "OPEN") || line[5 + ID]) return 0;
    for (unsigned i = 0; i < ID; ++i) {
        if (!hex_digit(line[5 + i])) return 0;
        id[i] = line[5 + i];
    }
    id[ID] = 0;
    return 1;
}

/* SCB CPUID and CMSDK UART0 on the emulated MPS2 AN385. The wake-enabled port
 * must still have both directions enabled, no overrun, and the expected divisor.
 * 检查仿真 CPU 型号和 UART0 的收发使能、溢出标志及分频值。 */
static int healthy(void)
{
    const volatile uint32_t *const cpuid = (const volatile uint32_t *)0xe000ed00;
    const volatile uint32_t *const port = (const volatile uint32_t *)0x40004000;
    return (*cpuid & 0xff00fff0u) == 0x4100c230u &&
           (port[1] & 12u) == 0 && port[2] == 11u && port[4] == 217u;
}

enum phase { UNBOUND, DESCRIBE, CHECK, IDLE, READBACK };

static void session(uint8_t (*receive)(void), void (*send)(const char *))
{
    char line[LIMIT + 1], id[ID + 1], counter[COUNT + 1];
    volatile enum status displayed = BLANK;
    uint32_t last = 0;
    enum phase phase = UNBOUND;
    send("READY MICRO 3\n");
    for (;;) {
        if (!read_line(receive, line)) goto deny;
        line[4] = 0;
        if (phase == UNBOUND) {
            if (!bind_id(id, line)) goto deny;
            phase = DESCRIBE;
            send("BOUND "); send(id); send("\n");
            continue;
        }
        if (line[5 + ID] != ' ') goto deny;
        line[5 + ID] = 0;
        if (!equal(id, line + 5)) goto deny;
        const char *arg = line + 6 + ID;
        if (phase == DESCRIBE) {
            if (!equal(line, "CAPS") || !equal(arg, "3")) goto deny;
            phase = CHECK;
            send("CAPS "); send(id); send(" INDICATOR LOW NORMAL HEALTH\n");
            continue;
        }
        if (!healthy() || (last == 0 ? displayed != BLANK :
                           (displayed != LOW && displayed != NORMAL))) {
            send("FAULT\n");
            return;
        }
        if (phase == IDLE && equal(line, "SHOW") && last != UINT32_MAX) {
            encode_count(counter, last + 1);
            for (unsigned i = 0; i < COUNT; ++i)
                if (arg[i] != counter[i]) goto deny;
            if (arg[COUNT] != ' ') goto deny;
            const char *level = arg + COUNT + 1;
            if (equal(level, "LOW")) displayed = LOW;
            else if (equal(level, "NORMAL")) displayed = NORMAL;
            else goto deny;
            ++last;
            phase = READBACK;
            send("ACK ");
        } else {
            encode_count(counter, last);
            if (!equal(arg, counter)) goto deny;
            if (phase == IDLE && equal(line, "STOP")) {
                send("BYE "); send(id); send(" "); send(counter); send("\n");
                return;
            }
            if (phase == READBACK && equal(line, "READ")) {
                phase = CHECK;
                send("STATE ");
            } else if (phase == CHECK && equal(line, "PING")) {
                phase = IDLE;
                send("HEALTH ");
            } else goto deny;
        }
        send(id); send(" "); send(counter);
        send(displayed == BLANK ? " BLANK" : displayed == LOW ? " LOW" : " NORMAL");
        send(phase == IDLE ? " OK\n" : "\n");
        continue;
    deny:
        send("DENIED\n");
    }
}
#endif
