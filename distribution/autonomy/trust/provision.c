/* Lab only. One invocation, two separate peer records. No secret output.
 * 仅供实验。一次生成两份独立设备记录，不输出密钥。 */
#define _GNU_SOURCE
#include "format.h"
#include <fcntl.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

static int store(int dir, const char *name, const struct key_record *r) {
    int fd = openat(dir, name, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    if (fd < 0) return -1;
    int written = write(fd, r, sizeof *r) == (ssize_t)sizeof *r;
    if (close(fd) == 0 && written) return 0;
    unlinkat(dir, name, 0);
    return -1;
}

static int generate(int dir) {
    time_t now = time(NULL);
    if (now <= 0) return -1;
    struct key_record r = {.version = TRUST_VERSION};
    uint64_t issued = (uint64_t)now;
    for (int i = 7; i >= 0; --i) {
        r.start[i] = issued & 255;
        issued >>= 8;
    }
    randombytes_buf(r.session, sizeof r.session);
    uint8_t edge_seed[crypto_sign_SEEDBYTES], sk[crypto_sign_SECRETKEYBYTES];
    randombytes_buf(r.seed, sizeof r.seed);
    randombytes_buf(edge_seed, sizeof edge_seed);
    int result = -1;
    if (!crypto_sign_seed_keypair(r.full_pk, sk, r.seed) &&
        !crypto_sign_seed_keypair(r.edge_pk, sk, edge_seed) && !store(dir, "full.key", &r)) {
        r.edge = 1;
        for (unsigned i = 0; i < sizeof edge_seed; ++i) r.seed[i] = edge_seed[i];
        result = store(dir, "edge.key", &r);
        if (result) unlinkat(dir, "full.key", 0);
    }
    sodium_memzero(&r, sizeof r);
    sodium_memzero(sk, sizeof sk);
    sodium_memzero(edge_seed, sizeof edge_seed);
    return result;
}

int main(int argc, char **argv) {
    if (argc != 2 || !geteuid() || sodium_init() < 0) return 1;
    int dir = open(argv[1], O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    if (dir < 0) return 1;
    struct stat s;
    int ok = !fstat(dir, &s) && s.st_uid == geteuid() && s.st_mode == (S_IFDIR | 0700)
          && !generate(dir);
    close(dir);
    return ok ? 0 : 1;
}
