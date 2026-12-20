/* One authenticated read in isolated Linux guests. / 隔离 Linux 来宾的一次认证读取。 */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <net/if.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <sys/wait.h>
#include "../../constellation/node.h"
#include "../tls/tls.h"

#ifdef __aarch64__
#define IS_EDGE 1
#define ROLE "EDGE"
#define CONSOLE "/dev/ttyAMA0"
#else
#define IS_EDGE 0
#define ROLE "FULL"
#define CONSOLE "/dev/ttyS0"
#endif
#define SENSOR "/dev/ttyAMA1"
#define FULL_IP "10.85.0.1"
#define EDGE_IP "10.85.0.2"
#define READING "RESULT 1 LUX 12"

static int console_fd = STDOUT_FILENO;

static int parse(char *args, int edge)
{
    char *save = NULL;
    int role = 0, bad = 0;
    for (char *arg = strtok_r(args, " \n\t", &save); arg; arg = strtok_r(NULL, " \n\t", &save)) {
        if (strncmp(arg, "paos.", 5)) continue;
        if (!strcmp(arg, edge ? "paos.role=edge" : "paos.role=full") && !role)
            role = 1;
        else if (!edge && !bad && !strcmp(arg, "paos.bad=1")) bad = 1;
        else return -1;
    }
    return role ? bad : -1;
}

static int options(void)
{
    char args[4096];
    int fd = open("/proc/cmdline", O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0) return -1;
    ssize_t n = read(fd, args, sizeof args);
    char extra;
    int ok = n > 0 && n < (ssize_t)sizeof args && !memchr(args, 0, (size_t)n)
        && read(fd, &extra, 1) == 0;
    close(fd);
    if (!ok) return -1;
    args[n] = 0;
    return parse(args, IS_EDGE);
}

static int address(int fd, unsigned long op, const char *addr)
{
    struct ifreq req = {.ifr_name = "eth0"};
    struct sockaddr_in value = {.sin_family = AF_INET};
    if (inet_pton(AF_INET, addr, &value.sin_addr) != 1) return -1;
    memcpy(&req.ifr_addr, &value, sizeof value);
    return ioctl(fd, op, &req);
}

static int configure(int fd)
{
    struct ifreq req = {.ifr_name = "eth0"};
    for (int i = 0; i < 50; ++i) {
        if (!ioctl(fd, SIOCGIFFLAGS, &req)) {
            if ((req.ifr_flags & IFF_LOOPBACK) ||
                address(fd, SIOCSIFADDR, IS_EDGE ? EDGE_IP : FULL_IP) ||
                address(fd, SIOCSIFNETMASK, "255.255.255.0")) return -1;
            req.ifr_flags |= IFF_UP;
            return ioctl(fd, SIOCSIFFLAGS, &req);
        }
        usleep(100000);
    }
    return -1;
}

static int timeout(int fd, int seconds)
{
    struct timeval tv = {.tv_sec = seconds};
    return setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof tv) ||
           setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof tv);
}

static int connect_once(void)
{
    struct sockaddr_in full = {.sin_family = AF_INET};
    struct sockaddr_in edge = {.sin_family = AF_INET, .sin_port = htons(8585)};
    if (inet_pton(AF_INET, FULL_IP, &full.sin_addr) != 1 ||
        inet_pton(AF_INET, EDGE_IP, &edge.sin_addr) != 1) return -1;
    int fd = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (fd < 0) return -1;
    /* The addresses constrain routing. Only mutual TLS establishes the peer.
     * 固定地址仅用于限定路由，对端身份须由双向 TLS 核验。 */
    struct sockaddr_in *local = IS_EDGE ? &edge : &full;
    if (timeout(fd, IS_EDGE ? 180 : 30) || bind(fd, (struct sockaddr *)local, sizeof *local) ||
        (IS_EDGE && listen(fd, 1)) || node_send(console_fd, ROLE " READY")) goto fail;
    if (IS_EDGE) {
        struct sockaddr_in peer = {0};
        socklen_t len = sizeof peer;
        int accepted = accept4(fd, (struct sockaddr *)&peer, &len, SOCK_CLOEXEC);
        close(fd);
        fd = accepted;
        if (fd < 0) return -1;
        if (len != sizeof peer || peer.sin_family != AF_INET ||
            peer.sin_addr.s_addr != full.sin_addr.s_addr || timeout(fd, 30)) goto fail;
    } else if (connect(fd, (struct sockaddr *)&edge, sizeof edge)) goto fail;
    return fd;
fail:
    close(fd);
    return -1;
}

static int serial(const char *path)
{
    struct termios t;
    int fd = open(path, O_RDWR | O_NOCTTY | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) return -1;
    if (!tcgetattr(fd, &t)) {
        cfmakeraw(&t);
        t.c_cflag |= CLOCAL | CREAD;
        t.c_cflag &= ~CRTSCTS;
        if (!cfsetspeed(&t, B115200) && !tcsetattr(fd, TCSAFLUSH, &t)) return fd;
    }
    close(fd);
    return -1;
}

static int read_sensor(const char *path)
{
    int fd = serial(path);
    if (fd < 0) return -1;
    char buf[64];
    int failed = node_send(console_fd, "EDGE UART") ||
        node_recv(fd, buf, sizeof buf) || strcmp(buf, "MICRO READY lux.read lamp.set") ||
        node_send(console_fd, "EDGE SENSOR READY") || node_send(fd, "POLL 1") ||
        node_recv(fd, buf, sizeof buf) || strcmp(buf, "LUX 1 12");
    close(fd);
    return failed;
}

static int sensor(void)
{
    return read_sensor(SENSOR);
}

enum outcome { BLOCKED, TLS_REJECT, PEER_REJECT, DENIED, SUCCESS };

static enum outcome exchange(struct channel *c, int edge, int bad, int (*sample)(void))
{
    char buf[129];
    if (edge) {
        if (channel_send(c, "READY 1") || node_send(console_fd, "EDGE AUTH") ||
            channel_recv(c, buf, sizeof buf)) return BLOCKED;
        /* Never open the sensor UART before checking the exact delegated capability.
         * 未核对唯一授权的读取操作前，不得打开传感器串口。 */
        if (strcmp(buf, "READ 1 LUX"))
            return channel_send(c, "DENY") ? BLOCKED : DENIED;
        if (sample() || channel_send(c, READING)) return BLOCKED;
        return SUCCESS;
    }
    /* Wait for the server's application-level acceptance before sending a command.
     * 收到服务端应用层确认后才发送命令。 */
    if (channel_recv(c, buf, sizeof buf) || strcmp(buf, "READY 1")) return TLS_REJECT;
    if (node_send(console_fd, "FULL AUTH") || channel_send(c, bad ? "SET 1 ON" : "READ 1 LUX") ||
        channel_recv(c, buf, sizeof buf)) return BLOCKED;
    if (bad) return !strcmp(buf, "DENY") ? DENIED : BLOCKED;
    return !strcmp(buf, READING) ? SUCCESS : BLOCKED;
}

static enum outcome run(int bad)
{
    int fd = connect_once();
    if (fd < 0) return BLOCKED;
    struct channel *c = channel_open(fd, IS_EDGE, "/identity");
    enum outcome out;
    if (!c) out = channel_peer_rejected() ? PEER_REJECT : TLS_REJECT;
    else {
        out = exchange(c, IS_EDGE, bad, sensor);
        channel_close(c);
    }
    close(fd);
    return out;
}

static void worker(void)
{
    signal(SIGPIPE, SIG_IGN);
    alarm(300);
    int bad = options();
    int net = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC, 0);
    if (bad < 0 || net < 0 || configure(net) || close(net) ||
        (IS_EDGE && (chmod(SENSOR, 0600) || chown(SENSOR, 65534, 65534))) ||
        setgroups(0, NULL) || setgid(65534) || setuid(65534) ||
        prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) || time(NULL) < 1577836800)
        _exit(BLOCKED);
    _exit(run(bad));
}

int main(void)
{
    if (getpid() != 1) return 1;
    if (mount("devtmpfs", "/dev", "devtmpfs", MS_NOSUID | MS_NOEXEC, NULL))
        for (;;) pause();
    console_fd = serial(CONSOLE);
    if (console_fd < 0) for (;;) pause();
    enum outcome out = BLOCKED;
    if (write(console_fd, "\n", 1) == 1 &&
        !mount("proc", "/proc", "proc", MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL)) {
        pid_t pid = fork();
        if (!pid) worker();
        int status;
        if (pid > 0 && waitpid(pid, &status, 0) == pid && WIFEXITED(status)
            && WEXITSTATUS(status) <= SUCCESS)
            out = WEXITSTATUS(status);
    }
    const char *markers[] = {"BLOCKED", "TLS REJECT", "PEER REJECT", "DENY", READING};
    node_send(console_fd, ROLE " %s", markers[out]);
    close(console_fd);
    for (;;) pause();
}
