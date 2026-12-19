/* PC Live internal guest ABI / 访客系统内部接口，非外部协议 */
#ifndef PAOS_LIVE_H
#define PAOS_LIVE_H

enum page { HOME, DEVICE, TASKS, SERVICES, CONFIRM, RESULT, SYSTEM };
struct live_view {
    unsigned long long sample_id, uptime_ms, total_kib, available_kib;
    unsigned int pid, tasks;
    int model_present;
    unsigned int cpus;
    int init_present, denied;
    /* Only a complete system snapshot can report zero counts.
     * 仅完整的系统快照可以报告零计数。 */
    int system_valid;
    unsigned int interfaces, mounts, swaps;
    unsigned long long state_kib;
};

/* guest.c owns the session, samples and device descriptors.
 * 会话、采样与设备描述符由 guest.c 管理。 */
#ifdef PAOS_GUI
/* Render once. Return 0 on success, otherwise fall back to text.
 * 每次绘制一帧，失败时切回文本。 */
int pc_draw(int fb_fd, enum page page, const struct live_view *view, int zh);
#endif

#ifdef PAOS_QUERY
/* A suggests one preset. Y rechecks access. N cancels. Only READ_MEMORY
 * authorizes one snapshot. No model result can directly grant access.
 * A 提议预置问题，Y 复核权限，N 取消。仅读取许可允许采样一次。 */
enum decision { DENIED, SUGGEST_MEMORY, READ_MEMORY, CANCELLED };
enum decision pc_query(char key, int model_present, int log_fd);
#endif
#endif
