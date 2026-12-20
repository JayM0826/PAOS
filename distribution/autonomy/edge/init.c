/* Private QEMU ARM64 guest, one simulated delegation per provisioned disk.
 * 私有 ARM64 仿真来宾，每块专用实验盘只执行一次模拟委托。 */
#define _GNU_SOURCE
#include <inttypes.h>
#include <stdbool.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <sodium.h>
#include "../../constellation/node.h"
#include "../trust/trust.h"
#include "../journal/journal.h"

#define DRIVE_SIZE 1048576
#define MAX_EPOCH UINT64_C(253402300799)

struct runtime {
    struct trust_ctx trust;
    struct journal journal;
    enum phase phase;
    uint64_t epoch;
};

/* The clock anchor is issued by the private launcher, never by a UART sender.
 * 时钟锚点来自受信启动器，串口对端不能设置。 */
static uint64_t boot_epoch(char *cmdline)
{
    uint64_t result = 0;
    char *save = NULL;
    for (char *word = strtok_r(cmdline, " \t\n", &save); word;
         word = strtok_r(NULL, " \t\n", &save)) {
        if (strncmp(word, "paos.epoch", 10)) continue;
        if (result || word[10] != '=' || !word[11] || word[11] == '0') return 0;
        for (const char *c = word + 11; *c; ++c) {
            if (*c < '0' || *c > '9') return 0;
            result = result * 10 + (unsigned)(*c - '0');
            if (result > MAX_EPOCH) return 0;
        }
    }
    return result;
}

static bool current(const struct runtime *r)
{
    struct timespec t;
    if (clock_gettime(CLOCK_BOOTTIME, &t) || t.tv_sec < 0 ||
        (uint64_t)t.tv_sec > MAX_EPOCH - r->epoch) return false;
    return trust_valid(&r->trust, r->epoch + (uint64_t)t.tv_sec) == 0;
}

static int send_line(int fd, const char *s)
{
    size_t size = strlen(s);
    return !size || size >= 512 || dprintf(fd, "%s\n", s) != (int)size + 1;
}

static int signed_reply(const struct runtime *r, int output, enum operation op)
{
    char line[512];
    return trust_sign(&r->trust, op, line) || !current(r) || send_line(output, line);
}

static int advance(struct runtime *r, enum phase next)
{
    if (!current(r) || journal_advance(&r->journal, next)) return -1;
    r->phase = next;
    return current(r) ? 0 : -1;
}

static int step(struct runtime *r, int out, const char *line)
{
    if (!current(r)) return -1;
    switch (r->phase) {
    case EMPTY:
        if (trust_verify(&r->trust, DELEGATE, line)) break;
        return advance(r, ACCEPTED) || signed_reply(r, out, ACCEPT) ||
               !current(r) || send_line(out, "POLL 1");
    case ACCEPTED: {
        /* RESULT is scoped to the fixed fixture sample. No other value may
         * produce that receipt. / 回执只适用于本次指定的模拟读数。 */
        if (strcmp(line, "LUX 1 12")) break;
        return advance(r, FENCED) || send_line(out, "SET 1 ON");
    }
    case FENCED:
        /* A cold boot never enters this branch. / 冷启动无法进入此分支。 */
        if (strcmp(line, "ACK 1 ON")) break;
        return advance(r, DONE) || send_line(out, "STORED 1");
    case DONE:
        if (trust_verify(&r->trust, FETCH, line)) break;
        if (journal_read(&r->journal, &r->phase) || r->phase != DONE) return -1;
        return signed_reply(r, out, RESULT);
    default:
        return -1;
    }
    return send_line(out, "DENY");
}

static void serve(struct runtime *r, int input, int output)
{
    long long start = node_ms();
    if (start < 0 || start > LLONG_MAX - 840000 || !current(r)) goto blocked;
    switch (r->phase) {
    case EMPTY:
        if (send_line(output, "EDGE READY")) return;
        break;
    case ACCEPTED:
        if (send_line(output, "EDGE RESUMED") || !current(r) ||
            send_line(output, "POLL 1")) return;
        break;
    case DONE:
        if (send_line(output, "EDGE STORED")) return;
        break;
    default:
        goto blocked;
    }

    for (unsigned frame = 0; frame < 32; ++frame) {
        char line[512];
        size_t used = 0;
        bool bad = false;
        long long now = node_ms();
        if (now < start || now >= start + 600000) return;
        int window = r->phase == EMPTY || r->phase == DONE ? 240000 : 60000;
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
            if (bytes == 1023) goto blocked;
            if (c < ' ' || c > '~' || used >= sizeof line - 1) bad = true;
            if (!bad) line[used++] = c;
        }
        line[used] = 0;
        if (bad || !used) {
            if (send_line(output, "DENY")) return;
        } else if (step(r, output, line)) goto blocked;
    }
    return;
blocked:
    send_line(output, "EDGE BLOCKED");
}

static int attach(struct runtime *r, int disk, uint64_t epoch)
{
    uint8_t binding[32];
    r->epoch = epoch;
    return !epoch || disk < 0 || sodium_init() < 0 ||
           trust_load(&r->trust, "edge.key", 1) ||
           !current(r) || trust_binding(&r->trust, binding) ||
           journal_open(&r->journal, disk, "journal.key", binding) ||
           journal_read(&r->journal, &r->phase);
}

#ifdef EDGE_HOST_TEST
/* Use only a pre-opened private regular file supplied by the tests.
 * 宿主测试只接受已打开的私有普通文件。 */
int main(int argc, char **argv)
{
    struct runtime r = {0};
    struct stat st;
    if (argc != 2 || geteuid() == 0 || fstat(3, &st) || !S_ISREG(st.st_mode) ||
        st.st_size != DRIVE_SIZE || st.st_nlink != 1 || st.st_uid != geteuid() ||
        (st.st_mode & 077) || flock(3, LOCK_EX | LOCK_NB)) return 2;
    /* The test clock starts at process launch, unlike PID 1. */
    struct timespec t;
    uint64_t epoch = boot_epoch(argv[1]);
    if (clock_gettime(CLOCK_BOOTTIME, &t) || t.tv_sec < 0 ||
        epoch <= (uint64_t)t.tv_sec || attach(&r, 3, epoch - (uint64_t)t.tv_sec))
        send_line(1, "EDGE BLOCKED");
    else serve(&r, 0, 1);
    sodium_memzero(&r, sizeof r);
    return 0;
}
#else
#include <linux/fs.h>
#include <sys/ioctl.h>
#include <sys/mount.h>

static int console(void)
{
    if (mount("devtmpfs", "/dev", "devtmpfs", MS_NOSUID | MS_NOEXEC, NULL)) return -1;
    int fd = open("/dev/ttyAMA0", O_RDWR | O_NOCTTY | O_CLOEXEC | O_NOFOLLOW);
    struct termios t;
    if (fd < 0) return -1;
    if (!tcgetattr(fd, &t)) {
        cfmakeraw(&t);
        t.c_cflag |= CLOCAL | CREAD;
        t.c_cflag &= ~CRTSCTS;
        if (!cfsetspeed(&t, B115200) && !tcsetattr(fd, TCSAFLUSH, &t)) return fd;
    }
    close(fd);
    return -1;
}

static uint64_t epoch_from_launcher(void)
{
    char line[4096];
    int fd = open("/proc/cmdline", O_RDONLY | O_CLOEXEC);
    if (fd < 0) return 0;
    ssize_t n = read(fd, line, sizeof line);
    close(fd);
    if (n <= 0 || n >= (ssize_t)sizeof line || line[n-1] != '\n') return 0;
    line[n] = 0;
    return boot_epoch(line);
}

static int drive(void)
{
    int id = open("/sys/block/vda/serial", O_RDONLY | O_CLOEXEC);
    if (id < 0) return -1;
    char serial[32];
    ssize_t n = read(id, serial, sizeof serial);
    close(id);
    if (n != sizeof("PAOS-LAB-80") - 1 || memcmp(serial, "PAOS-LAB-80", n)) return -1;
    int fd = open("/dev/vda", O_RDWR | O_CLOEXEC | O_NOFOLLOW | O_EXCL);
    if (fd < 0) return -1;
    struct stat st;
    uint64_t size = 0;
    if (fstat(fd, &st) || !S_ISBLK(st.st_mode) || ioctl(fd, BLKGETSIZE64, &size) ||
        size != DRIVE_SIZE) {
        close(fd);
        return -1;
    }
    return fd;
}

static int restricted(void)
{
    return setgroups(0, NULL) || setgid(1101) || setuid(1101) ||
        getuid() != 1101 || geteuid() != 1101 || getgid() != 1101 || getegid() != 1101 ||
        prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) || prctl(PR_SET_DUMPABLE, 0);
}

int main(void)
{
    if (getpid() != 1) return 1;
    struct runtime r = {0};
    unsigned long flags = MS_RDONLY | MS_NOSUID | MS_NODEV | MS_NOEXEC;
    int port = console();
    int disk = -1;
    if (port >= 0) {
        if (mount("proc", "/proc", "proc", flags, NULL) ||
            mount("sysfs", "/sys", "sysfs", flags, NULL) ||
            chdir("/") || (disk = drive()) < 0 ||
            attach(&r, disk, epoch_from_launcher()) || restricted())
            send_line(port, "EDGE BLOCKED");
        else serve(&r, port, port);
        sodium_memzero(&r, sizeof r);
        if (disk >= 0) close(disk);
        close(port);
    }
    for (;;) pause();
}
#endif
