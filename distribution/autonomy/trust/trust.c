/* Each side reconstructs the one permitted message before checking Ed25519.
 * 双方在验证 Ed25519 签名前按本地策略重建唯一允许的消息。 */
#define _GNU_SOURCE
#include "trust.h"
#include "format.h"

#include <fcntl.h>
#include <inttypes.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

void trust_clear(struct trust_ctx *c) {
    if (c) sodium_memzero(c, sizeof *c);
}

static int read_key(const char *path, struct key_record *record) {
    int fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK | O_NOCTTY);
    if (fd < 0) return -1;
    struct stat s;
    uint8_t extra;
    int ok = fstat(fd, &s) == 0 && S_ISREG(s.st_mode) && s.st_nlink == 1
        && s.st_uid == geteuid() && (s.st_mode == (S_IFREG | 0600)
                                  || s.st_mode == (S_IFREG | 0400))
        && s.st_size == (off_t)sizeof *record
        && read(fd, record, sizeof *record) == (ssize_t)sizeof *record
        && read(fd, &extra, 1) == 0;
    return close(fd) == 0 && ok ? 0 : -1;
}

static int initialize(struct trust_ctx *c, const struct key_record *r, int edge) {
    unsigned char own_pk[crypto_sign_PUBLICKEYBYTES];
    if (memcmp(r->version, TRUST_VERSION, 8) || r->edge != edge ||
        !memcmp(r->full_pk, r->edge_pk, sizeof r->full_pk) ||
        sodium_is_zero(r->session, sizeof r->session) ||
        crypto_sign_seed_keypair(own_pk, c->secret, r->seed) ||
        memcmp(own_pk, edge ? r->edge_pk : r->full_pk, sizeof own_pk)) return -1;
    memcpy(c->peer, edge ? r->full_pk : r->edge_pk, sizeof c->peer);
    if (crypto_core_ed25519_is_valid_point(c->peer) != 1) return -1;

    uint64_t issued = 0;
    for (unsigned i = 0; i < sizeof r->start; ++i)
        issued = (issued << 8) | r->start[i];
    if (!issued || issued > UINT64_MAX - TRUST_SECONDS) return -1;

    char id[33], full[65], peer[65];
    sodium_bin2hex(id, sizeof id, r->session, sizeof r->session);
    sodium_bin2hex(full, sizeof full, r->full_pk, sizeof r->full_pk);
    sodium_bin2hex(peer, sizeof peer, r->edge_pk, sizeof r->edge_pk);
    int n = snprintf(c->scope, sizeof c->scope,
        TRUST_VERSION " lab80 operator epoch=1 task=1 simulated-lamp.v1 limit=1 lux<30 "
        "session=%s nbf=%" PRIu64 " exp=%" PRIu64 " full=%s edge=%s",
        id, issued, issued + TRUST_SECONDS, full, peer);
    if (n < 0 || n >= (int)sizeof c->scope) return -1;
    c->issued = issued;
    c->role = edge;
    c->ready = 1;
    return 0;
}

int trust_load(struct trust_ctx *c, const char *path, int is_edge) {
    if (!c) return -1;
    trust_clear(c);
    if (!path || (is_edge != 0 && is_edge != 1) || sodium_init() < 0) return -1;
    struct key_record record;
    int ok = !read_key(path, &record) && !initialize(c, &record, is_edge);
    sodium_memzero(&record, sizeof record);
    if (!ok) trust_clear(c);
    return ok ? 0 : -1;
}

int trust_binding(const struct trust_ctx *c, uint8_t out[32]) {
    if (!c || !c->ready || !out) return -1;
    return crypto_generichash(out, 32, (const uint8_t *)c->scope, strlen(c->scope),
                              NULL, 0);
}

int trust_valid(const struct trust_ctx *c, uint64_t unix_time) {
    return c && c->ready && unix_time >= c->issued &&
           unix_time - c->issued < TRUST_SECONDS ? 0 : -1;
}

/* The grant, its acknowledgment, the query and its reply are distinct.
 * 委托、接受、查询与结果分别绑定发送方、接收方和动作。 */
static int message(const struct trust_ctx *c, enum operation op, int sender, char *line) {
    static const char *const prefix[] = {
        [DELEGATE] = "DELEGATE full>edge",
        [ACCEPT] = "ACCEPT edge>full",
        [FETCH] = "FETCH full>edge",
        [RESULT] = "RESULT edge>full 12 ON"
    };
    if ((unsigned)op > RESULT || sender != (op == ACCEPT || op == RESULT)) return -1;
    int n = snprintf(line, 512, "%s %s", prefix[op], c->scope);
    return n > 0 && n + 1 + 2 * crypto_sign_BYTES < 506 ? n : -1;
}

int trust_sign(const struct trust_ctx *c, enum operation op, char line[512]) {
    if (!line) return -1;
    line[0] = 0;
    if (!c || !c->ready) return -1;
    int n = message(c, op, c->role, line);
    uint8_t sig[crypto_sign_BYTES];
    if (n < 0 || crypto_sign_detached(sig, NULL, (const uint8_t *)line, n, c->secret)) {
        line[0] = 0;
        return -1;
    }
    line[n] = ' ';
    sodium_bin2hex(line + n + 1, 512 - n - 1, sig, sizeof sig);
    return 0;
}

int trust_verify(const struct trust_ctx *c, enum operation op, const char *line) {
    if (!c || !c->ready || !line) return -1;
    char local[512];
    int n = message(c, op, !c->role, local);
    uint8_t sig[crypto_sign_BYTES];
    const size_t digits = sizeof sig * 2;
    if (n < 0 || strnlen(line, 512) != n + 1 + digits || memcmp(local, line, n)
        || line[n] != ' ') return -1;
    const char *hex = line + n + 1;
    if (strspn(hex, "0123456789abcdef") != digits ||
        sodium_hex2bin(sig, sizeof sig, hex, digits, NULL, NULL, NULL)) return -1;
    return crypto_sign_verify_detached(sig, (const uint8_t *)local, n, c->peer);
}
