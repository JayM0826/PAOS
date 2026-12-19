/* Lab-only text panel. Snapshots in, local text and READY out. No device or task store.
 * 实验用文本面板。只收快照、输出摘要和绘制回执，不打开设备或任务存储。 */
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef _WIN32
#include <io.h>
/* The Windows host fixture maps the three channels to binary pipes.
 * Windows 主机夹具将三个通道映射到二进制管道。 */
enum { INPUT = 0, ACK = 1, TEXT = 2 };
#else
#include <signal.h>
enum { INPUT = 3, ACK = 4, TEXT = 5 };
#endif

static int channels(void)
{
#ifdef _WIN32
    for (int fd = INPUT; fd <= TEXT; ++fd) {
        struct _stat info;
        if (_fstat(fd, &info) || (info.st_mode & _S_IFMT) != _S_IFIFO ||
            _setmode(fd, _O_BINARY) < 0)
            return 0;
    }
    return 1;
#else
    struct stat meta[3];
    if (signal(SIGPIPE, SIG_IGN) == SIG_ERR)
        return 0;
    for (int i = 0; i < 3; ++i) {
        int fd = INPUT + i, flags = fcntl(fd, F_GETFL);
        if (flags < 0 || fstat(fd, &meta[i]))
            return 0;
#ifdef ALTERNATE_MOCK_SCREEN
        /* Only the controller test substitutes an anonymous scratch surface.
         * 仅控制器测试用未链接的临时屏幕缓冲替代输出管道。 */
        if (fd == TEXT)
            return S_ISREG(meta[i].st_mode) && !meta[i].st_nlink &&
                   meta[i].st_size == 1024 * 768 * 4 && (flags & O_ACCMODE) == O_RDWR;
#endif
        if (!S_ISFIFO(meta[i].st_mode) || (flags & O_ACCMODE) != (i ? O_WRONLY : O_RDONLY))
            return 0;
        for (int j = 0; j < i; ++j)
            if (meta[i].st_dev == meta[j].st_dev && meta[i].st_ino == meta[j].st_ino)
                return 0;
    }
    return 1;
#endif
}

/* Canonical KiB counts only. Reject overflow before the next digit.
 * 只接受规范十进制 KiB 计数，逐位限制范围。 */
static int count(const char **cursor, unsigned *value)
{
    const char *p = *cursor;
    if (*p < '0' || *p > '9' || (*p == '0' && p[1] != ' '))
        return 0;
    unsigned n = 0;
    do {
        n = 10 * n + (unsigned)(*p++ - '0');
        if (n > 16777216)
            return 0;
    } while (*p >= '0' && *p <= '9');
    if (*p != ' ')
        return 0;
    *cursor = p + 1;
    *value = n;
    return 1;
}

enum stage { EMPTY, IDLE, BUSY, DONE };

static int render(enum stage *stage, const char *line, char text[96])
{
    if (*stage == EMPTY && !strcmp(line, "IDLE")) {
        *stage = IDLE;
        return snprintf(text, 96, "Edge memory | ready\n");
    }
    if ((*stage == EMPTY || *stage == IDLE) && !strcmp(line, "BUSY 1")) {
        *stage = BUSY;
        return snprintf(text, 96, "Edge memory | task 1 pending\n");
    }
    /* A fresh viewer restores a stored result. An open one completes in place.
     * 新面板可直接恢复已有结果，已在等待的面板也可原地完成一次。 */
    if ((*stage != EMPTY && *stage != BUSY) || strncmp(line, "DONE 1 ", 7))
        return -1;
    const char *p = line + 7;
    unsigned total, available;
    if (!count(&p, &total) || !total || !count(&p, &available) || available > total)
        return -1;
    const char *pressure = 5u * available < total ? "LOW" : "NORMAL";
    if (strcmp(pressure, p))
        return -1;
    const char *suffix = *stage == BUSY ? " complete" : "";
    *stage = DONE;
    return snprintf(text, 96, "Edge memory | task 1%s | %u of %u KiB available | %s\n",
                    suffix, available, total, pressure);
}

static int emit(int fd, const char *data, int size)
{
    ssize_t n;
#if defined(ALTERNATE_MOCK_SCREEN) && !defined(_WIN32)
    if (fd == TEXT) {
        /* Replace the previous row, independent of the shared file offset.
         * 整行覆盖旧画面，不依赖共享文件偏移量。 */
        char row[96] = {0};
        if (size < 1 || (size_t)size >= sizeof row)
            return 0;
        memcpy(row, data, (size_t)size);
        do {
            n = pwrite(fd, row, sizeof row, 0);
        } while (n < 0 && errno == EINTR);
        return n == (ssize_t)sizeof row;
    }
#endif
    do {
        n = write(fd, data, (size_t)size);
    } while (n < 0 && errno == EINTR);
    return n == size;
}

int main(int argc, char **argv)
{
    (void)argv;
    if (argc != 1 || !channels())
        return 1;
    enum stage stage = EMPTY;
    char line[64], text[96];
    size_t used = 0;
    for (;;) {
        unsigned char ch;
        ssize_t n = read(INPUT, &ch, 1);
        if (!n)
            return used != 0 || stage == EMPTY;
        if (n < 0 && errno == EINTR)
            continue;
        if (n < 0)
            return 1;
        if (ch == '\n') {
            line[used] = 0;
            int size = render(&stage, line, text);
            if (size <= 0 || (size_t)size >= sizeof text ||
                !emit(TEXT, text, size) || !emit(ACK, "READY\n", 6))
                return 1;
            used = 0;
        } else if (ch >= 32 && ch <= 126 && used < sizeof line - 1)
            line[used++] = (char)ch;
        else
            return 1;
    }
}
