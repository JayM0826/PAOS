#ifndef PAOS_LAB_MEMINFO_H
#define PAOS_LAB_MEMINFO_H

#include <stdio.h>
#include <string.h>
#include "node.h"

/* Linux meminfo labels KiB as kB. Apply the receiver's numeric bounds here.
 * Linux 用 kB 标记 KiB。发送前沿用接收端的整数格式和上限。 */
static int meminfo_kib(const char *p, unsigned *out)
{
    while (*p == ' ' || *p == '\t') ++p;
    return node_uint(&p, out) || strcmp(p, " kB") ? -1 : 0;
}

static int parse_meminfo(FILE *source, unsigned *total, unsigned *available)
{
    enum { MAX_REPORT = 64 * 1024 };
    char report[MAX_REPORT + 1];
    size_t n = fread(report, 1, sizeof report, source);
    if (!n || n > MAX_REPORT || ferror(source) || !feof(source) ||
        report[n - 1] != '\n' || memchr(report, 0, n))
        return -1;
    int have_total = 0, have_available = 0;
    for (char *line = report; line < report + n;) {
        char *end = memchr(line, '\n', (size_t)(report + n - line));
        if (!end || line == end) return -1;
        *end = 0;
        if (!strncmp(line, "MemTotal:", 9)) {
            if (have_total || meminfo_kib(line + 9, total)) return -1;
            have_total = 1;
        } else if (!strncmp(line, "MemAvailable:", 13)) {
            if (have_available || meminfo_kib(line + 13, available)) return -1;
            have_available = 1;
        }
        line = end + 1;
    }
    return have_total && have_available && *total && *available <= *total ? 0 : -1;
}

/* Read only this guest's fixed procfs file after dropping privileges.
 * 降权后仅读取当前来宾内的固定文件。 */
static int node_memory(unsigned *total, unsigned *available)
{
    FILE *source = fopen("/proc/meminfo", "r");
    if (!source) return -1;
    int result = parse_meminfo(source, total, available);
    return fclose(source) || result ? -1 : 0;
}

#endif
