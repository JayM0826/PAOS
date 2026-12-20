/* Full guest for the isolated triad. Only the two fixed lab actions use Core.
 * 三规格隔离访客。仅向 Core 申请两个固定实验动作中的一个。 */
#define _GNU_SOURCE
#include <fcntl.h>
#include <grp.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/reboot.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>

typedef struct {
    const char *service, *send, *expect, *result, *display;
} Action;

static const Action delegate = {
    "delegate", "DELEGATE 1 30", "ACCEPT 1", "accepted", "FULL OFFLINE"
};
static const Action fetch = {
    "fetch", "FETCH 1", "RESULT 1 12 ON", "lux12.on", "FULL DONE 1 12 ON"
};

/* Bounded, exact LF records. A malformed input ends this session.
 * 定长上限、严格换行。无效输入结束本次会话。 */
static int receive(int fd, char *buf, size_t size) {
    for (size_t i = 0; i < size; ++i) {
        if (read(fd, buf + i, 1) != 1) return 0;
        if (buf[i] == '\n') {
            buf[i] = 0;
            return i > 0;
        }
        if (buf[i] < ' ' || buf[i] > '~') return 0;
    }
    return 0;
}

static int send_line(int fd, const char *msg) {
    size_t len = strlen(msg);
    return write(fd, msg, len) == (ssize_t)len && write(fd, "\n", 1) == 1;
}

static int call(int tx, int rx, const char *command, const char *answer) {
    char reply[128];
    return send_line(tx, command) && receive(rx, reply, sizeof reply) &&
        !strcmp(reply, answer);
}

static int authorize(int tx, int rx, const char *service) {
    const char *ok = "{\"ok\":{}}";
    char command[256], expected[128];
    const char *setup[] = {
        "{\"op\":\"register\",\"id\":\"%s\",\"device\":\"edge\",\"capability\":\"light.%s\"}",
        "{\"op\":\"start_service\",\"id\":\"%s\"}",
        "{\"op\":\"grant\",\"id\":\"permit\",\"actor\":\"operator\",\"service\":\"%s\",\"task\":\"lighting\"}",
        "{\"op\":\"submit\",\"id\":\"lighting\",\"actor\":\"operator\",\"priority\":1,"
        "\"steps\":[{\"service\":\"%s\",\"grant\":\"permit\"}]}"
    };
    if (!call(tx, rx, "{\"op\":\"enroll\",\"id\":\"operator\",\"kind\":\"user\"}", ok) ||
        !call(tx, rx, "{\"op\":\"enroll\",\"id\":\"edge\",\"kind\":\"device\"}", ok))
        return 0;
    /* Only immutable local names enter the private pipe. / 管道中只插入本地常量。 */
    for (size_t i = 0; i < sizeof setup / sizeof setup[0]; ++i) {
        int n = snprintf(command, sizeof command, setup[i], service, service);
        if (n <= 0 || n >= (int)sizeof command || !call(tx, rx, command, ok)) return 0;
    }
    snprintf(expected, sizeof expected, "{\"ok\":{\"index\":0,\"service\":\"%s\"}}", service);
    return call(tx, rx, "{\"op\":\"claim\",\"id\":\"lighting\"}", expected) &&
        call(tx, rx, "{\"op\":\"check\",\"id\":\"lighting\",\"index\":0}", ok);
}

static int execute(int tx, int rx, const Action *a) {
    char frame[32], command[128], expected[128];
    if (!authorize(tx, rx, a->service)) return 0;
    if (!send_line(1, a->send) || !receive(0, frame, sizeof frame) ||
        strcmp(frame, a->expect)) {
        /* Uncertain delivery. Never re-dispatch. / 送达未决，禁止自动重派。 */
        call(tx, rx, "{\"op\":\"interrupt\",\"id\":\"lighting\",\"index\":0}", "{\"ok\":{}}");
        return 0;
    }
    snprintf(command, sizeof command,
             "{\"op\":\"finish\",\"id\":\"lighting\",\"index\":0,\"result\":\"%s\"}", a->result);
    snprintf(expected, sizeof expected,
             "{\"ok\":{\"next\":1,\"result\":\"%s\",\"state\":\"DONE\"}}", a->result);
    return call(tx, rx, command, "{\"ok\":{}}") &&
        call(tx, rx, "{\"op\":\"inspect\",\"id\":\"lighting\"}", expected);
}

static int complete(pid_t child) {
    int status;
    return waitpid(child, &status, 0) == child && WIFEXITED(status) && !WEXITSTATUS(status);
}

static int session(const char *cli, const char *db) {
    char request[32];
    const Action *action;
    if (!send_line(1, "FULL READY") || !receive(0, request, sizeof request)) return 0;
    if (!strcmp(request, "START")) action = &delegate;
    else if (!strcmp(request, "RESUME")) action = &fetch;
    else return 0;

    int tx[2], rx[2];
    if (pipe2(tx, O_CLOEXEC) || pipe2(rx, O_CLOEXEC)) return 0;
    pid_t child = fork();
    if (child < 0) return 0;
    if (child == 0) {
        if (dup2(tx[0], 0) < 0 || dup2(rx[1], 1) < 0) _exit(1);
        /* Public test namespace. / 公开实验域标记。 */
        execle(cli, "paos", "system-init", db,
               "7575757575757575757575757575757575757575757575757575757575757575",
               (char *)NULL, (char *const[]){NULL});
        _exit(1);
    }
    close(tx[0]);
    close(rx[1]);
    int ok = execute(tx[1], rx[0], action);
    close(tx[1]);
    char extra;
    ok = ok && read(rx[0], &extra, 1) == 0;
    close(rx[0]);
    return complete(child) && ok && send_line(1, action->display);
}

#ifdef FULL_HOST_TEST
int main(int argc, char **argv) {
    signal(SIGPIPE, SIG_IGN);
    alarm(15);
    if (argc == 3 && session(argv[1], argv[2])) return 0;
    send_line(1, "DENY");
    return 1;
}
#else
static int prepare(void) {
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

int main(void) {
    if (getpid() != 1) return 1;
    umask(0077);
    pid_t child = prepare() ? fork() : -1;
    if (!child) {
        if (setgroups(0, NULL) || setgid(65534) || setuid(65534) ||
            prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)) _exit(1);
        signal(SIGPIPE, SIG_IGN);
        alarm(120);
        send_line(1, "");
        _exit(session("/bin/paos", "/state/core.db") ? 0 : 1);
    }
    if (child < 0 || !complete(child)) send_line(1, "DENY");
    tcdrain(1);
    reboot(RB_POWER_OFF);
    for (;;) pause();
}
#endif
