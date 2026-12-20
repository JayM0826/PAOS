/* Single-owner connected stream. The caller ignores SIGPIPE and sets nonzero
 * SO_RCVTIMEO and SO_SNDTIMEO. The caller always retains ownership of fd.
 * 已连接的独占套接字。调用方忽略 SIGPIPE，设置非零收发超时并负责关闭 fd。 */
#ifndef PAOS_LINK_TLS_H
#define PAOS_LINK_TLS_H
#include <stddef.h>

struct channel;

/* 0 = Full client, 1 = Edge server. NULL on rejection. / 拒绝时返回 NULL。 */
struct channel *channel_open(int fd, int is_edge, const char *dir);

/* Last local verification error in this thread. / 本线程上次握手的本地证书拒绝。 */
int channel_peer_rejected(void);

/* One printable ASCII line (1..128 bytes). LF is internal to the channel.
 * Success 0. After -1 only close is allowed.
 * 单行 1 至 128 个可打印 ASCII 字节，通道处理 LF。成功返回 0，失败后仅可关闭。 */
int channel_send(struct channel *channel, const char *line);
int channel_recv(struct channel *channel, char *buf, size_t capacity);
void channel_close(struct channel *channel);
#endif
