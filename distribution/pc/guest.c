#define _GNU_SOURCE
#include "live.h"
#include <limits.h>
#ifdef __linux__
#include <poll.h>
#endif
#include <stdio.h>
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
                "Optional /bin/paos %s\r\n",
                s->init_present ? "visible" : "unavailable", v->pid,
                v->model_present ? "executable" : "unavailable");
    }
}

/* Only wait briefly between escape bytes. Timeout ends the sequence without
 * setting stream EOF. / 序列字节间超时后恢复普通按键读取，不关闭输入流。 */
static int continuation(FILE *input)
{
#ifdef __linux__
    struct pollfd fd = { .fd = fileno(input), .events = POLLIN };
    if (poll(&fd, 1, 150) <= 0)
        return EOF;
#endif
    return fgetc(input);
}

/* Consume terminal keys before case folding or dispatch. Never buffer payloads.
 * 在大小写转换和按键分发前跳过终端序列，不缓存内容。 */
static int read_key(FILE *input)
{
    for (;;) {
        int c = fgetc(input);
        /* A new ESC restarts an incomplete keyboard sequence. */
        if (c == 0x1b) {
            do {
                c = continuation(input);
            } while (c == 0x1b);
            if (c == ']' || c == 'P' || c == '^' || c == '_' || c == 'X') {
                int osc = c == ']', previous = 0;
                while ((c = continuation(input)) != EOF) {
                    if ((osc && c == '\a') || (previous == 0x1b && c == '\\') || c == 0x9c)
                        break;
                    previous = c;
                }
                continue;
            }
            if (c != '[' && c != 'O') {
                while (c >= 0x20 && c <= 0x2f)
                    c = continuation(input);
                continue;
            }
        } else if (c != 0x9b && c != 0x8f) {
            return c;
        }

        /* CSI, SS3 and Linux console F1–F5 (ESC [ [ A through E). */
        int csi = c == '[' || c == 0x9b;
        c = continuation(input);
        if (csi && c == '[')
            c = continuation(input);
        while (c != EOF && c != 0x1b && (c < 0x40 || c > 0x7e))
            c = continuation(input);
        if (c == 0x1b)
            ungetc(c, input);
    }
}

static int session(FILE *input, FILE *out, FILE *log, int fb)
{
    static const char *const names[] = {
        "HOME", "DEVICE", "TASKS", "SERVICES", "CONFIRM", "RESULT"
    };
    struct sample device = {0}, other = {0};
    enum page page = HOME;
    int failed = 0, stale = 0, zh = 0;
    (void)fb;
#ifdef __linux__
    /* Keep all unread bytes visible to poll. / 避免预读隐藏待处理字节。 */
    if (setvbuf(input, NULL, _IONBF, 0))
        return 1;
#endif
    fputs("PC READY\n", log);
    for (;;) {
        const struct sample *s = page == DEVICE || page == RESULT ? &device : &other;
        const struct live_view *v = &s->view;
        int drawn = 0;
#ifdef PAOS_GUI
        if (fb >= 0 && !failed) {
            drawn = pc_draw(fb, page, v, zh) == 0;
            if (!drawn)
                fb = -1;
        }
#endif
        if (!drawn) {
            fprintf(out, "\033[2J\033[HPAOS Live | %s | read-only | RAM only | %s\r\n",
                    names[page], zh ? "ZH (ASCII fallback)" : "EN");
            if (failed)
                fputs("Unavailable or stale. Press R to retry or 0 for home.\r\n", out);
            else if (page == CONFIRM)
                fputs("Show memory usage once? Y confirm   N cancel\r\n", out);
            else if (page != HOME)
                details(out, page, s);
            else
                fputs("Local guest. Session resets on restart.\r\n", out);
            fputs("0 Home  1 Device  2 Tasks  3 Services  R Refresh  L Language\r\n"
                  "T Text  H Help/Home  Q Shut down\r\n", out);
#ifdef PAOS_QUERY
            fputs("A Ask about memory\r\n", out);
#endif
            if (fflush(out) || ferror(out))
                return 1;
        }
        fprintf(log, "PC %s\n", drawn ? "GUI" : "TEXT");
        if (failed)
            fputs("PC STALE\n", log);
        else if (page == DEVICE || page == RESULT)
            fprintf(log, "PC %s id=%llu ms=%llu total=%llu available=%llu\n",
                    names[page], v->sample_id, v->uptime_ms,
                    v->total_kib, v->available_kib);
        else
            fprintf(log, "PC %s\n", names[page]);
        if (fflush(log) || ferror(log))
            return 1;

        int key;
        do {
            key = read_key(input);
            if (key == EOF)
                return 1;
            if (key >= 'A' && key <= 'Z')
                key += 'a' - 'A';
        } while (!key || !strchr("0123rlth?q"
#ifdef PAOS_QUERY
                                 "ayn"
#endif
                                 , key));

        if (key == 'l') {
            zh = !zh;
            continue;
        }
        if (key == 't') {
            fb = -1;
            continue;
        }
#ifdef PAOS_QUERY
        /* Leaving the prompt consumes the pending choice. / 离开确认页即取消。 */
        if (page == CONFIRM && key != 'y')
            pc_query('n', model_available(), fileno(log));
#endif
        if (key == 'q') {
            fputs("PC STOP\n", log);
            return fflush(log) || ferror(log);
        }
        failed = 0;
        other = (struct sample){0};
        switch (key) {
        case '1': page = DEVICE; break;
        case '2': page = TASKS; break;
        case '3': page = SERVICES; break;
        case 'r':
            if (page == CONFIRM)
                page = HOME;
            if (page == RESULT)
                page = DEVICE;
            break;
#ifdef PAOS_QUERY
        case 'a':
            other.view.model_present = model_available();
            page = pc_query('a', other.view.model_present, fileno(log)) == SUGGEST_MEMORY
                   ? CONFIRM : HOME;
            break;
        case 'y':
            page = page == CONFIRM &&
                   pc_query('y', model_available(), fileno(log)) == READ_MEMORY
                   ? RESULT : HOME;
            break;
#endif
        default: page = HOME;
        }
        if (page == TASKS || page == SERVICES) {
            failed = !collect(page, &other);
        } else if (page == RESULT || (page == DEVICE &&
                   (key == 'r' || !device.view.sample_id))) {
            /* Publish a complete sample atomically. / 仅在完整采样后替换快照。 */
            struct sample next = {0};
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
#include <sys/prctl.h>
#include <sys/stat.h>
#include <termios.h>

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
    int rc = session(input, out, log, fb);
    if (tcsetattr(tty, TCSAFLUSH, &saved))
        rc = 1;
    fclose(log);
    fclose(out);
    fclose(input);
    return rc;
}

int main(void)
{
    const int flags = O_NOCTTY | O_CLOEXEC | O_NOFOLLOW;
    int tty = open("/dev/tty1", O_RDWR | flags);
    int serial = open("/dev/ttyS0", O_WRONLY | flags);
    int fb = -1;
#ifdef PAOS_GUI
    fb = open("/dev/fb0", O_RDWR | flags);
#endif
    if (tty < 0 || serial < 0 || setgroups(0, NULL) ||
        setresgid(1101, 1101, 1101) || setresuid(1101, 1101, 1101) ||
        prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0))
        return 1;
    return terminal(tty, serial, fb);
}
#endif
