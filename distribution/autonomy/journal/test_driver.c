/* Linux-only regular-file fault injection driver. / 仅在 Linux 普通文件上注入故障。 */
#define _GNU_SOURCE
#include "journal.h"
#include "../trust/trust.h"
#include <fcntl.h>
#include <sodium.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#ifndef JOURNAL_HOST
#error "test driver needs regular files"
#endif
static const char *fault;
static int writes;

ssize_t __real_pwrite(int, const void *, size_t, off_t);
ssize_t __wrap_pwrite(int fd, const void *data, size_t count, off_t offset)
{
    if (!strcmp(fault, "write")) return -1;
    ++writes;
    if (writes == 2 && !strcmp(fault, "cut")) _exit(42);
    if (writes == 2 && !strcmp(fault, "short")) count /= 2;
    return __real_pwrite(fd, data, count, offset);
}

int __real_fdatasync(int);
int __wrap_fdatasync(int fd)
{
    if (!strcmp(fault, "sync")) return -1;
    int rc = __real_fdatasync(fd);
    if (!strcmp(fault, "after")) _exit(43);
    return rc;
}

int main(int argc, char **argv)
{
    if (argc != 3 || !getuid() || !geteuid()) return 2;
    fault = argv[2];
    int fd = open("state.raw", O_RDWR | O_NOFOLLOW | O_CLOEXEC |
                  (!strcmp(fault, "append") ? O_APPEND : 0));
    struct journal j = {0};
    struct trust_ctx trust = {0};
    uint8_t binding[32];
    if (fd < 0 || trust_load(&trust, "edge.key", 1) ||
        trust_binding(&trust, binding)) return 2;
    trust_clear(&trust);
    enum phase phase;
    int failed = journal_open(&j, fd, "journal.key", binding);
    if (!failed && strcmp(argv[1], "read")) {
        if (!strcmp(argv[1], "finish")) {
            fault = "none";
            if (journal_advance(&j, FENCED)) return 2;
            writes = 0;
            fault = argv[2];
            failed = journal_advance(&j, DONE);
        } else {
            if (strlen(argv[1]) != 1 || *argv[1] < '0' || *argv[1] > '4') return 2;
            failed = journal_advance(&j, (enum phase)(*argv[1] - '0'));
        }
    }
    if (failed) {
        if (j.ready || !journal_read(&j, &phase) || !journal_advance(&j, DONE))
            return 2;
        return 1;
    }
    if (journal_read(&j, &phase) || close(fd)) return 2;
    sodium_memzero(&j, sizeof j);
    printf("%d\n", (int)phase);
    return 0;
}
