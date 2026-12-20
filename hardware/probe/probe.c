/* Full board observer. Emit only fixed categories, never raw device values.
 * Full 板级观察器。只输出预定枚举，不回显设备属性原文。 */
#define _GNU_SOURCE
#include <dirent.h>
#include <fcntl.h>
#include <grp.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <termios.h>
#include <unistd.h>

enum item { EFI, FB, DISPLAY, XHCI, AHCI, NVME, STORAGE, KEYBOARD, INPUT, COUNT };
static const char *const labels[COUNT] = {
    "UEFI 64-bit", "EFI framebuffer", "PCI display", "xHCI controller",
    "AHCI controller", "NVMe controller", "USB storage interface",
    "USB boot keyboard", "USB input event device",
};

static bool matches(int dir, const char *file, const char *value)
{
    int fd = openat(dir, file, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0) return false;
    char field[32];
    ssize_t n = read(fd, field, sizeof field);
    close(fd);
    return n == (ssize_t)strlen(value) && !memcmp(field, value, (size_t)n);
}

enum bus { PCI, USB, EVENT };

static void scan(enum bus bus, const char *path, bool seen[COUNT])
{
    DIR *dir = opendir(path);
    if (!dir) return;
    for (unsigned i = 0; i < 512; ++i) {
        struct dirent *ent = readdir(dir);
        if (!ent) break;
        if (ent->d_name[0] == '.') continue;
        if (bus == EVENT && strncmp(ent->d_name, "event", 5)) continue;
        if (bus == USB && !strchr(ent->d_name, ':')) continue;
        int d = openat(dirfd(dir), ent->d_name, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
        if (d < 0) continue;
        if (bus == PCI) {
            seen[DISPLAY] |= matches(d, "class", "0x030000\n") ||
                             matches(d, "class", "0x030200\n") ||
                             matches(d, "class", "0x038000\n");
            seen[XHCI] |= matches(d, "class", "0x0c0330\n");
            seen[AHCI] |= matches(d, "class", "0x010601\n");
            seen[NVME] |= matches(d, "class", "0x010802\n");
        } else if (bus == USB) {
            seen[STORAGE] |= matches(d, "bInterfaceClass", "08\n");
            seen[KEYBOARD] |= matches(d, "bInterfaceClass", "03\n") &&
                              matches(d, "bInterfaceSubClass", "01\n") &&
                              matches(d, "bInterfaceProtocol", "01\n");
        } else {
            seen[INPUT] |= matches(d, "device/id/bustype", "0003\n");
        }
        close(d);
    }
    closedir(dir);
}

static void report(int serial, int screen)
{
    bool seen[COUNT] = {false};
    seen[EFI] = matches(AT_FDCWD, "firmware/efi/fw_platform_size", "64\n");
    seen[FB] = matches(AT_FDCWD, "class/graphics/fb0/name", "EFI VGA\n");
    scan(PCI, "bus/pci/devices", seen);
    scan(USB, "bus/usb/devices", seen);
    scan(EVENT, "class/input", seen);
    bool written = false;
    if (screen >= 0) {
        written = dprintf(screen, "\033[2J\033[H\033[1;36m  PAOS    /    FULL"
                          "\033[0m     Hardware observation     x86-64\n\n") > 0;
        for (unsigned i = 0; i < COUNT; ++i)
            written &= dprintf(screen, "  %-26s  %s\n", labels[i],
                               seen[i] ? "\033[32mseen\033[0m" : "unconfirmed") > 0;
        written &= dprintf(screen, "\n  Controller presence only. Physical tests pending.\n"
                           "  Linux block and network layers omitted. RAM only.\n") > 0;
    }
    if (serial >= 0)
        dprintf(serial, "\nPAOS_PROBE_1 efi64=%d fb=%d display=%d xhci=%d ahci=%d nvme=%d"
                " storage=%d keyboard=%d input=%d tty=%d\n",
                seen[EFI], seen[FB], seen[DISPLAY], seen[XHCI], seen[AHCI],
                seen[NVME], seen[STORAGE], seen[KEYBOARD], seen[INPUT], written);
}

#ifdef PROBE_HOST_TEST
int main(void)
{
    report(STDOUT_FILENO, STDERR_FILENO);
    return 0;
}
#else
static int uart(void)
{
    int fd = open("/dev/ttyS0", O_WRONLY | O_NOCTTY | O_NONBLOCK);
    if (fd < 0) return -1;
    struct termios t;
    if (tcgetattr(fd, &t)) goto failed;
    cfmakeraw(&t);
    t.c_cflag |= CLOCAL;
    t.c_cflag &= ~CRTSCTS;
    if (cfsetspeed(&t, B115200) || tcsetattr(fd, TCSANOW, &t)) goto failed;
    return fd;
failed:
    close(fd);
    return -1;
}

static void observe(void)
{
    unsigned long ro = MS_RDONLY | MS_NOSUID | MS_NOEXEC;
    if (mount("devtmpfs", "/dev", "devtmpfs", ro, NULL) ||
        mount("sysfs", "/sys", "sysfs", ro | MS_NODEV, NULL) || chdir("/sys"))
        return;
    int screen = open("/dev/tty1", O_WRONLY | O_NOCTTY);
    int serial = uart();
    pid_t child = fork();
    if (!child) {
        if (setgroups(0, NULL) || setgid(65534) || setuid(65534) ||
            prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)) _exit(1);
        alarm(15);
        sleep(3);
        report(serial, screen);
        if (serial >= 0) tcdrain(serial);
        _exit(0);
    }
    if (screen >= 0) close(screen);
    if (serial >= 0) close(serial);
    if (child > 0) waitpid(child, NULL, 0);
}

int main(void)
{
    if (getpid() != 1) return 1;
    observe();
    for (;;) pause();
}
#endif
