/* A fixed UI launcher and a boot-scoped, unprivileged query service.
 * 固定前端启动器与独立的低权查询服务，额度在本次开机内持续有效。 */
#define _GNU_SOURCE
#define PAOS_QUERY_SERVICE
#include "live.h"
#include "session.h"
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <limits.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <unistd.h>

/* The controller never opens a VT or reads the keyboard. It hands a new
 * anonymous connection to the same worker before launching each front end.
 * 控制器不占用终端，不读键盘。每次启动前将新的匿名连接交给常驻服务。 */
union rights {
    struct cmsghdr align;
    unsigned char data[CMSG_SPACE(sizeof(int))];
};

static int transfer(int control, int fd)
{
    char tag = 's';
    struct iovec part = {&tag, 1};
    union rights buffer = {0};
    struct msghdr msg = {.msg_iov = &part, .msg_iovlen = 1,
                         .msg_control = buffer.data, .msg_controllen = sizeof buffer.data};
    struct cmsghdr *header = CMSG_FIRSTHDR(&msg);
    if (fd >= 0) {
        header->cmsg_level = SOL_SOCKET;
        header->cmsg_type = SCM_RIGHTS;
        header->cmsg_len = CMSG_LEN(sizeof fd);
        memcpy(CMSG_DATA(header), &fd, sizeof fd);
        return sendmsg(control, &msg, MSG_NOSIGNAL) == 1 ? 0 : -1;
    }
    if (recvmsg(control, &msg, MSG_CMSG_CLOEXEC) != 1 || tag != 's' ||
        msg.msg_flags & (MSG_TRUNC | MSG_CTRUNC) || !CMSG_FIRSTHDR(&msg) ||
        header->cmsg_level != SOL_SOCKET || header->cmsg_type != SCM_RIGHTS ||
        header->cmsg_len != CMSG_LEN(sizeof fd))
        return -1;
    memcpy(&fd, CMSG_DATA(header), sizeof fd);
    return fd;
}

static void serve(int fd)
{
    int pending = 0;
    for (;;) {
        int key = session_byte(fd, -1);
        if (key != 'a' && key != 'y' && key != 'n')
            break;
        unsigned char answer = pc_query((char)key, !access("/bin/paos", X_OK), STDERR_FILENO);
        pending = answer == SUGGEST_MEMORY;
        if (send(fd, &answer, 1, MSG_NOSIGNAL) != 1)
            break;
    }
    /* Death, malformed input and EOF cannot carry a grant into the next UI.
     * 前端崩溃、非法输入或断开连接时撤销未决请求，不复用授权。 */
    if (pending)
        pc_query('n', 0, STDERR_FILENO);
}

static int worker(int control, pid_t parent)
{
    if (setgroups(0, NULL) || setresgid(1101, 1101, 1101) ||
        setresuid(1101, 1101, 1101) || prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) ||
        prctl(PR_SET_PDEATHSIG, SIGKILL) || getppid() != parent)
        return 1;
    if (write(STDERR_FILENO, "\n", 1) != 1) {
        int sink = open("/dev/null", O_WRONLY | O_CLOEXEC | O_NOFOLLOW);
        if (sink < 0 || dup2(sink, STDERR_FILENO) != STDERR_FILENO)
            return 1;
        close(sink);
    }
    for (unsigned generation = 1; generation; ++generation) {
        int fd = transfer(control, -1);
        if (fd < 0)
            return 1;
        if (generation > 1)
            dprintf(STDERR_FILENO, "PC SESSION pid=%d generation=%u\n", getpid(), generation);
        if (send(control, "r", 1, MSG_NOSIGNAL) != 1)
            return 1;
        serve(fd);
        close(fd);
    }
    return 1;
}

static int endpoint(int *control)
{
    int pair[2];
    if (socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, pair))
        return -1;
    if (*control >= 0 && (transfer(*control, pair[1]) || session_byte(*control, 8000) != 'r')) {
        close(*control);
        *control = -1;
        dprintf(STDERR_FILENO, "PC SESSION unavailable\n");
    }
    close(pair[1]); /* No worker means a disconnected channel, never a fresh budget. */
    return pair[0];
}

static int outcome(int status, int notice)
{
    char bytes[2];
    if (!WIFEXITED(status) || read(notice, bytes, sizeof bytes) != 1)
        return 1;
    if (WEXITSTATUS(status) == SESSION_OFF && bytes[0] == 'q')
        return SESSION_OFF;
    if (WEXITSTATUS(status) == SESSION_RESTART && bytes[0] == 'x')
        return SESSION_RESTART;
    return 1;
}

static int launch(int *control, int text)
{
    int notice[2], channel = endpoint(control);
    if (channel < 0)
        return 1;
    if (pipe2(notice, O_CLOEXEC | O_NONBLOCK)) {
        close(channel);
        return 1;
    }
    pid_t pid = fork();
    if (!pid) {
        char *const argv[] = {"/bin/guest", NULL};
        char *const env[] = {"PATH=/bin", "HOME=/state", text ? "PAOS_UI_TEXT=1" : NULL, NULL};
        if (dup2(channel, SESSION_REQUEST) < 0 || dup2(notice[1], SESSION_EXIT) < 0 ||
            fcntl(SESSION_REQUEST, F_SETFD, 0) || fcntl(SESSION_EXIT, F_SETFD, 0) ||
            close_range(5, UINT_MAX, 0))
            _exit(126);
        execve(argv[0], argv, env);
        _exit(127);
    }
    close(channel);
    close(notice[1]);
    int result = 1;
    if (pid > 0) {
        int status;
        pid_t done;
        do {
            done = waitpid(pid, &status, 0);
        } while (done < 0 && errno == EINTR);
        if (done == pid)
            result = outcome(status, notice[0]);
    }
    close(notice[0]);
    return result;
}

int main(void)
{
    if (getppid() != 1 || geteuid() || close_range(3, UINT_MAX, 0))
        return 1;
    int control = -1, sockets[2];
    pid_t service = -1, parent = getpid();
    if (!getenv("PAOS_UI_RECOVERY") &&
        !socketpair(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0, sockets)) {
        service = fork();
        if (!service) {
            close(sockets[0]);
            return worker(sockets[1], parent);
        }
        close(sockets[1]);
        if (service > 0)
            control = sockets[0];
        else
            close(sockets[0]);
    }
    int text = control < 0;
    for (;;) {
        int action = launch(&control, text);
        if (action == SESSION_OFF)
            break;
        text = action != SESSION_RESTART;
        if (text)
            dprintf(STDERR_FILENO, "PC GUEST RETRY\n");
        sleep(1);
    }
    if (service > 0) {
        kill(service, SIGTERM);
        while (waitpid(service, NULL, 0) < 0 && errno == EINTR) {}
    }
    return SESSION_OFF;
}
