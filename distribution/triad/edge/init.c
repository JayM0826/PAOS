/* Single delegated lamp task, isolated lab UART only.
 * 隔离实验串口仅接受一次照明委托。 */
#define _GNU_SOURCE
#include <stdbool.h>
#include <sys/mount.h>
#include "../../constellation/node.h"

#ifndef EDGE_HOST_TEST
static int setup(void)
{
    if (mount("devtmpfs", "/dev", "devtmpfs", MS_NOSUID | MS_NOEXEC, NULL))
        return -1;
    int fd = open("/dev/ttyAMA0", O_RDWR | O_NOCTTY | O_NOFOLLOW);
    struct termios t;
    if (fd < 0) return -1;
    if (tcgetattr(fd, &t)) goto failed;
    cfmakeraw(&t);
    t.c_cflag |= CLOCAL | CREAD;
    t.c_cflag &= ~CRTSCTS;
    if (cfsetspeed(&t, B115200) || tcsetattr(fd, TCSAFLUSH, &t) ||
        setgroups(0, NULL) || setgid(1101) || setuid(1101) ||
        getuid() != 1101 || geteuid() != 1101 || getgid() != 1101 || getegid() != 1101 ||
        prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)) goto failed;
    return fd;
failed:
    close(fd);
    return -1;
}
#endif

enum phase { IDLE, SAMPLING, WAIT_ACK, STORED, EXPIRED };
struct task {
    enum phase phase;
    unsigned lux;
};

/* Keep the action and the receipt distinct. An ACK must follow our own SET.
 * 发出命令与确认执行相互独立。仅在发出 SET 后接受对应 ACK。 */
static const char *step(struct task *task, const char *line)
{
    if (task->phase == IDLE && !strcmp(line, "DELEGATE 1 30")) {
        task->phase = SAMPLING;
        return "ACCEPT 1\nPOLL 1";
    }
    if (task->phase == SAMPLING && !strncmp(line, "LUX 1 ", 6)) {
        const char *value = line + 6;
        unsigned lux;
        if (node_uint(&value, &lux) || *value || lux > 65535) return "DENY";
        if (lux >= 30) {
            task->phase = EXPIRED;
            return "DENY";
        }
        task->lux = lux;
        task->phase = WAIT_ACK;
        return "SET 1 ON";
    }
    if (task->phase == WAIT_ACK && !strcmp(line, "ACK 1 ON")) {
        task->phase = STORED;
        return "STORED 1";
    }
    if (task->phase == STORED && !strcmp(line, "FETCH 1")) {
        static char receipt[32];
        snprintf(receipt, sizeof receipt, "RESULT 1 %u ON", task->lux);
        return receipt;
    }
    return "DENY";
}

static void serve(int input, int output)
{
    struct task task = { .phase = IDLE };
    long long start = node_ms();
    if (start < 0 || start > LLONG_MAX - 840000 ||
        dprintf(output, "EDGE READY\n") != 11) return;
    /* A damaged line cannot introduce another command before LF.
     * 一帧损坏后，直到换行前都不得解析成其他命令。 */
    for (unsigned frame = 0; frame < 32; ++frame) {
        char line[64];
        size_t used = 0;
        bool bad = false;
        /* Full can still be booting. / Full 可能仍在启动。 */
        long long now = node_ms();
        if (now < start || now >= start + 600000) return;
        int window = task.phase == IDLE || task.phase == STORED ? 240000 : 60000;
        long long deadline = now + window;
        if (deadline > start + 600000) deadline = start + 600000;
        for (unsigned bytes = 0; ; ++bytes) {
            char c;
            now = node_ms();
            if (now < start || now >= deadline ||
                node_byte(input, &c, (int)(deadline - now))) return;
            now = node_ms();
            if (now < start || now >= deadline) return;
            if (c == '\n') break;
            if (bytes == 1023) {
                dprintf(output, "DENY\n");
                return;
            }
            if (c < ' ' || c > '~' || used >= sizeof line - 1) bad = true;
            if (!bad) line[used++] = c;
        }
        line[used] = 0;
        const char *reply = bad ? "DENY" : step(&task, line);
        if (dprintf(output, "%s\n", reply) != (int)strlen(reply) + 1) return;
    }
}

int main(void)
{
#ifdef EDGE_HOST_TEST
    serve(STDIN_FILENO, STDOUT_FILENO);
    return 0;
#else
    if (getpid() != 1) return 1;
    int fd = setup();
    if (fd >= 0) {
        serve(fd, fd);
        close(fd);
    }
    /* Never exit PID 1 or replay a task on failure. / 失败时不退出 PID 1，不重发任务。 */
    for (;;) pause();
#endif
}
