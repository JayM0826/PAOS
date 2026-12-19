/* The router can suggest one action. Only the operator can grant a read.
 * 路由只产生建议，读取许可来自本机会话的二次确认。 */
#define _GNU_SOURCE
#include "live.h"
#include <limits.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

enum { MODEL_KIB = 8192, MAX_REPLY = 512, ROUTE_MS = 5000, CONFIRM_MS = 60000 };

/* Exact compact serde_json wire format, with no extensions or duplicate keys.
 * 只接受本镜像 CLI 的规范 JSON 帧。 */
static int take(const char **p, const char *literal)
{
    size_t n = strlen(literal);
    if (strncmp(*p, literal, n))
        return 0;
    *p += n;
    return 1;
}

static int number(const char **p)
{
    const char *s = *p;
    int n = 0;
    if (*s < '0' || *s > '9') return -1;
    do {
        if (s - *p >= 7 || (s != *p && **p == '0')) return -1;
        n = 10 * n + *s++ - '0';
    } while (*s >= '0' && *s <= '9');
    *p = s;
    return n;
}

static int score(const char **p)
{
    int n = number(p);
    for (int hits = 0; hits <= 6; ++hits)
        if (n == hits * 100 / 6) return n;
    return -1;
}

static int memory_intent(const char *p)
{
    if (!take(&p, "{\"budget_kib\":8192,\"charge\":0,\"compact_score\":")) return 0;
    int compact = score(&p);
    if (compact < 0 || !take(&p, ",\"context_score\":")) return 0;
    int context = score(&p);
    if (context < 0 || (compact < 50 && context < 50) ||
        !take(&p, ",\"dispatches\":1,\"mode\":\"LOCAL_ROUTE\",\"operation\":\"standard\","
                  "\"reason\":\"ELIGIBLE\",\"result\":{\"budget_kib\":8192,\"elapsed_us\":"))
        return 0;
    int elapsed = number(&p);
    const char *profile = compact >= 50 ? "compact" : "context";
    return elapsed >= 0 && elapsed < 2000000 &&
           take(&p, compact >= 50 ? ",\"estimated_kib\":4096" : ",\"estimated_kib\":8192") &&
           take(&p, ",\"label\":\"system\",\"mode\":\"LOCAL_INTENT\",\"profile\":\"") &&
           take(&p, profile) && take(&p, "\"},\"selected\":\"") && take(&p, profile) &&
           !strcmp(p, "\",\"standard\":\"status-v1\"}\n");
}

struct policy {
    long long now_ms;
    unsigned model_kib, quota;
    int operator_ok;
};

struct ledger {
    unsigned id, dispatch, grants, charges;
    long long pending_until;
};

/* Charges count local attempt credits. The model's monetary charge must be zero.
 * 扣减的是会话内派发次数，模型费用必须为零。 */
static enum decision receipt(int fd, struct ledger *s, enum decision result, const char *reason)
{
    static const char *const status[] = {"deny", "suggest", "allow", "cancel"};
    char row[192];
    int n = snprintf(row, sizeof row,
                     "PC RECEIPT id=%u status=%s dispatch=%u grants=%u charges=%u reason=%s\n",
                     s->id, status[result], s->dispatch, s->grants, s->charges, reason);
    if (n <= 0 || (size_t)n >= sizeof row || write(fd, row, (size_t)n) != n) {
        s->pending_until = 0;
        if (result == READ_MEMORY) --s->grants;
        return DENIED;
    }
    return result;
}

typedef const char *(*router)(char *out, int *launched);

static enum decision decide(struct ledger *s, char key, int present, int fd,
                            struct policy limits, router invoke)
{
    long long expiry = s->pending_until;
    s->pending_until = 0; /* Consume even a failed confirmation. / 失败也消耗确认机会。 */
    if (key == 'n' && expiry)
        return receipt(fd, s, CANCELLED, "operator");
    if (key == 'a' && s->id < UINT_MAX)
        ++s->id;
    else if (key != 'y' || !expiry)
        return receipt(fd, s, DENIED, "no_request");

    if (!limits.operator_ok)
        return receipt(fd, s, DENIED, "revoked");
    if (!present)
        return receipt(fd, s, DENIED, "no_model");
    if (limits.now_ms < 0 || limits.now_ms > LLONG_MAX - CONFIRM_MS)
        return receipt(fd, s, DENIED, "clock");
    if (limits.model_kib < MODEL_KIB || s->charges > limits.quota)
        return receipt(fd, s, DENIED, "budget");
    if (key == 'y') {
        if (limits.now_ms >= expiry || limits.now_ms < expiry - CONFIRM_MS)
            return receipt(fd, s, DENIED, "timeout");
        ++s->grants;
        return receipt(fd, s, READ_MEMORY, "confirmed");
    }
    if (s->charges == limits.quota)
        return receipt(fd, s, DENIED, "quota");
    char reply[MAX_REPLY + 1] = {0};
    int launched = 0;
    const char *error = invoke(reply, &launched);
    if (launched) {
        ++s->dispatch;
        ++s->charges;
    }
    if (error || !launched || !memory_intent(reply))
        return receipt(fd, s, DENIED, error ? error : "invalid_route");
    s->pending_until = limits.now_ms + CONFIRM_MS;
    return receipt(fd, s, SUGGEST_MEMORY, "system");
}

#ifdef __linux__
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <stdlib.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>

static long long now_ms(void)
{
    struct timespec t;
    return clock_gettime(CLOCK_MONOTONIC, &t) ? -1 : t.tv_sec * 1000LL + t.tv_nsec / 1000000;
}

/* Drain at most one reply, reject stderr and bound the wait even after EOF.
 * 即使子进程先关输出后挂起，等待仍受同一截止时间限制。 */
static const char *receive(pid_t child, int output, int errors, char *reply, long long deadline)
{
    struct pollfd fds[] = {{output, POLLIN, 0}, {errors, POLLIN, 0}};
    size_t used = 0;
    const char *failure = "child";
    for (;;) {
        long long now = now_ms();
        if (now < 0 || now >= deadline) {
            failure = "timeout";
            break;
        }
        if (fds[0].fd < 0 && fds[1].fd < 0) {
            int status;
            pid_t done = waitpid(child, &status, WNOHANG);
            if (done == child)
                return WIFEXITED(status) && !WEXITSTATUS(status) && used ? NULL : "child";
            if (done < 0 && errno != EINTR) return "child";
        }
        int remaining = (int)(deadline - now);
        int ready = poll(fds, 2, remaining > 10 ? 10 : remaining);
        if (ready < 0 && errno == EINTR) continue;
        if (ready < 0) break;
        if (fds[1].revents) {
            char byte;
            if (read(errors, &byte, 1) != 0) break;
            fds[1].fd = -1;
        }
        if (fds[0].revents) {
            ssize_t n = read(output, reply + used, MAX_REPLY + 1 - used);
            if (n < 0 || used + n > MAX_REPLY || memchr(reply + used, 0, (size_t)n))
                break;
            if (!n) fds[0].fd = -1;
            used += n;
            reply[used] = 0;
        }
    }
    kill(child, SIGKILL);
    while (waitpid(child, NULL, 0) < 0 && errno == EINTR) {}
    return failure;
}

static const char *run_route(char *reply, int *launched)
{
    /* "show memory usage" as ASCII hex. No terminal bytes or newline. */
    static const char frame[] = "73686f77206d656d6f7279207573616765";
    int in[2] = {-1, -1}, out[2] = {-1, -1}, err[2] = {-1, -1};
    const char *result = "start";
    long long start = now_ms();
    if (start < 0 || pipe2(in, O_CLOEXEC) || pipe2(out, O_CLOEXEC) || pipe2(err, O_CLOEXEC) ||
        write(in[1], frame, sizeof frame - 1) != (ssize_t)(sizeof frame - 1))
        goto done;
    /* Both the CLI and the fixture read to EOF. End the frame before either
     * process can wait on the other. / 先关闭写端，以 EOF 结束输入帧。 */
    int closed = close(in[1]);
    in[1] = -1;
    if (closed < 0) goto done;
    pid_t pid = fork();
    if (pid == 0) {
        char *const argv[] = {"/bin/paos", "route-standard", NULL};
        struct rlimit address = {64u << 20, 64u << 20}, core = {0, 0};
        if (dup2(in[0], 0) < 0 || dup2(out[1], 1) < 0 || dup2(err[1], 2) < 0 ||
            close_range(3, UINT_MAX, 0) || clearenv() ||
            setrlimit(RLIMIT_AS, &address) || setrlimit(RLIMIT_CORE, &core))
            _exit(126);
        execv(argv[0], argv);
        _exit(127);
    }
    if (pid < 0) goto done;
    *launched = 1;
    close(out[1]); out[1] = -1;
    close(err[1]); err[1] = -1;
    result = receive(pid, out[0], err[0], reply, start + ROUTE_MS);
done:
    for (int i = 0; i < 2; ++i) {
        if (in[i] >= 0) close(in[i]);
        if (out[i] >= 0) close(out[i]);
        if (err[i] >= 0) close(err[i]);
    }
    return result;
}

enum decision pc_query(char key, int model_present, int log_fd)
{
    static struct ledger session;
    /* Recheck the guest account on every request. The worker owns the eight
     * launches per boot across UI restarts. Manual navigation is independent.
     * 每次复核访客账号。后台服务每次开机最多派发八次，重启界面不重置，手动查询不扣额。 */
    struct rlimit space;
    struct policy limits = {
        .now_ms = now_ms(), .quota = 8,
        .model_kib = !getrlimit(RLIMIT_AS, &space) && space.rlim_cur >= (64u << 20) ? MODEL_KIB : 0,
        .operator_ok = getuid() == 1101 && geteuid() == 1101 && getgid() == 1101 &&
                       getegid() == 1101 && getgroups(0, NULL) == 0 &&
                       prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0) == 1
    };
    return decide(&session, key, model_present, log_fd, limits, run_route);
}
#endif
