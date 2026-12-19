#define _GNU_SOURCE
#include "live.h"
#include "session.h"
#include <limits.h>
#ifdef __linux__
#include <poll.h>
#include <signal.h>
#include <sys/ioctl.h>
#include <sys/prctl.h>
#include <termios.h>
#ifdef PAOS_GUI
#include <errno.h>
#include <linux/kd.h>
#include <sys/wait.h>
#include <time.h>
#endif
#endif
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

/* One operator session, discarded on exit. / 仅保存在内存中的单次访客会话。 */
struct sample {
    struct live_view view;
    unsigned cpus;
    int init_present;
};

static int collect(enum page page, struct sample *out);
static int model_available(void);

#ifdef PAOS_SESSION
/* The daemon checks its own credentials, executable and remaining budget.
 * 后台服务自行核验身份、程序和本次开机的剩余额度。 */
enum decision pc_query(char key, int present, int fd)
{
    (void)present;
    (void)fd;
    if ((key != 'a' && key != 'y' && key != 'n') ||
        send(SESSION_REQUEST, &key, 1, MSG_NOSIGNAL) != 1)
        return DENIED;
    int answer = session_byte(SESSION_REQUEST, 7000);
    if (answer < 0) {
        shutdown(SESSION_REQUEST, SHUT_RDWR); /* Reject late replies. / 拒绝迟到的应答。 */
        return DENIED;
    }
    if ((key == 'a' && answer == SUGGEST_MEMORY) ||
        (key == 'y' && answer == READ_MEMORY) || (key == 'n' && answer == CANCELLED))
        return (enum decision)answer;
    return DENIED;
}
#endif

static int memory(FILE *file, struct live_view *v)
{
    char line[256];
    int total = 0, available = 0;
    while (fgets(line, sizeof line, file)) {
        int end = 0;
        if (sscanf(line, "MemTotal: %llu kB%n", &v->total_kib, &end) == 1 && end)
            total++;
        end = 0;
        if (sscanf(line, "MemAvailable: %llu kB%n", &v->available_kib, &end) == 1 && end)
            available++;
    }
    return !ferror(file) && total == 1 && available == 1 &&
           v->total_kib && v->available_kib <= v->total_kib;
}

static void details(FILE *out, enum page page, const struct sample *s)
{
    const struct live_view *v = &s->view;
    if (page == SYSTEM && !v->system_valid) {
        fputs("System status unavailable. Press R to retry.\r\n", out);
        return;
    }
    fprintf(out, "Guest /proc snapshot at uptime %llu ms\r\n", v->uptime_ms);
    if (page == DEVICE || page == RESULT) {
        fprintf(out, "Sample %llu   Online CPUs %u\r\n"
                "Memory (KiB)   total %llu   available %llu   used %llu\r\n",
                v->sample_id, s->cpus, v->total_kib, v->available_kib,
                v->total_kib - v->available_kib);
    } else if (page == TASKS) {
        fprintf(out, "Visible processes %u   Console PID %u\r\n", v->tasks, v->pid);
    } else if (page == SERVICES) {
        fprintf(out, "PID 1 %s   Operator console running (PID %u)\r\n"
                "Local command /bin/paos %s\r\n",
                s->init_present ? "visible" : "unavailable", v->pid,
                v->model_present ? "executable" : "missing or not executable");
    } else if (page == SYSTEM) {
        fprintf(out, "Non-loopback interfaces %u   Block device mounts %u\r\n"
                "Swap entries %u   RAM state volume size (KiB) %llu\r\n",
                v->interfaces, v->mounts, v->swaps, v->state_kib);
    }
}

/* Only wait briefly between escape bytes. Timeout ends the sequence without
 * setting stream EOF. / 序列字节间超时后恢复普通按键读取，不关闭输入流。 */
static int next_byte(FILE *input, int *left, int continuation)
{
    /* A saved queue length cannot consume a key typed after the frame.
     * 清理旧输入时只读队列快照中的字节。 */
    if (left) {
        if (!*left)
            return EOF;
        --*left;
    } else if (continuation) {
#ifdef __linux__
        struct pollfd fd = { .fd = fileno(input), .events = POLLIN };
        if (poll(&fd, 1, 150) <= 0)
            return EOF;
#endif
    }
    return fgetc(input);
}

/* Consume terminal keys before case folding or dispatch. Never buffer payloads.
 * 在大小写转换和按键分发前跳过终端序列，不缓存内容。 */
static int read_key(FILE *input, int *left)
{
    for (;;) {
        int c = next_byte(input, left, 0);
        /* A new ESC restarts an incomplete keyboard sequence. */
        if (c == 0x1b) {
            do {
                c = next_byte(input, left, 1);
            } while (c == 0x1b);
            if (c == ']' || c == 'P' || c == '^' || c == '_' || c == 'X') {
                int osc = c == ']', previous = 0;
                while ((c = next_byte(input, left, 1)) != EOF) {
                    if ((osc && c == '\a') || (previous == 0x1b && c == '\\') || c == 0x9c)
                        break;
                    previous = c;
                }
                continue;
            }
            if (c != '[' && c != 'O') {
                while (c >= 0x20 && c <= 0x2f)
                    c = next_byte(input, left, 1);
                continue;
            }
        } else if (c != 0x9b && c != 0x8f) {
            return c;
        }

        /* CSI, SS3 and Linux console F1–F5 (ESC [ [ A through E). */
        int csi = c == '[' || c == 0x9b;
        c = next_byte(input, left, 1);
        if (csi && c == '[')
            c = next_byte(input, left, 1);
        while (c != EOF && c != 0x1b && (c < 0x40 || c > 0x7e))
            c = next_byte(input, left, 1);
        if (c == 0x1b) {
            if (ungetc(c, input) == EOF)
                return EOF;
            if (left)
                ++*left;
        }
    }
}

#if defined(PAOS_QUERY) && defined(__linux__)
/* After a real frame, retain only a standalone shutdown key. Never scan raw
 * bytes for Q: escape sequences may contain it. No terminal input is stored.
 * 显示完成后仅保留独立关机键。转义序列里的 Q 不是关机请求。 */
static int queued_action(FILE *input, int drawn)
{
    int fd = fileno(input), left;
    if ((!drawn && tcdrain(fd)) || ioctl(fd, FIONREAD, &left) || left < 0)
        return EOF;
    if (!left)
        return 0;
    while (left) {
        int key = read_key(input, &left);
        if (key == 'q' || key == 'Q')
            return 'q';
        if (feof(input) || ferror(input))
            return EOF;
    }
    return 'n';
}
#endif

#ifdef PAOS_GUI
/* A bad mapping can raise SIGBUS. Only the short-lived child touches pixels.
 * 帧缓冲失效可能触发 SIGBUS。仅在短生命周期子进程中绘制。 */
static int render(int fb, enum page page, const struct live_view *v, int zh)
{
#ifdef __linux__
    pid_t owner = getpid();
    pid_t child = fork();
    if (child < 0)
        return 0;
    if (!child) {
        /* A delayed frame must not overwrite the next UI after a crash.
         * 前端崩溃后不允许旧绘制进程覆盖下一代界面。 */
        if (prctl(PR_SET_PDEATHSIG, SIGKILL) || getppid() != owner)
            _exit(1);
#ifdef PAOS_SESSION
        close(SESSION_REQUEST);
        close(SESSION_EXIT);
#endif
        _exit(pc_draw(fb, page, v, zh) == 0 ? 0 : 1);
    }
    int status;
    const struct timespec tick = {0, 10000000};
    for (int i = 0; i < 300; ++i) {
        pid_t done = waitpid(child, &status, WNOHANG);
        if (done == child)
            return WIFEXITED(status) && !WEXITSTATUS(status);
        if (done < 0 && errno != EINTR)
            return 0;
        nanosleep(&tick, NULL);
    }
    kill(child, SIGKILL);
    /* A blocked driver must not make console recovery wait indefinitely. */
    for (int i = 0; i < 20; ++i) {
        if (waitpid(child, &status, WNOHANG) == child)
            break;
        nanosleep(&tick, NULL);
    }
    return 0;
#else
    return pc_draw(fb, page, v, zh) == 0;
#endif
}
#endif

static int text_mode(FILE *input, int *fb)
{
#if defined(PAOS_GUI) && defined(__linux__) && !defined(GUEST_FIXTURE)
    if (*fb >= 0 && ioctl(fileno(input), KDSETMODE, KD_TEXT))
        return 0;
#else
    (void)input;
#endif
    *fb = -1;
    return 1;
}

static int session(FILE *input, FILE *out, FILE *log, int fb)
{
    static const char *const names[] = {
        "HOME", "DEVICE", "TASKS", "SERVICES", "CONFIRM", "RESULT", "SYSTEM"
    };
    struct sample device = {0}, other = {0};
    enum page page = HOME;
    int failed = 0, stale = 0, zh = 0;
#ifdef PAOS_QUERY
    unsigned long long reads = 0;
#ifdef __linux__
    int tty_input = isatty(fileno(input)), query_frame = 0, held_a = 0;
#ifndef GUEST_FIXTURE
    if (!tty_input)
        return 1;
#endif
#endif
#endif
#ifdef __linux__
    /* Keep all unread bytes visible to poll. / 避免预读隐藏待处理字节。 */
    if (setvbuf(input, NULL, _IONBF, 0))
        return 1;
#endif
    fputs("PC READY\n", log);
    for (;;) {
        const struct sample *s = page == DEVICE || page == RESULT ? &device : &other;
        struct live_view frame = s->view;
        frame.cpus = s->cpus;
        frame.init_present = s->init_present;
        if (page == HOME || page == SYSTEM)
            frame.model_present = model_available();
        const struct live_view *v = &frame;
        int drawn = 0;
#ifdef PAOS_GUI
        if (fb >= 0 && !failed)
            drawn = render(fb, page, v, zh);
#endif
        if (!drawn) {
            if (!text_mode(input, &fb))
                return 1;
            fprintf(out, "\033[2J\033[HPAOS Live | %s | read-only | RAM only | ASCII until restart\r\n",
                    names[page]);
            if (failed)
                fputs("Unavailable or stale. Press R to retry or 0 for home.\r\n", out);
            else if (v->denied)
                fputs("Request denied. Use 1 for manual inspection.\r\n", out);
            else if (page == CONFIRM)
                fputs("Show memory usage once? Confirm within 60 s of pressing A.\r\n"
                      "A uses one of 8 launches per session. Cancelling still counts.\r\n"
                      "Y Confirm one local read   N Cancel   Q Power off\r\n", out);
            else if (page != HOME)
                details(out, page, s);
            else
                fputs("Local guest. X restarts the UI. The launch budget lasts until power off.\r\n", out);
            if (page != CONFIRM) {
                fputs("0 Home  1 Device  2 Tasks  3 Services  4 System  X Restart UI  Q Power off\r\n", out);
                if (page != HOME)
                    fputs("R Refresh\r\n", out);
#ifdef PAOS_QUERY
                fputs("A Ask about memory usage   /   8 per session. Cancellations count.\r\n", out);
#endif
            }
            if (fflush(out) || ferror(out))
                return 1;
        }
        int key = 0;
#if defined(PAOS_QUERY) && defined(__linux__)
        /* Publish the page marker only after draining the rendered prompt.
         * Neither a held key nor a queued answer establishes fresh consent.
         * 仅在画面就绪且已处理旧输入后报告页面。连发与预输入不能确认。 */
        if (tty_input && query_frame) {
            int queued = queued_action(input, drawn);
            if (queued == EOF)
                return 1;
            if (queued == 'q' || page == CONFIRM)
                key = queued;
        }
#endif
        fprintf(log, "PC %s\n", drawn ? "GUI" : "TEXT");
        if (failed)
            fputs("PC STALE\n", log);
        else if (page == DEVICE || page == RESULT)
            fprintf(log, "PC %s id=%llu ms=%llu total=%llu available=%llu\n",
                    names[page], v->sample_id, v->uptime_ms,
                    v->total_kib, v->available_kib);
        else if (drawn && page == TASKS)
            fprintf(log, "PC TASKS ms=%llu pid=%u count=%u\n",
                    v->uptime_ms, v->pid, v->tasks);
        else if (drawn && page == SERVICES)
            fprintf(log, "PC SERVICES ms=%llu pid=%u init=%d model=%d\n",
                    v->uptime_ms, v->pid, v->init_present, v->model_present);
        else if (page == SYSTEM && v->system_valid)
            fprintf(log, "PC SYSTEM ms=%llu interfaces=%u mounts=%u swaps=%u state_kib=%llu\n",
                    v->uptime_ms, v->interfaces, v->mounts, v->swaps, v->state_kib);
        else if (page == SYSTEM)
            fputs("PC SYSTEM unavailable\n", log);
        else
            fprintf(log, "PC %s\n", names[page]);
        if (fflush(log) || ferror(log))
            return 1;

        while (!key) {
            key = read_key(input, NULL);
            if (key == EOF)
                return 1;
            if (key >= 'A' && key <= 'Z')
                key += 'a' - 'A';
            if (!key || !strchr("01234rlth?xq"
#ifdef PAOS_QUERY
                                 "ayn"
#endif
                                 , key)) {
                key = 0;
                continue;
            }
#if defined(PAOS_QUERY) && defined(__linux__)
            /* A TTY supplies bytes, not key-up events. Re-arm only on a
             * different operator action. / 必须收到不同的操作才能再次派发。 */
            if (tty_input && key == 'a' && held_a)
                key = page == CONFIRM ? 'n' : 0;
            else
                held_a = key == 'a';
#endif
        }

#if defined(PAOS_QUERY) && defined(__linux__)
        query_frame = page == CONFIRM || key == 'a';
#endif
        if (key == 'l' || key == 't') {
            if (key == 'l')
                zh = !zh;
            else if (!text_mode(input, &fb))
                return 1;
#if defined(PAOS_QUERY) && defined(__linux__)
            if (tty_input && page == CONFIRM)
                key = 'n';
#endif
            if (key != 'n')
                continue;
        }
#ifdef PAOS_QUERY
        /* Leaving the prompt consumes the pending choice. / 离开确认页即取消。 */
        if (page == CONFIRM && key != 'y') {
            pc_query('n', model_available(), fileno(log));
            fputs("PC CANCEL\n", log);
            if (fflush(log))
                return 1;
        }
#endif
        if (key == 'q') {
            fputs("PC STOP\n", log);
#ifdef PAOS_SESSION
            return fflush(log) || ferror(log) ? 1 : SESSION_OFF;
#else
            return fflush(log) || ferror(log);
#endif
        }
        if (key == 'x') {
            fputs("PC RESTART\n", log);
            return fflush(log) || ferror(log) ? 1 : SESSION_RESTART;
        }
        failed = 0;
        other = (struct sample){0};
        switch (key) {
        case '1': page = DEVICE; break;
        case '2': page = TASKS; break;
        case '3': page = SERVICES; break;
        case '4': page = SYSTEM; break;
        case 'r':
            if (page == CONFIRM)
                page = HOME;
            if (page == RESULT)
                page = DEVICE;
            break;
#ifdef PAOS_QUERY
        case 'a':
            if (pc_query('a', model_available(), fileno(log)) == SUGGEST_MEMORY) {
                if (!stale)
                    other = device;
                other.view.model_present = model_available();
                page = CONFIRM;
                fputs("PC SUGGEST\n", log);
            } else {
                other.view.denied = 1;
                page = HOME;
                fputs("PC DENIED\n", log);
            }
            break;
        case 'y':
            page = page == CONFIRM &&
                   pc_query('y', model_available(), fileno(log)) == READ_MEMORY
                   ? RESULT : HOME;
            if (page == HOME) {
                other.view.denied = 1;
                fputs("PC DENIED\n", log);
            }
            break;
#endif
        default: page = HOME;
        }
        if (page == SYSTEM) {
            /* R replaces the entire view, even on failure. L/T only redraw it.
             * 刷新失败也清除旧数据。语言和显示切换只重绘当前快照。 */
            if (!collect(page, &other) || other.view.system_valid != 1)
                other = (struct sample){0};
        } else if (page == TASKS || page == SERVICES) {
            failed = !collect(page, &other);
        } else if (page == RESULT || (page == DEVICE &&
                   (key == 'r' || !device.view.sample_id))) {
            /* Publish a complete sample atomically. / 仅在完整采样后替换快照。 */
            struct sample next = {0};
#ifdef PAOS_QUERY
            fprintf(log, "PC READ count=%llu source=/proc/meminfo\n", ++reads);
            if (fflush(log) || ferror(log))
                return 1;
#endif
            if (!collect(DEVICE, &next) || device.view.sample_id == ULLONG_MAX ||
                (device.view.sample_id &&
                 (next.view.uptime_ms <= device.view.uptime_ms ||
                  next.view.total_kib != device.view.total_kib))) {
                failed = stale = 1;
                page = DEVICE;
            } else {
                stale = 0;
                next.view.sample_id = device.view.sample_id + 1;
                device = next;
            }
        } else if (page == DEVICE) {
            failed = stale;
        }
    }
}

#ifndef GUEST_FIXTURE
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <sys/stat.h>
#include "system_status.h"

static int model_available(void)
{
    struct stat st;
    return !stat("/bin/paos", &st) && S_ISREG(st.st_mode) && !access("/bin/paos", X_OK);
}

static int processes(unsigned *count)
{
    DIR *dir = opendir("/proc");
    if (!dir)
        return 0;
    errno = 0;
    struct dirent *entry;
    while ((entry = readdir(dir))) {
        if (entry->d_name[0] >= '0' && entry->d_name[0] <= '9')
            ++*count;
    }
    int ok = !errno && *count;
    closedir(dir);
    return ok;
}

static int collect(enum page page, struct sample *out)
{
    struct live_view *v = &out->view;
    FILE *file = fopen("/proc/uptime", "r");
    if (!file)
        return 0;
    unsigned long long seconds, hundredths;
    int ok = fscanf(file, "%llu.%2llu", &seconds, &hundredths) == 2;
    fclose(file);
    if (!ok)
        return 0;
    v->uptime_ms = seconds * 1000 + hundredths * 10;
    if (page == SYSTEM)
        return pc_status(v);
    v->pid = getpid();
    v->model_present = model_available();
    if (page == TASKS)
        return processes(&v->tasks);
    if (page == SERVICES) {
        out->init_present = !access("/proc/1", F_OK);
        return 1;
    }
    file = fopen("/proc/stat", "r");
    if (!file)
        return 0;
    char line[512];
    while (fgets(line, sizeof line, file))
        if (!strncmp(line, "cpu", 3) && line[3] >= '0' && line[3] <= '9')
            ++out->cpus;
    ok = !ferror(file) && out->cpus;
    fclose(file);
    if (!ok || !(file = fopen("/proc/meminfo", "r")))
        return 0;
    ok = memory(file, v);
    fclose(file);
    return ok;
}

static int terminal(int tty, int serial, int fb)
{
    struct termios saved;
    if (tcgetattr(tty, &saved))
        return 1;
    struct termios raw = saved;
    cfmakeraw(&raw);
    raw.c_cc[VMIN] = 1;
    raw.c_cc[VTIME] = 0;
    FILE *input = fdopen(tty, "r");
    FILE *out = fdopen(dup(tty), "w");
    FILE *log = fdopen(serial, "w");
    if (!input || !out || !log || tcsetattr(tty, TCSAFLUSH, &raw))
        return 1;
#ifdef PAOS_GUI
    if (fb >= 0 && ioctl(tty, KDSETMODE, KD_GRAPHICS))
        fb = -1;
#endif
    int rc = session(input, out, log, fb);
    if (!text_mode(input, &fb))
        rc = 1;
    if (tcsetattr(tty, TCSAFLUSH, &saved))
        rc = 1;
    fclose(log);
    fclose(out);
    fclose(input);
    return rc;
}

/* The local VT works independently of serial diagnostics.
 * 串口仅用于诊断，本地虚拟终端可独立工作。 */
static int open_log(int flags)
{
    struct stat st;
    if (!lstat("/dev/ttyS0", &st) && S_ISCHR(st.st_mode)) {
        int fd = open("/dev/ttyS0", O_WRONLY | flags);
        if (fd >= 0) {
            /* Some absent UARTs can open but reject the first write.
             * 部分串口占位节点可打开但首次写入失败。 */
            if (write(fd, "\n", 1) == 1)
                return fd;
            close(fd);
        }
    }
    return open("/dev/null", O_WRONLY | flags);
}

int main(void)
{
    const int flags = O_NOCTTY | O_CLOEXEC | O_NOFOLLOW;
#ifdef PAOS_SESSION
    pid_t supervisor = getppid();
    if (supervisor <= 1 || fcntl(SESSION_REQUEST, F_SETFD, FD_CLOEXEC) ||
        fcntl(SESSION_EXIT, F_SETFD, FD_CLOEXEC))
        return 1;
#endif
    int tty = open("/dev/tty1", O_RDWR | flags);
    int serial = open_log(flags);
    int fb = -1;
#ifdef PAOS_GUI
    /* KDSETMODE requires the operator's controlling VT after dropping root.
     * 降权后仍需控制终端才能切换图形与文本模式。 */
    if (tty >= 0 && (setsid() >= 0 || getsid(0) == getpid()) &&
        !ioctl(tty, TIOCSCTTY, 0)) {
        /* A terminated renderer may have left the VT in graphics mode.
         * 异常退出后先恢复文本终端，不依赖前一个进程清理。 */
        if (getenv("PAOS_UI_TEXT")) {
            if (ioctl(tty, KDSETMODE, KD_TEXT))
                return 1;
        } else {
            fb = open("/dev/fb0", O_RDWR | flags);
        }
    }
#endif
    if (tty < 0 || serial < 0 || setgroups(0, NULL) ||
        setresgid(1101, 1101, 1101) || setresuid(1101, 1101, 1101) ||
        prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0))
        return 1;
#ifdef PAOS_SESSION
    if (prctl(PR_SET_PDEATHSIG, SIGKILL) || getppid() != supervisor)
        return 1;
    int result = terminal(tty, serial, fb);
    if (result != SESSION_OFF && result != SESSION_RESTART)
        return 1;
    /* Pair the exit status with a fresh, one-use notification to the launcher.
     * 本代界面必须同时提交退出码和一次性通知。 */
    char cause = result == SESSION_RESTART ? 'x' : 'q';
    if (write(SESSION_EXIT, &cause, 1) != 1)
        return 1;
    return result;
#else
    return terminal(tty, serial, fb);
#endif
}
#endif
