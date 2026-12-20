/* Only the authenticated runtime requests these fixed local operations.
 * 仅由已核验请求的运行时调用固定本地操作。远端数据不会传给 CLI。 */
#define PAOS_QUERY
#include "../pc/query.c"
#include "../constellation/meminfo.h"

int main(int argc, char **argv)
{
    if (argc != 2 || getuid() != 1101 || geteuid() != 1101 ||
        getgid() != 1101 || getegid() != 1101 || getgroups(0, NULL) != 0 ||
        prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0) != 1)
        return 1;

    enum { GUEST_KIB = 768 * 1024 };
    unsigned total, available;
    if (!strcmp(argv[1], "sample")) {
        if (node_memory(&total, &available) || total < MODEL_KIB || total > GUEST_KIB)
            return 1;
        return printf("SAMPLE 1 %u %u\n", total, available) < 0 || fflush(stdout);
    }
    /* Only the server's own free memory determines routing capacity.
     * 只有服务器自身可用内存参与路由容量判断。 */
    if (strcmp(argv[1], "route") || node_memory(&total, &available) ||
        total > GUEST_KIB || available < MODEL_KIB)
        return 1;
    char reply[MAX_REPLY + 1] = {0};
    int launched = 0;
    return run_route(reply, &launched) || launched != 1 || !memory_intent(reply);
}
