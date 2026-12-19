/* Reuse the bounded /bin/paos route-standard child and its exact reply parser.
 * 复用固定参数、限时限资源的本地路由和严格响应校验，不链接图形组件。 */
#ifndef PAOS_QUERY
#define PAOS_QUERY
#endif
#include "../pc/query.c"
#include "node.h"
#include "meminfo.h"

static int server(int fd)
{
    char line[128];
    if (node_send(fd, "READY SERVER") || node_recv(fd, line, sizeof line))
        return -1;

    /* Offer once. An idle server may stop here without receiving Edge data
     * or launching the classifier. / 仅报告一次容量。空闲节点可直接关机，
     * 不接收 Edge 数据，也不启动分类器。 */
    if (!strcmp(line, "OFFER 1")) {
        unsigned local_total = 0, local_available = 0;
        if (node_memory(&local_total, &local_available) ||
            node_send(fd, "CAPACITY 1 %u %u", local_total, local_available) ||
            node_recv(fd, line, sizeof line))
            return -1;
        if (!strcmp(line, "STOP"))
            return node_send(fd, "BYE SERVER");
    }

    unsigned total, available;
    if (node_sample(line, &total, &available))
        return -1;

    /* The classifier sees only the fixed memory question, never serial input.
     * 意图识别只接收预置内存问题。串口样本只用于确定性的可用内存比例计算。 */
    char reply[MAX_REPLY + 1] = {0};
    int launched = 0;
    if (run_route(reply, &launched) || launched != 1 || !memory_intent(reply))
        return -1;
    const char *status = 100ULL * available >= 20ULL * total ? "NORMAL" : "LOW";
    if (node_send(fd, "RESULT 1 %u %u %s", total, available, status) ||
        node_recv(fd, line, sizeof line) || strcmp(line, "STOP"))
        return -1;
    return node_send(fd, "BYE SERVER");
}

int main(void)
{
    int fd = node_open();
    if (fd < 0) return 1;
    int result = server(fd);
    return close(fd) || result ? 1 : 0;
}
