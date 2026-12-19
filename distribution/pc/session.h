/* Private to the fixed, trusted Live binaries. No listener or external API.
 * 仅供固定的 Live 系统程序使用，不监听外部请求。 */
#ifndef PAOS_LIVE_SESSION_H
#define PAOS_LIVE_SESSION_H

enum { SESSION_REQUEST = 3, SESSION_EXIT = 4, SESSION_OFF = 64, SESSION_RESTART = 65 };

#if defined(PAOS_SESSION) || defined(PAOS_QUERY_SERVICE)
#include <poll.h>
#include <sys/socket.h>

/* Exactly one packet of one byte. A truncated packet is never a command.
 * 只接收恰好一个字节的消息，不把截断内容当作命令。 */
static inline int session_byte(int fd, int timeout)
{
    struct pollfd p = {.fd = fd, .events = POLLIN};
    unsigned char value;
    return poll(&p, 1, timeout) == 1 && (p.revents & POLLIN) &&
           recv(fd, &value, 1, MSG_TRUNC) == 1 ? (int)value : -1;
}
#endif
#endif
