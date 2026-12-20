/* Full for the isolated autonomy lab. / 受限委托实验中的 Full 控制端。 */
#define _GNU_SOURCE
#include <fcntl.h>
#include <grp.h>
#include <signal.h>
#include <sodium.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/reboot.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>
#include "../trust/trust.h"

struct action {
    enum operation request, response;
    const char *service, *record, *display;
};
static const struct action start = {DELEGATE, ACCEPT, "delegate", "accepted", "FULL OFFLINE"};
static const struct action resume = {FETCH, RESULT, "fetch", "lux12.on", "FULL DONE 1 12 ON"};

static int valid(const struct trust_ctx *ctx)
{
    time_t now = time(NULL);
    return now > 0 && !trust_valid(ctx, (uint64_t)now);
}

/* One bounded ASCII line, no recovery from partial input. / 一条有界 ASCII 行，残缺即终止。 */
static int receive(int fd, char *buf, size_t n)
{
    for (size_t i = 0; i < n; i++) {
        if (read(fd, buf + i, 1) != 1) return 0;
        if (buf[i] == '\n') {
            buf[i] = 0;
            return i > 0;
        }
        if (buf[i] < ' ' || buf[i] > '~') return 0;
    }
    return 0;
}

static int line(int fd, const char *msg)
{
    size_t size = strlen(msg);
    return write(fd, msg, size) == (ssize_t)size && write(fd, "\n", 1) == 1;
}

static int call(int tx, int rx, const char *msg, const char *expected)
{
    char buf[128];
    return line(tx, msg) && receive(rx, buf, sizeof buf) && !strcmp(buf, expected);
}

/* Private Core pipe. Only fixed local identifiers enter the command stream.
 * Core 私有管道只接受本地固定标识。 */
static int authorize(int tx, int rx, const char *service)
{
    const char *ok = "{\"ok\":{}}";
    if (!call(tx, rx, "{\"op\":\"enroll\",\"id\":\"operator\",\"kind\":\"user\"}", ok) ||
        !call(tx, rx, "{\"op\":\"enroll\",\"id\":\"edge\",\"kind\":\"device\"}", ok))
        return 0;
    const char *steps[] = {
        "{\"op\":\"register\",\"id\":\"%s\",\"device\":\"edge\",\"capability\":\"light.%s\"}",
        "{\"op\":\"start_service\",\"id\":\"%s\"}",
        "{\"op\":\"grant\",\"id\":\"permit\",\"actor\":\"operator\",\"service\":\"%s\",\"task\":\"lighting\"}",
        "{\"op\":\"submit\",\"id\":\"lighting\",\"actor\":\"operator\",\"priority\":1,"
        "\"steps\":[{\"service\":\"%s\",\"grant\":\"permit\"}]}"
    };
    char command[256], expect[128];
    for (size_t i = 0; i < sizeof steps / sizeof steps[0]; i++) {
        int n = snprintf(command, sizeof command, steps[i], service, service);
        if (n <= 0 || n >= (int)sizeof command || !call(tx, rx, command, ok)) return 0;
    }
    snprintf(expect, sizeof expect, "{\"ok\":{\"index\":0,\"service\":\"%s\"}}", service);
    return call(tx, rx, "{\"op\":\"claim\",\"id\":\"lighting\"}", expect) &&
        call(tx, rx, "{\"op\":\"check\",\"id\":\"lighting\",\"index\":0}", ok);
}

static int delegate(int tx, int rx, const struct action *a, const struct trust_ctx *ctx)
{
    char frame[512], msg[128], expected[128];
    if (!valid(ctx) || !authorize(tx, rx, a->service)) return 0;
    if (!valid(ctx) || trust_sign(ctx, a->request, frame) || !line(1, frame) ||
        !receive(0, frame, sizeof frame) || trust_verify(ctx, a->response, frame) || !valid(ctx)) {
        /* Never re-dispatch after an uncertain reply. / 回复未决时不得重派。 */
        call(tx, rx, "{\"op\":\"interrupt\",\"id\":\"lighting\",\"index\":0}", "{\"ok\":{}}");
        return 0;
    }
    snprintf(msg, sizeof msg,
             "{\"op\":\"finish\",\"id\":\"lighting\",\"index\":0,\"result\":\"%s\"}", a->record);
    snprintf(expected, sizeof expected,
             "{\"ok\":{\"next\":1,\"result\":\"%s\",\"state\":\"DONE\"}}", a->record);
    return call(tx, rx, msg, "{\"ok\":{}}") &&
        call(tx, rx, "{\"op\":\"inspect\",\"id\":\"lighting\"}", expected);
}

static int completed(pid_t pid)
{
    int status;
    return waitpid(pid, &status, 0) == pid && WIFEXITED(status) && !WEXITSTATUS(status);
}

static int session(const char *cli, const char *db, struct trust_ctx *ctx)
{
    char request[32], owner[65];
    unsigned char binding[32];
    const struct action *a;
    if (!line(1, "FULL READY") || !receive(0, request, sizeof request)) return 0;
    if (!strcmp(request, "START")) a = &start;
    else if (!strcmp(request, "RESUME")) a = &resume;
    else return 0;
    if (!valid(ctx) || trust_binding(ctx, binding)) return 0;
    /* The public session digest binds the fresh lab store. The signer stays outside Core.
     * 以公开会话摘要绑定新建的实验库，签名私钥不传给 Core。 */
    sodium_bin2hex(owner, sizeof owner, binding, sizeof binding);
    int tx[2], rx[2];
    if (pipe2(tx, O_CLOEXEC) || pipe2(rx, O_CLOEXEC)) return 0;
    pid_t child = fork();
    if (child < 0) return 0;
    if (child == 0) {
        trust_clear(ctx);
        if (dup2(tx[0], 0) < 0 || dup2(rx[1], 1) < 0) _exit(1);
        execle(cli, "paos", "system-init", db, owner, (char *)NULL, (char *const[]){NULL});
        _exit(1);
    }
    close(tx[0]);
    close(rx[1]);
    int ok = delegate(tx[1], rx[0], a, ctx);
    close(tx[1]);
    char extra;
    ok = ok && read(rx[0], &extra, 1) == 0;
    close(rx[0]);
    return completed(child) && ok && line(1, a->display);
}

static int controller(const char *cli, const char *db, const char *key)
{
    struct trust_ctx ctx = {0};
    if (trust_load(&ctx, key, 0)) return 0;
#ifndef FULL_HOST_TEST
    if (setgroups(0, NULL) || setgid(65534) || setuid(65534) ||
        prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)) {
        trust_clear(&ctx);
        return 0;
    }
#endif
    int ok = session(cli, db, &ctx);
    trust_clear(&ctx);
    return ok;
}

#ifdef FULL_HOST_TEST
int main(int argc, char **argv)
{
    signal(SIGPIPE, SIG_IGN);
    alarm(15);
    if (argc == 4 && controller(argv[1], argv[2], argv[3])) return 0;
    line(1, "DENY");
    return 1;
}
#else
static int prepare(void)
{
    if (mount("devtmpfs", "/dev", "devtmpfs", MS_NOSUID, NULL) ||
        mount("proc", "/proc", "proc", MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL) ||
        mount("tmpfs", "/state", "tmpfs", MS_NOSUID | MS_NODEV | MS_NOEXEC,
              "size=8m,mode=0700,uid=65534,gid=65534"))
        return 0;
    int fd = open("/dev/ttyS0", O_RDWR | O_NOCTTY);
    struct termios attrs;
    if (fd < 0 || tcgetattr(fd, &attrs)) return 0;
    cfmakeraw(&attrs);
    if (tcsetattr(fd, TCSANOW, &attrs)) return 0;
    for (int i = 0; i < 3; ++i) if (dup2(fd, i) < 0) return 0;
    if (fd > 2) close(fd);
    return 1;
}

int main(void)
{
    if (getpid() != 1) return 1;
    umask(0077);
    pid_t child = prepare() ? fork() : -1;
    if (!child) {
        signal(SIGPIPE, SIG_IGN);
        alarm(120);
        line(1, "");
        _exit(controller("/bin/paos", "/state/core.db", "/full.key") ? 0 : 1);
    }
    if (child < 0 || !completed(child)) line(1, "DENY");
    tcdrain(1);
    reboot(RB_POWER_OFF);
    for (;;) pause();
}
#endif
