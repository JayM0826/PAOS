// SPDX-License-Identifier: Apache-2.0
// Standalone read-only probe. No light task is compiled in.
// 独立只读探测程序，编译时不含照明任务。
#ifndef PAOS_TRIAD_PROBE_H
#define PAOS_TRIAD_PROBE_H

#include <stdint.h>
#include <string.h>

static void probe_run(uint8_t (*receive)(void), void (*send)(const char *),
                      const char *report)
{
    static const char query[] = "PROBE 1";
    send("PROBE READY\n");
    for (;;) {
        uint8_t frame[sizeof query - 1];
        unsigned n = 0;
        int invalid = 0;
        uint8_t byte;
        while ((byte = receive()) != '\n') {
            if (n < sizeof frame) frame[n++] = byte;
            else invalid = 1;
        }
        send(!invalid && n == sizeof frame && !memcmp(frame, query, n)
             ? report : "DENY\n");
    }
}
#endif
