/* One private lab disk, one delegated task. / 单个受信实验盘只承载一项委托。 */
#ifndef PAOS_AUTONOMY_JOURNAL_H
#define PAOS_AUTONOMY_JOURNAL_H

#include <stdint.h>

enum phase { EMPTY, ACCEPTED, FENCED, DONE };

struct journal {
    int fd;
    enum phase current;
    uint8_t key[32], binding[32];
    int ready, awaiting_ack;
};

/* Caller owns fd exclusively. Stop on any error and wipe the context on exit.
 * 调用者独占文件描述符。任意错误均须停止，退出时清除上下文。 */
int journal_open(struct journal *j, int fd, const char *key_path, const uint8_t binding[32]);
int journal_read(struct journal *j, enum phase *p);
int journal_advance(struct journal *j, enum phase next);

#endif
