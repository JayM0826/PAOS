/* No envelope or private record is written to stdout.
 * 测试不向标准输出写入消息或身份记录。 */
#include "trust.h"
#include <sodium.h>
#include <stdio.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "failed at %d\n", __LINE__); return 1; } } while (0)

static int exercise(struct trust_ctx *full, struct trust_ctx *edge, struct trust_ctx *other) {
    uint8_t a[32], b[32], c[32];
    CHECK(!trust_binding(full, a) && !trust_binding(edge, b) && !trust_binding(other, c));
    CHECK(!memcmp(a, b, 32) && memcmp(a, c, 32));
    CHECK(!trust_valid(edge, full->issued));
    CHECK(!trust_valid(edge, full->issued + 3599));
    CHECK(trust_valid(edge, full->issued - 1));
    CHECK(trust_valid(edge, full->issued + 3600));
    CHECK(trust_valid(edge, UINT64_MAX));

    const char *names[] = {"DELEGATE ", "ACCEPT ", "FETCH ", "RESULT "};
    for (int op = DELEGATE; op <= RESULT; ++op) {
        char line[512], copy[512];
        int from_edge = op == ACCEPT || op == RESULT;
        struct trust_ctx *sender = from_edge ? edge : full;
        struct trust_ctx *receiver = from_edge ? full : edge;
        CHECK(trust_sign(receiver, op, copy) && !copy[0]);
        CHECK(!trust_sign(sender, op, line));
        size_t n = strlen(line), prefix = strlen(names[op]);
        CHECK(!strncmp(line, names[op], prefix) && n - prefix <= 500);
        CHECK(!trust_verify(receiver, op, line));
        CHECK(trust_verify(receiver, op ^ 2, line));
        CHECK(trust_verify(sender, op, line));
        CHECK(trust_verify(other, op, line));
        const char *space = strrchr(line, ' ');
        CHECK(space && strlen(space + 1) == 128);
        uint8_t sig[crypto_sign_BYTES];
        CHECK(!sodium_hex2bin(sig, sizeof sig, space + 1, 128, NULL, NULL, NULL));
        CHECK(!crypto_sign_verify_detached(sig, (const uint8_t *)line, space - line, receiver->peer));

        strcpy(copy, line);
        for (size_t i = 0; i < n; i++) {
            copy[i] = copy[i] == '0' ? '1' : '0';
            CHECK(trust_verify(receiver, op, copy));
            copy[i] = line[i];
        }
        for (size_t i = 0; i < n; i++) {
            copy[i] = 0;
            CHECK(trust_verify(receiver, op, copy));
            copy[i] = line[i];
        }
        copy[n] = ' ';
        copy[n + 1] = 0;
        CHECK(trust_verify(receiver, op, copy));
        memset(copy, '0', sizeof copy);
        CHECK(trust_verify(receiver, op, copy));
    }

    /* A valid signature from the right peer cannot broaden local policy.
     * 即便是已知签发方的有效签名，也不能扩大接收端的本地权限。 */
    const char *claims[] = {"lab80", "operator", "epoch=1", "task=1", "simulated-lamp.v1",
                            "limit=1", "lux<30", "session=", "nbf=", "exp=", "full=", "edge="};
    char signed_line[512];
    for (size_t i = 0; i < sizeof claims / sizeof *claims; i++) {
        struct trust_ctx mismatch = *full;
        char *p = strstr(mismatch.scope, claims[i]);
        CHECK(p != NULL);
        *p = 'X';
        CHECK(!trust_sign(&mismatch, DELEGATE, signed_line));
        CHECK(trust_verify(edge, DELEGATE, signed_line));
        trust_clear(&mismatch);
    }
    CHECK(trust_sign(full, (enum operation)-1, signed_line));
    CHECK(trust_verify(full, (enum operation)4, ""));
    return 0;
}

int main(int argc, char **argv) {
    struct trust_ctx full, edge, other;
    if (argc == 2) {
        int result = trust_load(&full, argv[1], 0) != 0;
        trust_clear(&full);
        return result;
    }
    CHECK(argc == 4);
    CHECK(!trust_load(&full, argv[1], 0));
    CHECK(!trust_load(&edge, argv[2], 1));
    CHECK(!trust_load(&other, argv[3], 1));
    CHECK(!exercise(&full, &edge, &other));
    CHECK(trust_load(&full, argv[1], 1));
    CHECK(sodium_is_zero((uint8_t *)&full, sizeof full));
    CHECK(trust_valid(&full, edge.issued));
    trust_clear(&edge);
    trust_clear(&other);
    CHECK(sodium_is_zero((uint8_t *)&edge, sizeof edge));
    return 0;
}
