/* Resident Micro for one private emulated UART. No secrets, physical I/O or persistence.
 * 常驻 Micro 仅用于专用仿真串口。不含密钥，不操作实物，不持久化。 */
#ifndef PAOS_RESIDENT_SESSION_H
#define PAOS_RESIDENT_SESSION_H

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

static enum status session(uint8_t (*receive)(void), void (*send)(const char *))
{
    char line[LIMIT + 1], id[ID + 1], counter[COUNT + 1];
    volatile enum status displayed = BLANK;
    uint32_t last = 0;
    int bound = 0, pending = 0;
    send("READY MICRO 2\n");
    for (;;) {
        if (!read_line(receive, line)) goto deny;
        line[4] = 0;
        if (!bound) {
            if (!bind_id(id, line)) goto deny;
            bound = 1;
            send("BOUND "); send(id); send("\n");
            continue;
        }
        if (line[5 + ID] != ' ') goto deny;
        line[5 + ID] = 0;
        if (!equal(id, line + 5)) goto deny;
        char *arg = line + 6 + ID;
        if (!pending && equal(line, "SHOW") && last != UINT32_MAX) {
            encode_count(counter, last + 1);
            for (unsigned i = 0; i < COUNT; ++i)
                if (arg[i] != counter[i]) goto deny;
            if (arg[COUNT] != ' ') goto deny;
            const char *level = arg + COUNT + 1;
            if (equal(level, "LOW")) displayed = LOW;
            else if (equal(level, "NORMAL")) displayed = NORMAL;
            else goto deny;
            ++last;
            pending = 1;
            send("ACK ");
        } else {
            encode_count(counter, last);
            if (!equal(arg, counter)) goto deny;
            if (!pending && equal(line, "STOP")) {
                send("BYE "); send(id); send(" "); send(counter); send("\n");
                return displayed;
            }
            if (!pending || !equal(line, "READ")) goto deny;
            pending = 0;
            send("STATE ");
        }
        send(id); send(" "); send(counter);
        send(displayed == LOW ? " LOW\n" : " NORMAL\n");
        continue;
    deny:
        send("DENIED\n");
    }
}
#endif
