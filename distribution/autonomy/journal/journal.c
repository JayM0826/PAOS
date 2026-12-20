/* Fixed-size mirrored Edge records. No repair or initialization in the guest.
 * Edge 双份固定长度记录。来宾不初始化、不修复。 */
#define _GNU_SOURCE
#include "journal.h"

#include <fcntl.h>
#include <linux/fs.h>
#include <sodium.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <unistd.h>

enum { DISK = 1024 * 1024, PAGE_BYTES = 4096, COPIES = 2 };
static const uint8_t marker[16] = "PAOS-JOURNAL-01";

struct page {
    uint8_t magic[16], binding[32], slot, phase;
    uint8_t reserved[PAGE_BYTES - 50 - crypto_auth_BYTES];
    uint8_t mac[crypto_auth_BYTES];
};
_Static_assert(sizeof(struct page) == PAGE_BYTES, "page size");
_Static_assert(crypto_auth_KEYBYTES == 32, "key size");

static int private_file(const struct stat *st)
{
    return S_ISREG(st->st_mode) && st->st_nlink == 1 &&
           (st->st_mode == (S_IFREG | 0600) || st->st_mode == (S_IFREG | 0400)) &&
           st->st_uid == geteuid();
}

static int valid_fd(int fd)
{
    struct stat st;
    int flags = fcntl(fd, F_GETFL);
    if (flags < 0 || (flags & O_ACCMODE) != O_RDWR || (flags & O_APPEND) ||
        fstat(fd, &st)) return 0;
#ifdef JOURNAL_HOST
    return private_file(&st) && st.st_size == DISK;
#else
    uint64_t size;
    return getpid() == 1 && S_ISBLK(st.st_mode) &&
           !ioctl(fd, BLKGETSIZE64, &size) && size == DISK;
#endif
}

static int refuse(struct journal *j)
{
    if (j) sodium_memzero(j, sizeof *j);
    return -1;
}

static int prepare(struct journal *j, int fd, const char *path, const uint8_t binding[32])
{
    if (!j || !path || !binding || sodium_init() < 0 ||
        sodium_is_zero(binding, 32) || !valid_fd(fd)) return refuse(j);
    int file = open(path, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC | O_NOCTTY);
    if (file < 0) return refuse(j);
    struct stat st;
    int ok = !fstat(file, &st) && private_file(&st) &&
             st.st_size == 32 && read(file, j->key, 32) == 32 &&
             !sodium_is_zero(j->key, 32);
    if (close(file) || !ok) return refuse(j);
    j->fd = fd;
    memcpy(j->binding, binding, 32);
    return 0;
}

/* Treat any partially written mirror as a stop, never take an earlier phase.
 * 两份记录须完全一致，撕裂写入后停止，禁止退回旧阶段。 */
static int inspect(const struct journal *j, enum phase *p)
{
    struct page page;
    enum phase found = EMPTY;
    for (unsigned slot = 0; slot < COPIES; ++slot) {
        if (pread(j->fd, &page, sizeof page, slot * PAGE_BYTES) != PAGE_BYTES ||
            crypto_auth_verify(page.mac, (const uint8_t *)&page,
                               sizeof page - sizeof page.mac, j->key) ||
            memcmp(page.magic, marker, sizeof marker) ||
            memcmp(page.binding, j->binding, sizeof page.binding) ||
            page.slot != slot || page.phase > DONE ||
            !sodium_is_zero(page.reserved, sizeof page.reserved) ||
            (slot && page.phase != found)) return -1;
        found = page.phase;
    }
    /* Reject unexpected content anywhere on the private disk.
     * 拒绝实验盘上任何意外的附加内容。 */
    static const uint8_t zeros[PAGE_BYTES] = {0};
    uint8_t buf[PAGE_BYTES];
    for (off_t offset = COPIES * PAGE_BYTES; offset < DISK; offset += PAGE_BYTES)
        if (pread(j->fd, buf, sizeof buf, offset) != PAGE_BYTES ||
            memcmp(buf, zeros, sizeof buf)) return -1;
    *p = found;
    return 0;
}

int journal_open(struct journal *j, int fd, const char *key_path, const uint8_t binding[32])
{
    if (prepare(j, fd, key_path, binding) || inspect(j, &j->current)) return refuse(j);
    /* A reopened fence cannot accept an ACK for an uncertain action.
     * 冷启动读到待确认动作时，禁止补录 ACK。 */
    j->awaiting_ack = 0;
    j->ready = 1;
    return 0;
}

int journal_read(struct journal *j, enum phase *p)
{
    enum phase phase;
    if (!j || !j->ready || !p || !valid_fd(j->fd) ||
        inspect(j, &phase) || phase != j->current) return refuse(j);
    *p = phase;
    return 0;
}

static int persist(struct journal *j, enum phase phase)
{
    struct page page = {0};
    memcpy(page.magic, marker, sizeof marker);
    memcpy(page.binding, j->binding, sizeof page.binding);
    page.phase = phase;
    for (unsigned slot = 0; slot < COPIES; ++slot) {
        page.slot = slot;
        if (crypto_auth(page.mac, (const uint8_t *)&page,
                        sizeof page - sizeof page.mac, j->key) ||
            pwrite(j->fd, &page, sizeof page, slot * PAGE_BYTES) != PAGE_BYTES)
            return refuse(j);
    }
    enum phase check;
    if (fdatasync(j->fd) || inspect(j, &check) || check != phase) return refuse(j);
    j->current = phase;
    return 0;
}

int journal_advance(struct journal *j, enum phase next)
{
    enum phase old;
    if (journal_read(j, &old) || old == DONE || (unsigned)next != (unsigned)old + 1)
        return refuse(j);
    if (old == FENCED && !j->awaiting_ack) return refuse(j);
    if (persist(j, next)) return -1;
    j->awaiting_ack = next == FENCED;
    return 0;
}

#ifdef JOURNAL_PROVISION
#ifndef JOURNAL_HOST
#error "Provisioning requires the regular-file build"
#endif
#include "../trust/trust.h"

static int provision(const uint8_t binding[32])
{
    const int create = O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC;
    int keyfile = open("journal.key", create | O_WRONLY, 0600);
    if (keyfile < 0) return -1;
    uint8_t key[crypto_auth_KEYBYTES];
    crypto_auth_keygen(key);
    int ok = write(keyfile, key, sizeof key) == sizeof key && !fsync(keyfile);
    sodium_memzero(key, sizeof key);
    if (close(keyfile) || !ok) return -1;
    int fd = open("state.raw", create | O_RDWR, 0600);
    if (fd < 0) return -1;
    struct journal j = {0};
    ok = !ftruncate(fd, DISK) && !prepare(&j, fd, "journal.key", binding) &&
         !persist(&j, EMPTY);
    sodium_memzero(&j, sizeof j);
    if (close(fd) || !ok) return -1;
    int directory = open(".", O_DIRECTORY | O_RDONLY | O_CLOEXEC);
    if (directory < 0) return -1;
    ok = !fsync(directory);
    return close(directory) || !ok ? -1 : 0;
}

int main(void)
{
    uint8_t binding[32];
    struct trust_ctx ctx = {0};
    struct stat st;
    int ok = getuid() && geteuid() && !stat(".", &st) &&
             st.st_uid == geteuid() && st.st_mode == (S_IFDIR | 0700) &&
             sodium_init() >= 0 &&
             !trust_load(&ctx, "edge.key", 1) && !trust_binding(&ctx, binding);
    trust_clear(&ctx);
    return !ok || provision(binding);
}
#endif
