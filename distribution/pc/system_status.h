/* Include in guest.c after live.h with _GNU_SOURCE enabled.
 * 仅供访客控制台使用。状态失败时不影响其他页面数据。 */
#ifndef PAOS_PC_SYSTEM_STATUS_H
#define PAOS_PC_SYSTEM_STATUS_H

#include <limits.h>
#include <stdint.h>
#include <string.h>

enum {
    PC_STATUS_BYTES = sizeof("PC STATUS interfaces=4294967295 mounts=4294967295 swaps=4294967295"
                             " state_kib=18446744073709551615\n") - 1,
    PC_STATUS_MS = 2000
};

static void pc_status_clear(struct live_view *view)
{
    view->system_valid = 0;
    view->interfaces = view->mounts = view->swaps = 0;
    view->state_kib = 0;
}

/* Decimal ASCII only. Check overflow before multiplication.
 * 严格解析十进制 ASCII，在乘法前检查上界。 */
static int pc_status_field(const char **cursor, const char *end, const char *prefix,
                           uint64_t limit, uint64_t *out)
{
    size_t n = strlen(prefix);
    if ((size_t)(end - *cursor) <= n || memcmp(*cursor, prefix, n))
        return 0;
    const char *first = *cursor + n, *s = first;
    uint64_t value = 0;
    while (s < end && *s >= '0' && *s <= '9') {
        unsigned digit = (unsigned)(*s - '0');
        if ((s != first && *first == '0') || value > (limit - digit) / 10)
            return 0;
        value = value * 10 + digit;
        ++s;
    }
    if (s == first)
        return 0;
    *out = value;
    *cursor = s;
    return 1;
}

static inline int pc_status_parse(struct live_view *view, const char *line, size_t size)
{
    if (!view)
        return 0;
    pc_status_clear(view);
    if (!line || !size || size > PC_STATUS_BYTES)
        return 0;
    _Static_assert(UINT_MAX >= UINT32_MAX && ULLONG_MAX >= UINT64_MAX, "PC status field widths");
    const char *end = line + size;
    uint64_t interfaces, mounts, swaps, state;
    if (!pc_status_field(&line, end, "PC STATUS interfaces=", UINT32_MAX, &interfaces) ||
        !pc_status_field(&line, end, " mounts=", UINT32_MAX, &mounts) ||
        !pc_status_field(&line, end, " swaps=", UINT32_MAX, &swaps) ||
        !pc_status_field(&line, end, " state_kib=", UINT64_MAX, &state) ||
        !state || end - line != 1 || *line != '\n')
        return 0;
    view->interfaces = (unsigned)interfaces;
    view->mounts = (unsigned)mounts;
    view->swaps = (unsigned)swaps;
    view->state_kib = state;
    view->system_valid = 1;
    return 1;
}

#ifdef __linux__
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static int pc_status_operator(void)
{
    uid_t uid, effective, saved;
    gid_t group, egid, sgid;
    return getresuid(&uid, &effective, &saved) == 0 &&
           getresgid(&group, &egid, &sgid) == 0 &&
           uid == 1101 && effective == 1101 && saved == 1101 &&
           group == 1101 && egid == 1101 && sgid == 1101 &&
           getgroups(0, NULL) == 0 && prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0) == 1;
}

static long long pc_status_ms(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t) || t.tv_sec < 0 ||
        t.tv_sec > (LLONG_MAX - PC_STATUS_MS - 999) / 1000)
        return -1;
    return t.tv_sec * 1000LL + t.tv_nsec / 1000000;
}

/* Success requires both EOFs and a normal zero exit within one deadline.
 * 输出、错误流和退出共用一个截止时间，拒绝任意错误输出。 */
static int pc_status_receive(pid_t pid, int output, int errors, long long deadline,
                             struct live_view *view)
{
    struct pollfd stream[] = {{output, POLLIN, 0}, {errors, POLLIN, 0}};
    char line[PC_STATUS_BYTES + 1];
    size_t used = 0;
    for (;;) {
        long long now = pc_status_ms();
        if (now < 0 || now >= deadline)
            break;
        if (stream[0].fd < 0 && stream[1].fd < 0) {
            int status;
            pid_t done = waitpid(pid, &status, WNOHANG);
            if (done == pid)
                return WIFEXITED(status) && WEXITSTATUS(status) == 0 &&
                       pc_status_parse(view, line, used);
            if (done < 0 && errno != EINTR)
                return 0;
        }
        int wait_ms = (int)(deadline - now);
        if (poll(stream, 2, wait_ms < 10 ? wait_ms : 10) < 0) {
            if (errno == EINTR)
                continue;
            break;
        }
        if (stream[1].revents) {
            char byte;
            if (read(errors, &byte, 1) != 0)
                break;
            stream[1].fd = -1;
        }
        if (stream[0].revents) {
            ssize_t n = read(output, line + used, sizeof line - used);
            if (n < 0 || (used += (size_t)n) > PC_STATUS_BYTES)
                break;
            if (n == 0)
                stream[0].fd = -1;
        }
    }
    kill(pid, SIGKILL);
    while (waitpid(pid, NULL, 0) < 0 && errno == EINTR) {}
    return 0;
}
#endif

static int pc_status(struct live_view *view)
{
    if (!view)
        return 0;
    pc_status_clear(view);
#ifdef __linux__
    const long long start = pc_status_ms();
    int pipes[3][2] = {{-1, -1}, {-1, -1}, {-1, -1}};
    int ok = 0;
    if (start < 0 || !pc_status_operator())
        return 0;
    for (int i = 0; i < 3; ++i)
        if (pipe2(pipes[i], O_CLOEXEC) || pipes[i][0] < 3 || pipes[i][1] < 3)
            goto done;
    /* Empty stdin, fixed argv and empty environment. No inherited guest handles.
     * 标准输入直接结束，不传递环境、终端、帧缓冲或其他访客描述符。 */
    pid_t pid = fork();
    if (pid == 0) {
        char *const argv[] = {"/bin/paos", "pc-status", NULL};
        char *const env[] = {NULL};
        struct rlimit address = {64u << 20, 64u << 20}, core = {0, 0};
        if (dup2(pipes[0][0], 0) < 0 || dup2(pipes[1][1], 1) < 0 ||
            dup2(pipes[2][1], 2) < 0 || close_range(3, UINT_MAX, 0) ||
            setrlimit(RLIMIT_AS, &address) || setrlimit(RLIMIT_CORE, &core))
            _exit(126);
        execve(argv[0], argv, env);
        _exit(127);
    }
    if (pid < 0)
        goto done;
    for (int i = 0; i < 3; ++i) {
        close(pipes[i][1]);
        pipes[i][1] = -1;
    }
    ok = pc_status_receive(pid, pipes[1][0], pipes[2][0], start + PC_STATUS_MS, view);
done:
    for (int i = 0; i < 3; ++i)
        for (int j = 0; j < 2; ++j)
            if (pipes[i][j] >= 0)
                close(pipes[i][j]);
    return ok;
#else
    return 0;
#endif
}

#endif
