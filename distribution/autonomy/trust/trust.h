/* Fixed, isolated lamp delegation. / 固定的隔离照明委托。 */
#ifndef PAOS_AUTONOMY_TRUST_H
#define PAOS_AUTONOMY_TRUST_H
#include <stdint.h>

enum operation { DELEGATE, ACCEPT, FETCH, RESULT };
struct trust_ctx {
    uint8_t secret[64], peer[32];
    char scope[340];
    uint64_t issued;
    int role, ready;
};

/* Zero means success. Verify message AND time before new work.
 * 返回零表示成功。新操作须同时检查签名和时间。 */
int trust_load(struct trust_ctx *c, const char *path, int is_edge);
int trust_sign(const struct trust_ctx *c, enum operation op, char line[512]);
int trust_verify(const struct trust_ctx *c, enum operation op, const char *line);
int trust_valid(const struct trust_ctx *c, uint64_t unix_time);
int trust_binding(const struct trust_ctx *c, uint8_t out[32]);
void trust_clear(struct trust_ctx *c);
#endif
