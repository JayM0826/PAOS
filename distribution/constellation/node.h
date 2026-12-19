/* Single-run lab UART only. No device identity or network authority.
 * 单次实验专用串口，不提供设备身份或网络授权。 */
#ifndef PAOS_LAB_NODE_H
#define PAOS_LAB_NODE_H
#include <limits.h>
#include <string.h>
#if defined(__linux__) && !defined(NODE_STREAM_TEST)
#include <fcntl.h>
#include <grp.h>
#include <poll.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <sys/prctl.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>

static inline int node_open(void) {
    int fd = open("/dev/ttyS0", O_RDWR | O_NOCTTY | O_CLOEXEC | O_NOFOLLOW);
    struct termios t;
    if (fd < 0) return -1;
    if (tcgetattr(fd, &t)) goto fail;
    cfmakeraw(&t);
    t.c_cflag |= CLOCAL | CREAD;
    t.c_cflag &= ~CRTSCTS;
    if (cfsetispeed(&t, B115200) || cfsetospeed(&t, B115200) ||
        tcsetattr(fd, TCSAFLUSH, &t) || setgroups(0, NULL) ||
        setgid(1101) || setuid(1101) || getuid() != 1101 || geteuid() != 1101 ||
        getgid() != 1101 || getegid() != 1101 ||
        prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)) goto fail;
    return fd;
fail:
    close(fd);
    return -1;
}

static inline int node_send(int fd, const char *fmt, ...)
    __attribute__((format(printf, 2, 3)));
static inline int node_send(int fd, const char *fmt, ...) {
    char buf[128];
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(buf, sizeof buf, fmt, ap);
    va_end(ap);
    if (n < 1 || n >= (int)sizeof buf) return -1;
    for (int i = 0; i < n; i++)
        if (buf[i] < ' ' || buf[i] > '~') return -1;
    buf[n++] = '\n';
    return write(fd, buf, (size_t)n) == n && tcdrain(fd) == 0 ? 0 : -1;
}

/* One deadline per line, including a slow sender. / 整帧共享期限，逐字节也不能延期。 */
static inline long long node_ms(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) return -1;
    return (long long)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

static inline int node_byte(int fd, char *out, int timeout) {
    struct pollfd p = {fd, POLLIN, 0};
    return poll(&p, 1, timeout) == 1 && (p.revents & POLLIN) &&
           read(fd, out, 1) == 1 ? 0 : -1;
}
#endif

#if defined(__linux__) || defined(NODE_STREAM_TEST)
enum { NODE_TIMEOUT_MS = 60000 };

/* A request has one absolute deadline, including time before the first byte.
 * 整个请求共用单调时钟截止时间，首字节之前的等待也计入额度。 */
static inline long long node_deadline(void) {
    long long start = node_ms();
    return start < 0 || start > LLONG_MAX - NODE_TIMEOUT_MS ? -1 : start + NODE_TIMEOUT_MS;
}

static inline int node_remaining(long long deadline) {
    long long now = node_ms();
    if (now < 0 || deadline <= now || deadline - now > NODE_TIMEOUT_MS)
        return -1;
    return (int)(deadline - now);
}

static inline int node_recv_until(int fd, char *buf, size_t capacity, long long deadline) {
    for (size_t i = 0; i < capacity && i < 128; ++i) {
        int left = node_remaining(deadline);
        if (left < 0 || node_byte(fd, &buf[i], left)) return -1;
        if (buf[i] == '\n') {
            /* A readable descriptor need not mean we met the LF deadline.
             * 描述符就绪后仍可能被延后调度，读到换行才算接收完成。 */
            if (node_remaining(deadline) < 0) return -1;
            buf[i] = 0;
            return i ? 0 : -1;
        }
        if (buf[i] < ' ' || buf[i] > '~') return -1;
    }
    return -1;
}

static inline int node_recv(int fd, char *buf, size_t capacity) {
    return node_recv_until(fd, buf, capacity, node_deadline());
}

#endif

static inline int node_uint(const char **p, unsigned *out) {
    unsigned v = 0;
    const char *s = *p;
    if (*s < '0' || *s > '9') return -1;
    do {
        v = 10 * v + (unsigned)(*s++ - '0');
        if (v > 16777216) return -1;
    } while (*s >= '0' && *s <= '9');
    if (s - *p > 1 && **p == '0') return -1;
    *p = s;
    *out = v;
    return 0;
}

static inline int node_sample(const char *s, unsigned *total, unsigned *available) {
    if (strncmp(s, "SAMPLE 1 ", 9)) return -1;
    s += 9;
    unsigned t, a;
    if (node_uint(&s, &t) || !t || *s++ != ' ' ||
        node_uint(&s, &a) || *s || a > t) return -1;
    *total = t;
    *available = a;
    return 0;
}
#endif
