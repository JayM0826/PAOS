/* Minimal read-only PID 1 for one board. / 单板只读诊断。 */
#define _GNU_SOURCE
#include <fcntl.h>
#include <grp.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <termios.h>
#include <unistd.h>

static bool compatible(void)
{
    static const char expected[] = "raspberrypi,3-model-b\0brcm,bcm2837";
    char value[sizeof expected + 1];
    int fd = open("/sys/firmware/devicetree/base/compatible", O_RDONLY | O_CLOEXEC);
    if (fd < 0) return false;
    ssize_t n = read(fd, value, sizeof value);
    close(fd);
    return n == sizeof expected && !memcmp(value, expected, sizeof expected);
}

static void report(void)
{
    const unsigned long flags = MS_RDONLY | MS_NODEV | MS_NOSUID | MS_NOEXEC;
    if (mount("sysfs", "/sys", "sysfs", flags, NULL) ||
        setgroups(0, NULL) || setgid(1101) || setuid(1101) ||
        prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) || !compatible() ||
        access("/sys/class/tty/ttyAMA0", F_OK)) {
        puts("PAOS BOARD DENY");
        return;
    }
    /* Only fixed labels leave the board. No storage open, ID or serial number.
     * 仅输出固定标签，不打开块设备或读取编号。 */
    puts("PAOS BOARD pi3b ttyAMA0");
    for (int i = 0; i < 30 && access("/sys/block/mmcblk0", F_OK); ++i)
        usleep(100000);
    puts(!access("/sys/block/mmcblk0", F_OK) ? "PAOS MMC seen" : "PAOS MMC unknown");
    puts("PAOS PROBE DONE");
}

int main(void)
{
    if (getpid() != 1) return 1;
    if (mount("devtmpfs", "/dev", "devtmpfs", MS_NOSUID | MS_NOEXEC, NULL))
        for (;;) pause();
    int fd = open("/dev/ttyAMA0", O_WRONLY | O_NOCTTY);
    if (fd < 0 || dup2(fd, STDOUT_FILENO) < 0)
        for (;;) pause();
    if (fd != STDOUT_FILENO) close(fd);
    struct termios tty;
    if (tcgetattr(STDOUT_FILENO, &tty)) for (;;) pause();
    cfmakeraw(&tty);
    if (tcsetattr(STDOUT_FILENO, TCSANOW, &tty)) for (;;) pause();
    puts("");
    report();
    fflush(stdout);
    for (;;) pause();
}
