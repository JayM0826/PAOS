/* Read-only Pi 3B status on the local PL011 console.
 * 树莓派 3B 本机 PL011 串口，只读状态查询。 */
#define _GNU_SOURCE
#include <fcntl.h>
#include <grp.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/sysinfo.h>
#include <termios.h>
#include <unistd.h>

static bool exact(const char *path, const char *want, size_t size)
{
    char data[64];
    int fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) return false;
    ssize_t n = read(fd, data, sizeof data);
    close(fd);
    return n >= 0 && (size_t)n == size && memcmp(data, want, size) == 0;
}

static bool board(void)
{
    static const char compatible[] = "raspberrypi,3-model-b\0brcm,bcm2837";
    return exact("/sys/firmware/devicetree/base/compatible", compatible, sizeof compatible)
        && !access("/sys/class/tty/ttyAMA0", F_OK);
}

static bool capable(void)
{
    struct sysinfo info;
    return board()
        && !access("/sys/block/mmcblk0", F_OK)
        && exact("/sys/devices/system/cpu/online", "0-3\n", 4)
        && !sysinfo(&info) && info.totalram * info.mem_unit >= 512UL * 1024 * 1024;
}

static void status(void)
{
    if (mount("sysfs", "/sys", "sysfs", MS_RDONLY | MS_NODEV | MS_NOSUID | MS_NOEXEC, NULL)
        || setgroups(0, NULL) || setgid(1101) || setuid(1101)
        || prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) || !board()) {
        puts("PAOS INCOMPATIBLE");
        return;
    }
    for (int i = 0; i < 30 && !capable(); ++i) usleep(100000);
    if (!capable()) {
        puts("PAOS UNAVAILABLE");
        return;
    }
    puts("PAOS STATUS READY");
    int next = 1;
    for (int attempt = 0; attempt < 16; ++attempt) {
        /* Fixed grammar, no shell or device commands. / 固定语法，不解释脚本或设备命令。 */
        char line[16], expected[] = "STATUS 1";
        expected[7] = (char)('0' + next);
        size_t n = 0;
        while (n < sizeof line && read(STDIN_FILENO, &line[n], 1) == 1) {
            if (line[n++] == '\n') break;
        }
        if (!n || line[n - 1] != '\n') break;
        if (n == 4 && !memcmp(line, "END\n", 4)) break;
        if (n != sizeof expected || memcmp(line, expected, sizeof expected - 1)) {
            puts("DENY");
            continue;
        }
        if (!capable()) {
            puts("PAOS UNAVAILABLE");
            return;
        }
        printf("PAOS STATUS %d PI3B PL011 MMC CPU4 RAM512+\n", next++);
        if (next > 8) break;
    }
    puts("PAOS STATUS END");
}

int main(void)
{
    if (getpid() != 1) return 1;
    if (mount("devtmpfs", "/dev", "devtmpfs", MS_NOSUID | MS_NOEXEC, NULL))
        for (;;) pause();
    int fd = open("/dev/ttyAMA0", O_RDWR | O_NOCTTY | O_NOFOLLOW);
    if (fd < 0 || dup2(fd, STDIN_FILENO) < 0 || dup2(fd, STDOUT_FILENO) < 0)
        for (;;) pause();
    if (fd > STDOUT_FILENO) close(fd);
    struct termios tty;
    if (tcgetattr(STDIN_FILENO, &tty)) for (;;) pause();
    cfmakeraw(&tty);
    if (tcsetattr(STDIN_FILENO, TCSAFLUSH, &tty)) for (;;) pause();
    setvbuf(stdout, NULL, _IONBF, 0);
    puts("");
    status();
    tcdrain(STDOUT_FILENO);
    for (;;) pause();
}
