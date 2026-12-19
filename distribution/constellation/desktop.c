/* A single volatile run belongs to this controller, never to the GUI.
 * 单次运行由后台控制器在内存中持有，关闭或替换面板不会重发请求。 */
#define _GNU_SOURCE
#include <stdio.h>
#include <string.h>
#include "node.h"

/* Reuse the canonical counter parser and verify the server's threshold.
 * 复用同一计数解析器，并核对服务器的阈值判断。 */
static int result(char line[128], char frame[128])
{
    char *last = strrchr(line, ' ');
    unsigned total, available;
    if (strncmp(line, "RESULT 1 ", 9) || !last || last <= line + 8)
        return -1;
    *last++ = '\0';
    memcpy(line, "SAMPLE", 6);
    if (node_sample(line, &total, &available) ||
        strcmp(last, available * 5u >= total ? "NORMAL" : "LOW"))
        return -1;
    int n = snprintf(frame, 128, "DONE 1 %u %u %s", total, available, last);
    return n > 0 && n < 128 ? 0 : -1;
}

#if defined(__linux__) && !defined(DESKTOP_PARSER_TEST)
#include <fcntl.h>
#include <linux/fb.h>
#include <linux/kd.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>

struct desktop {
    int uart, fb;
    size_t bytes;
    pid_t panel;
    int command, ack;
};

/* Only the two anonymous pipe ends and the screen survive exec above fd 2.
 * 面板只继承两端匿名管道和屏幕，不继承串口或键盘。 */
static void execute_panel(int input, int output, int fb)
{
    int files[] = {input, output, fb};
    int null = open("/dev/null", O_RDWR | O_CLOEXEC);
    if (null < 0 || setsid() < 0 || prctl(PR_SET_PDEATHSIG, SIGKILL, 0, 0, 0) || getppid() == 1)
        _exit(126);
    for (int i = 0; i < 3; ++i) {
        files[i] = fcntl(files[i], F_DUPFD_CLOEXEC, 6);
        if (files[i] < 0 || dup2(null, i) < 0)
            _exit(126);
    }
    for (int i = 0; i < 3; ++i)
        if (dup2(files[i], i + 3) < 0)
            _exit(126);
    if (close_range(6, ~0u, 0))
        _exit(126);
    char *const env[] = {NULL};
#ifdef DESKTOP_TEST
    execle("./panel", "panel", (char *)NULL, env);
#else
    execle("/bin/panel", "panel", (char *)NULL, env);
#endif
    _exit(127);
}

static int start(struct desktop *d)
{
    int command[2], ack[2];
    if (pipe2(command, O_CLOEXEC))
        return -1;
    if (pipe2(ack, O_CLOEXEC)) {
        close(command[0]);
        close(command[1]);
        return -1;
    }
    pid_t child = fork();
    if (!child)
        execute_panel(command[0], ack[1], d->fb);
    close(command[0]);
    close(ack[1]);
    if (child < 0) {
        close(command[1]);
        close(ack[0]);
        return -1;
    }
    d->panel = child;
    d->command = command[1];
    d->ack = ack[0];
    return 0;
}

static int paint(struct desktop *d, const char *frame)
{
    struct pollfd ack = {.fd = d->ack, .events = POLLIN};
    char reply[7], line[129];
    int n = snprintf(line, sizeof line, "%s\n", frame);
    if (n <= 0 || n >= (int)sizeof line || write(d->command, line, (size_t)n) != n ||
        poll(&ack, 1, 5000) != 1 || ack.revents != POLLIN ||
        read(d->ack, reply, sizeof reply) != 6 || memcmp(reply, "READY\n", 6))
        return -1;
    return 0;
}

/* EOF requests a clean exit. Reap before clearing so a dying GUI cannot redraw.
 * EOF 请求面板退出，先收割再清屏，避免旧进程重新绘制。 */
static int stop(struct desktop *d)
{
    if (!d->panel)
        return 0;
    pid_t child = d->panel;
    close(d->command);
    close(d->ack);
    d->panel = 0;
    int status;
    for (int i = 0; ; ++i) {
        pid_t done = waitpid(child, &status, WNOHANG);
        if (done == child)
            break;
        if (done < 0 || i == 300)
            return -1;
        if (i == 200)
            kill(child, SIGKILL);
        usleep(10000);
    }
    void *screen = mmap(NULL, d->bytes, PROT_WRITE, MAP_SHARED, d->fb, 0);
    if (screen == MAP_FAILED)
        return -1;
    memset(screen, 0, d->bytes);
    if (munmap(screen, d->bytes))
        return -1;
    return WIFEXITED(status) && !WEXITSTATUS(status) ? 0 : 1;
}

static int report(struct desktop *d, const char *event)
{
    return node_send(d->uart, "PANEL %ld %ld", (long)getpid(), (long)d->panel) ||
           node_send(d->uart, "%s", event);
}

/* Only the controller reads keyboard and serial input. A replacement panel
 * receives a snapshot; it cannot submit another run through its ACK pipe.
 * 键盘和串口归控制器所有。新面板只能接收快照，不能通过绘制回执发起任务。 */
static int session(struct desktop *d, int tty)
{
    enum { IDLE, BUSY, STORED } phase = IDLE;
    long long waiting_since = 0;
    char frame[128] = "IDLE";
    if (signal(SIGPIPE, SIG_IGN) == SIG_ERR || start(d) ||
        paint(d, frame) || report(d, "READY DESKTOP"))
        goto fail;
    for (;;) {
        struct pollfd fds[] = {
            {.fd = tty, .events = POLLIN},
            {.fd = d->uart, .events = POLLIN},
            {.fd = d->panel ? d->ack : -1, .events = POLLIN},
        };
        /* The deadline follows the request across panel exits and restarts.
         * 从派发起计时，界面退出和重启均不延长等待期限。 */
        int timeout = 60000;
        if (phase == BUSY) {
            long long now = node_ms();
            if (now < waiting_since || now - waiting_since >= timeout)
                goto fail;
            timeout -= (int)(now - waiting_since);
        }
        if (poll(fds, 3, timeout) <= 0)
            goto fail;
        if (fds[2].revents && stop(d) < 0)
            goto fail;
        if (fds[1].revents) {
            char line[128];
            if (phase != BUSY || fds[1].revents != POLLIN ||
                node_recv(d->uart, line, sizeof line) || result(line, frame))
                goto fail;
            /* Commit once before notifying a viewer. A broken pipe or bad
             * ACK retires only the viewer; R can still read this snapshot.
             * 先保存结果，再通知界面。管道或绘制回执异常只关闭界面，
             * 操作者仍可按 R 查看同一结果。 */
            phase = STORED;
            if (d->panel && paint(d, frame) && stop(d) < 0)
                goto fail;
            if (report(d, "STORED 1"))
                goto fail;
        }
        if (!fds[0].revents)
            continue;
        char key;
        if (fds[0].revents != POLLIN || read(tty, &key, 1) != 1)
            goto fail;
        if (key == 'q' || key == 'Q')
            return stop(d) || report(d, "BYE DESKTOP");
        if ((key == 's' || key == 'S') && phase == IDLE && d->panel) {
            if (paint(d, "BUSY 1")) {
                if (stop(d) < 0)
                    goto fail;
                continue;
            }
            strcpy(frame, "BUSY 1");
            phase = BUSY;
            waiting_since = node_ms();
            if (waiting_since < 0 || report(d, "REQUEST 1"))
                goto fail;
        } else if ((key == 'x' || key == 'X') && d->panel) {
            int rc = stop(d);
            if (rc < 0 || (!rc && phase == BUSY && report(d, "DETACHED 1")))
                goto fail;
        } else if ((key == 'r' || key == 'R') && !d->panel) {
            if (start(d) || paint(d, frame)) {
                if (stop(d) < 0)
                    goto fail;
                continue;
            }
            if (phase == STORED) {
                char event[144];
                snprintf(event, sizeof event, "RESTORED %s", frame + 5);
                if (report(d, event))
                    goto fail;
            }
        }
    }
fail:
    stop(d);
    return 1;
}

#ifndef DESKTOP_TEST
int main(void)
{
    int flags = O_RDWR | O_CLOEXEC | O_NOCTTY | O_NOFOLLOW;
    int tty = open("/dev/tty1", flags);
    int fb = open("/dev/fb0", flags);
    struct fb_fix_screeninfo info;
    struct fb_var_screeninfo mode;
    struct termios saved;
    if (tty < 0 || fb < 0 || (setsid() < 0 && getsid(0) != getpid()) ||
        ioctl(tty, TIOCSCTTY, 0) || tcgetattr(tty, &saved) ||
        ioctl(fb, FBIOGET_FSCREENINFO, &info) || ioctl(fb, FBIOGET_VSCREENINFO, &mode))
        return 1;
    uint64_t rows = (uint64_t)mode.yoffset + mode.yres;
    if (!mode.yres || !info.line_length || rows > info.smem_len / info.line_length ||
        rows * info.line_length > 64u * 1024 * 1024)
        return 1;
    /* Drop privileges before accepting any input or launching a child.
     * 打开指定设备后先降权，再处理输入和启动界面。 */
    struct desktop d = {.uart = node_open(), .fb = fb, .bytes = rows * info.line_length};
    struct termios raw = saved;
    cfmakeraw(&raw);
    if (d.uart < 0 || tcsetattr(tty, TCSAFLUSH, &raw))
        return 1;
    int rc = ioctl(tty, KDSETMODE, KD_GRAPHICS) || session(&d, tty);
    if (ioctl(tty, KDSETMODE, KD_TEXT))
        rc = 1;
    if (tcsetattr(tty, TCSAFLUSH, &saved))
        rc = 1;
    return rc;
}
#endif
#endif
