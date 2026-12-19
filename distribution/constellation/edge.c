/* One local RAM sample per unprivileged guest session.
 * 每次来宾会话降权后仅允许读取一次本机内存快照。 */
#define _GNU_SOURCE
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include "node.h"

/* Linux meminfo labels KiB as kB. Apply the receiver's numeric bounds here.
 * Linux 用 kB 标记 KiB。发送前沿用接收端的整数格式和上限。 */
static int kib(const char *p, unsigned *out)
{
    while (*p == ' ' || *p == '\t') ++p;
    return node_uint(&p, out) || strcmp(p, " kB") ? -1 : 0;
}

static int memory(FILE *source, unsigned *total, unsigned *available)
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
            if (have_total || kib(line + 9, total)) return -1;
            have_total = 1;
        } else if (!strncmp(line, "MemAvailable:", 13)) {
            if (have_available || kib(line + 13, available)) return -1;
            have_available = 1;
        }
        line = end + 1;
    }
    return have_total && have_available && *total && *available <= *total ? 0 : -1;
}

static int edge(int fd)
{
    char line[128];
    if (node_send(fd, "READY EDGE") || node_recv(fd, line, sizeof line) || strcmp(line, "READ 1"))
        return -1;
    FILE *source = fopen("/proc/meminfo", "r");
    if (!source) return -1;
    unsigned total = 0, available = 0;
    int result = memory(source, &total, &available);
    if (fclose(source) || result || node_send(fd, "SAMPLE 1 %u %u", total, available))
        return -1;
    if (node_recv(fd, line, sizeof line) || strcmp(line, "STOP"))
        return -1;
    return node_send(fd, "BYE EDGE");
}

int main(void)
{
    int fd = node_open();
    if (fd < 0) return 1;
    int result = edge(fd);
    return close(fd) || result ? 1 : 0;
}
