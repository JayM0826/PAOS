/* One local RAM sample per unprivileged guest session.
 * 每次来宾会话降权后仅允许读取一次本机内存快照。 */
#define _GNU_SOURCE
#include <string.h>
#include <unistd.h>
#include "node.h"
#include "meminfo.h"

static int edge(int fd)
{
    char line[128];
    if (node_send(fd, "READY EDGE") || node_recv(fd, line, sizeof line) || strcmp(line, "READ 1"))
        return -1;
    unsigned total = 0, available = 0;
    if (node_memory(&total, &available) || node_send(fd, "SAMPLE 1 %u %u", total, available))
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
