/* Internal key record. Never send on UART. / 仅用于内部配发，禁止串口发送。 */
#ifndef PAOS_AUTONOMY_KEY_H
#define PAOS_AUTONOMY_KEY_H
#include <sodium.h>
#include <stdint.h>
#define TRUST_VERSION "PAOS-L1"
#define TRUST_SECONDS 3600
struct key_record {
    uint8_t version[8];
    uint8_t edge;
    uint8_t start[8]; /* Unix seconds, big endian / Unix 秒，大端 */
    uint8_t session[16];
    uint8_t full_pk[crypto_sign_PUBLICKEYBYTES];
    uint8_t edge_pk[crypto_sign_PUBLICKEYBYTES];
    uint8_t seed[crypto_sign_SEEDBYTES];
};
_Static_assert(sizeof(struct key_record) == 129, "unexpected key record");
#endif
