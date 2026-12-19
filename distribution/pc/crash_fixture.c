/* Linked only into the disposable crash test image. No runtime switch.
 * 仅链接到一次性故障测试镜像。正式镜像没有故障触发开关。 */
#include "live.h"
#include <signal.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <unistd.h>

int __real_pc_draw(int, enum page, const struct live_view *, int);
pid_t __real_waitpid(pid_t, int *, int);

int __wrap_pc_draw(int fb, enum page page, const struct live_view *v, int zh)
{
    int result = __real_pc_draw(fb, page, v, zh);
    if (result || page != DEVICE || v->sample_id != 1)
        return result;

    /* Signal only the renderer, after it drew the real page without privileges. */
    static const char marker[] = "PC TEST RENDER SIGBUS\n";
    if (getppid() != (pid_t)v->pid || getuid() != 1101 || geteuid() != 1101 ||
        getgid() != 1101 || getegid() != 1101 || getgroups(0, NULL) != 0 ||
        prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0) != 1 ||
        write(STDERR_FILENO, marker, sizeof marker - 1) != (ssize_t)sizeof marker - 1)
        return -1;
    raise(SIGBUS);
    return -1;  /* An ignored or blocked signal cannot produce a successful reap. */
}

pid_t __wrap_waitpid(pid_t pid, int *status, int options)
{
    pid_t done = __real_waitpid(pid, status, options);
    if (pid > 0 && done == pid && status && WIFSIGNALED(*status) && WTERMSIG(*status) == SIGBUS) {
        static const char marker[] = "PC TEST REAP SIGBUS\n";
        if (write(STDERR_FILENO, marker, sizeof marker - 1) != (ssize_t)sizeof marker - 1)
            _exit(1);
    }
    return done;
}
