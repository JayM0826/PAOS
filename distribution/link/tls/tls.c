/* Private two-role TLS 1.3 lab. No system CA fallback or session resumption.
 * 双角色私有 TLS 1.3 联验，禁用系统 CA 回退与会话复用。 */
#define _GNU_SOURCE
#include "tls.h"
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdint.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>
#include <openssl/err.h>
#include <openssl/pem.h>
#include <openssl/ssl.h>
#include <openssl/x509v3.h>

struct channel {
    SSL *ssl;
    int fd, flags, is_edge, active, send_ms, recv_ms;
    char pin[66];
};

static _Thread_local int rejected;

int channel_peer_rejected(void)
{
    return rejected;
}

/* Private initializer directory in the guest. Never prompt for a passphrase.
 * 仅读取来宾专用目录，禁止密码提示。 */
static int private_mode(int fd, int directory, off_t *size)
{
    struct stat st;
    if (fstat(fd, &st) || st.st_uid != geteuid()) return 0;
    if (directory)
        return st.st_mode == (S_IFDIR | 0700) || st.st_mode == (S_IFDIR | 0500);
    *size = st.st_size;
    return st.st_nlink == 1 &&
        (st.st_mode == (S_IFREG | 0400) || st.st_mode == (S_IFREG | 0600));
}

static int no_prompt(char *p, int size, int rwflag, void *data)
{
    (void)p; (void)size; (void)rwflag; (void)data;
    return -1;
}

static int load_item(int dir, const char *name, SSL_CTX *ctx, struct channel *ch)
{
    int fd = openat(dir, name, O_NOFOLLOW | O_CLOEXEC | O_NONBLOCK | O_RDONLY | O_NOCTTY);
    if (fd < 0) return 0;
    char buf[4096], extra;
    off_t size;
    int ok = private_mode(fd, 0, &size) && size > 0 && size <= (off_t)sizeof buf &&
        read(fd, buf, (size_t)size) == size && read(fd, &extra, 1) == 0;
    if (close(fd)) ok = 0;
    if (ok && !strcmp(name, "peer.sha256")) {
        ok = size == 65 && buf[64] == '\n';
        if (ok) {
            memcpy(ch->pin, buf, 64);
            ch->pin[64] = 0;
            ok = strspn(ch->pin, "0123456789abcdef") == 64;
        }
    } else if (ok) {
        BIO *bio = BIO_new_mem_buf(buf, (int)size);
        if (!bio) ok = 0;
        else if (!strcmp(name, "key.pem")) {
            EVP_PKEY *key = PEM_read_bio_PrivateKey(bio, NULL, no_prompt, NULL);
            ok = key && SSL_CTX_use_PrivateKey(ctx, key) == 1;
            EVP_PKEY_free(key);
        } else {
            X509 *cert = PEM_read_bio_X509(bio, NULL, no_prompt, NULL);
            ok = cert && (!strcmp(name, "ca.pem")
                 ? X509_check_ca(cert) > 0 && X509_STORE_add_cert(SSL_CTX_get_cert_store(ctx), cert) == 1
                 : SSL_CTX_use_certificate(ctx, cert) == 1);
            X509_free(cert);
        }
        ok = ok && BIO_ctrl_pending(bio) == 0;
        BIO_free(bio);
    }
    OPENSSL_cleanse(buf, sizeof buf);
    return ok;
}

/* Require the sole exact DNS identity and role-specific EKU in addition to
 * OpenSSL path, clock, purpose and protocol checks. No CN fallback.
 * OpenSSL 路径、时效、用途与协议检查之外，限定唯一 DNS 身份和角色 EKU，不回退 CN。 */
static int matches(X509 *leaf, const struct channel *ch)
{
    const char *host = ch->is_edge ? "full.paos.invalid" : "edge.paos.invalid";
    int eku = ch->is_edge ? NID_client_auth : NID_server_auth;
    GENERAL_NAMES *names = X509_get_ext_d2i(leaf, NID_subject_alt_name, NULL, NULL);
    EXTENDED_KEY_USAGE *usage = X509_get_ext_d2i(leaf, NID_ext_key_usage, NULL, NULL);
    GENERAL_NAME *only = names && sk_GENERAL_NAME_num(names) == 1
                       ? sk_GENERAL_NAME_value(names, 0) : NULL;
    int ok = only && only->type == GEN_DNS &&
        ASN1_STRING_length(only->d.dNSName) == (int)strlen(host) &&
        !memcmp(ASN1_STRING_get0_data(only->d.dNSName), host, strlen(host)) &&
        usage && sk_ASN1_OBJECT_num(usage) == 1 &&
        OBJ_obj2nid(sk_ASN1_OBJECT_value(usage, 0)) == eku && !X509_check_ca(leaf);
    GENERAL_NAMES_free(names);
    EXTENDED_KEY_USAGE_free(usage);

    unsigned char hash[EVP_MAX_MD_SIZE];
    unsigned int n = 0;
    if (!ok || !X509_digest(leaf, EVP_sha256(), hash, &n) || n != 32) return 0;
    static const char digits[] = "0123456789abcdef";
    char hex[64];
    for (unsigned i = 0; i < n; ++i) {
        hex[i*2] = digits[hash[i] >> 4];
        hex[i*2+1] = digits[hash[i] & 15];
    }
    return CRYPTO_memcmp(ch->pin, hex, sizeof hex) == 0;
}

static int verify_peer(int verified, X509_STORE_CTX *store)
{
    if (verified && X509_STORE_CTX_get_error_depth(store) == 0) {
        SSL *ssl = X509_STORE_CTX_get_ex_data(store, SSL_get_ex_data_X509_STORE_CTX_idx());
        const struct channel *ch = ssl ? SSL_get_app_data(ssl) : NULL;
        X509 *leaf = X509_STORE_CTX_get_current_cert(store);
        verified = ch && leaf && matches(leaf, ch);
        if (!verified) X509_STORE_CTX_set_error(store, X509_V_ERR_APPLICATION_VERIFICATION);
    }
    if (!verified) rejected = 1;
    return verified;
}

static int setup(struct channel *ch, int dir)
{
    SSL_CTX *ctx = SSL_CTX_new(TLS_method());
    if (!ctx) return 0;
    SSL_CTX_set_verify(ctx, SSL_VERIFY_PEER | SSL_VERIFY_FAIL_IF_NO_PEER_CERT, verify_peer);
    SSL_CTX_set_verify_depth(ctx, 0); /* Direct issuer only. / 只接受直接签发。 */
    SSL_CTX_set_session_cache_mode(ctx, SSL_SESS_CACHE_OFF);
    int ok = SSL_CTX_set_min_proto_version(ctx, TLS1_3_VERSION) &&
        SSL_CTX_set_max_proto_version(ctx, TLS1_3_VERSION) &&
        SSL_CTX_set_num_tickets(ctx, 0) &&
        X509_VERIFY_PARAM_set_flags(SSL_CTX_get0_param(ctx), X509_V_FLAG_X509_STRICT) &&
        load_item(dir, "ca.pem", ctx, ch) && load_item(dir, "cert.pem", ctx, ch) &&
        load_item(dir, "key.pem", ctx, ch) && SSL_CTX_check_private_key(ctx) &&
        load_item(dir, "peer.sha256", ctx, ch) &&
        (ch->ssl = SSL_new(ctx)) && SSL_set_app_data(ch->ssl, ch) &&
        SSL_set_fd(ch->ssl, ch->fd);
    SSL_CTX_free(ctx);
    return ok;
}

static int timeout_ms(int fd, int option)
{
    struct timeval t;
    socklen_t len = sizeof t;
    if (getsockopt(fd, SOL_SOCKET, option, &t, &len) || len != sizeof t ||
        t.tv_sec < 0 || t.tv_sec > 600 || t.tv_usec < 0 || t.tv_usec >= 1000000) return 0;
    return (int)(t.tv_sec * 1000 + (t.tv_usec + 999) / 1000);
}

static int64_t now_ms(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) return -1;
    return (int64_t)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

static int64_t deadline(int ms)
{
    int64_t start = now_ms();
    return start < 0 ? -1 : start + ms;
}

enum operation { HANDSHAKE, READ_BYTE, WRITE_LINE };

/* Absolute timeout per handshake or complete frame, even for slow peers.
 * 整次握手或整帧共享超时，慢速输入不能延长。 */
static int transfer(struct channel *ch, enum operation op, char *buf, int n, int64_t end)
{
    for (;;) {
        int64_t now = now_ms();
        if (now < 0 || now >= end) return 0;
        ERR_clear_error();
        int result = op == HANDSHAKE ? SSL_do_handshake(ch->ssl) :
                     op == READ_BYTE ? SSL_read(ch->ssl, buf, 1) : SSL_write(ch->ssl, buf, n);
        if (result == n) {
            now = now_ms();
            return now >= 0 && now < end;
        }
        int error = SSL_get_error(ch->ssl, result);
        if (error != SSL_ERROR_WANT_READ && error != SSL_ERROR_WANT_WRITE) return 0;
        struct pollfd p = {ch->fd, error == SSL_ERROR_WANT_READ ? POLLIN : POLLOUT, 0};
        now = now_ms();
        if (now < 0 || now >= end) return 0;
        int ready = poll(&p, 1, (int)(end - now));
        if (ready < 0 && errno == EINTR) continue;
        if (ready != 1 || !(p.revents & p.events)) return 0;
    }
}

struct channel *channel_open(int fd, int is_edge, const char *dir)
{
    rejected = 0;
    if (!dir || (is_edge != 0 && is_edge != 1)) return NULL;
    int flags = fcntl(fd, F_GETFL);
    int rx = timeout_ms(fd, SO_RCVTIMEO), tx = timeout_ms(fd, SO_SNDTIMEO);
    if (flags < 0 || !rx || !tx) return NULL;
    int d = open(dir, O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC | O_RDONLY);
    if (d < 0) return NULL;
    struct channel *ch = OPENSSL_zalloc(sizeof *ch);
    if (ch) {
        ch->fd = fd;
        ch->flags = flags;
        ch->is_edge = is_edge;
        ch->send_ms = tx;
        ch->recv_ms = rx;
    }
    int ok = ch && private_mode(d, 1, NULL) && setup(ch, d);
    if (close(d) || !ok || fcntl(fd, F_SETFL, flags | O_NONBLOCK)) goto fail;
    if (is_edge) SSL_set_accept_state(ch->ssl);
    else SSL_set_connect_state(ch->ssl);
    if (!transfer(ch, HANDSHAKE, NULL, 1, deadline(rx < tx ? rx : tx)) ||
        SSL_get_verify_result(ch->ssl) != X509_V_OK || !SSL_get0_peer_certificate(ch->ssl) ||
        SSL_session_reused(ch->ssl)) goto fail;
    ch->active = 1;
    return ch;
fail:
    channel_close(ch);
    return NULL;
}

int channel_send(struct channel *ch, const char *line)
{
    if (!ch || !ch->active) return -1;
    ch->active = 0;
    size_t len = line ? strnlen(line, 129) : 0;
    if (!len || len > 128) return -1;
    char frame[129];
    for (size_t i = 0; i < len; ++i) {
        if (line[i] < ' ' || line[i] > '~') return -1;
        frame[i] = line[i];
    }
    frame[len] = '\n';
    if (!transfer(ch, WRITE_LINE, frame, (int)len + 1, deadline(ch->send_ms))) return -1;
    ch->active = 1;
    return 0;
}

int channel_recv(struct channel *ch, char *buf, size_t capacity)
{
    if (!ch || !ch->active) return -1;
    ch->active = 0;
    if (!buf || capacity < 2) return -1;
    buf[0] = 0;
    char frame[129];
    int64_t end = deadline(ch->recv_ms);
    for (size_t i = 0; i < sizeof frame; ++i) {
        if (!transfer(ch, READ_BYTE, frame + i, 1, end)) return -1;
        if (frame[i] == '\n') {
            if (!i || i >= capacity) return -1;
            memcpy(buf, frame, i);
            buf[i] = 0;
            ch->active = 1;
            return 0;
        }
        if (frame[i] < ' ' || frame[i] > '~') return -1;
    }
    return -1;
}

void channel_close(struct channel *ch)
{
    if (!ch) return;
    if (ch->active) (void)SSL_shutdown(ch->ssl);
    SSL_free(ch->ssl);
    (void)fcntl(ch->fd, F_SETFL, ch->flags);
    OPENSSL_clear_free(ch, sizeof *ch);
}
