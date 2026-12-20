/* Only reuse the bounded bus scanner, labels and UART from the lab observer.
 * 复用只读总线观察器、类别名与串口配置。链接时去除旧入口与报告函数。 */
#define main unused_lab_entry
#include "../../probe/probe.c"
#undef main
#include <linux/input.h>
#include <linux/kd.h>
#include <poll.h>
#include <sys/ioctl.h>
#include <time.h>

enum status { MISSING, NODE, DEVICE, USB_INPUT, KEY_BITS, READY };
static enum status controls;
enum page { SUMMARY, GUIDE, CONFIRM, STOPPED, NO_KEYS };
static const char *const names[] = {"summary", "guide", "confirm", "stopped", "no_keys"};

static enum page next(enum page current, unsigned code)
{
    if (current == STOPPED || current == NO_KEYS) return current;
    if (current == CONFIRM) {
        if (code == KEY_Y) return STOPPED;
        if (code == KEY_N) return SUMMARY;
        return current;
    }
    if (code == KEY_H) return GUIDE;
    if (code == KEY_Q) return CONFIRM;
    if (code == KEY_R) return SUMMARY;
    return current;
}

static void draw(int screen, int serial, enum page page)
{
    bool seen[COUNT] = {false};
    bool survey = page == SUMMARY || page == NO_KEYS;
    bool ok = screen >= 0 &&
        dprintf(screen, "\033[0m\033[2J\033[H\033[?25l\n"
                "  \033[1;37;44m  PAOS  /  FULL  \033[0m   "
                "\033[1;33mBENCH CANDIDATE\033[0m   x86-64   UNSIGNED\n\n") > 0;
    if (survey) {
        seen[EFI] = matches(AT_FDCWD, "firmware/efi/fw_platform_size", "64\n");
        seen[FB] = matches(AT_FDCWD, "class/graphics/fb0/name", "EFI VGA\n");
        scan(PCI, "bus/pci/devices", seen);
        scan(USB, "bus/usb/devices", seen);
        scan(EVENT, "class/input", seen);
        ok &= dprintf(screen, "  \033[1;36m01   HARDWARE OVERVIEW\033[0m\n\n") > 0;
        for (unsigned i = 0; i < COUNT; ++i)
            ok &= dprintf(screen, "       %-26s  %s\n", labels[i],
                          seen[i] ? "\033[32mseen\033[0m" : "unconfirmed") > 0;
        ok &= dprintf(screen, "\n  Controller presence only. No physical qualification.\n"
                      "  RAM only   /   No Linux block or network layer\n\n%s",
                      page == NO_KEYS ?
                      "  \033[1;33mNO USB CONTROLS\033[0m   Observer stopped. Follow recovery plan.\n" :
                      "  \033[1;36m[R]\033[0m Rescan     \033[1;36m[H]\033[0m Guide"
                      "     \033[1;36m[Q]\033[0m Stop observer\n") > 0;
    } else if (page == GUIDE) {
        ok &= dprintf(screen, "  \033[1;36m02   READING THE REPORT\033[0m\n\n"
                      "       Seen          Matching firmware or bus category\n"
                      "       Unconfirmed   Absent, late or unrecognized\n\n"
                      "  A controller match does not test a disk or GPU.\n"
                      "  Rescan after USB enumeration. No pairing or writes.\n"
                      "  COM1 reports categories and page names only.\n\n"
                      "  Stop ends observation and leaves this machine on.\n"
                      "  Use the approved recovery plan before changing media.\n\n"
                      "  [R] Rescan     [Q] Stop observer\n") > 0;
    } else if (page == CONFIRM) {
        ok &= dprintf(screen, "  \033[1;33mSTOP OBSERVATION?\033[0m\n\n"
                      "  The observer cannot resume. Power stays on.\n\n"
                      "  [Y] Stop     [N] Return to overview\n") > 0;
    } else {
        ok &= dprintf(screen, "  \033[1;36mOBSERVER STOPPED\033[0m\n\n"
                      "  The machine is still on. No automatic reboot.\n"
                      "  Follow the approved recovery plan.\n") > 0;
    }
    if (serial < 0) return;
    dprintf(serial, "\nPAOS_BENCH_1 page=%s tty=%d", names[page], ok);
    if (survey) {
        dprintf(serial, " efi64=%d fb=%d display=%d xhci=%d ahci=%d nvme=%d"
                " storage=%d keyboard=%d input=%d", seen[EFI], seen[FB], seen[DISPLAY],
                seen[XHCI], seen[AHCI], seen[NVME], seen[STORAGE], seen[KEYBOARD], seen[INPUT]);
    }
    if (page == NO_KEYS) dprintf(serial, " controls=%d", controls);
    dprintf(serial, "\n");
}

static bool pressed(struct input_event event)
{
    return event.type == EV_KEY && event.value == 1;
}

#ifdef BENCH_TEST
/* Synthetic events only. / 仅接收合成事件。 */
int main(void)
{
    enum page page = SUMMARY;
    draw(STDERR_FILENO, STDOUT_FILENO, page);
    struct input_event event = {0};
    while (scanf("%hu %hu %d", &event.type, &event.code, &event.value) == 3) {
        if (!pressed(event)) continue;
        enum page target = next(page, event.code);
        if (page != target || (page == SUMMARY && event.code == KEY_R))
            draw(STDERR_FILENO, STDOUT_FILENO, target);
        page = target;
    }
    return 0;
}
#else
static void mark(enum status stage)
{
    if (controls < stage) controls = stage;
}

static int keyboard(void)
{
    const unsigned keys[] = {KEY_Q, KEY_R, KEY_H, KEY_Y, KEY_N};
    for (unsigned i = 0; i < 64; ++i) {
        char name[32];
        snprintf(name, sizeof name, "/dev/input/event%u", i);
        int fd = open(name, O_RDONLY | O_NONBLOCK | O_NOFOLLOW | O_CLOEXEC);
        if (fd < 0) continue;
        struct input_id id;
        unsigned char bits[KEY_MAX / 8 + 1] = {0};
        mark(NODE);
        bool ok = !ioctl(fd, EVIOCGID, &id);
        if (ok) mark(DEVICE);
        ok = ok && id.bustype == BUS_USB;
        if (ok) mark(USB_INPUT);
        ok = ok && ioctl(fd, EVIOCGBIT(EV_KEY, sizeof bits), bits) > 0;
        if (ok) mark(KEY_BITS);
        for (unsigned j = 0; j < sizeof keys / sizeof keys[0]; ++j)
            if (!(bits[keys[j] / 8] & (1u << (keys[j] % 8)))) ok = false;
        if (ok) {
            mark(READY);
            return fd;
        }
        close(fd);
    }
    return -1;
}

static void session(int keys, int screen, int serial)
{
    enum page page = keys >= 0 ? SUMMARY : NO_KEYS;
    draw(screen, serial, page);
    if (page == NO_KEYS) return;
    struct timespec start, now;
    if (clock_gettime(CLOCK_MONOTONIC, &start)) goto stop;
    for (unsigned n = 0; n < 4096; ++n) {
        if (clock_gettime(CLOCK_MONOTONIC, &now)) break;
        long left = 300 - (now.tv_sec - start.tv_sec);
        struct pollfd input = {.fd = keys, .events = POLLIN};
        if (left <= 0 || poll(&input, 1, (int)left * 1000) != 1 ||
            input.revents != POLLIN) break;
        struct input_event event;
        if (read(keys, &event, sizeof event) != sizeof event) break;
        if (event.type == EV_SYN && event.code == SYN_DROPPED) break;
        if (!pressed(event)) continue;
        enum page target = next(page, event.code);
        if (target == STOPPED) break;
        if (target == page && (page != SUMMARY || event.code != KEY_R)) continue;
        page = target;
        draw(screen, serial, page);
    }
stop:
    draw(screen, serial, STOPPED);
}

static void start_bench(void)
{
    unsigned long flags = MS_RDONLY | MS_NOSUID | MS_NOEXEC;
    if (mount("sysfs", "/sys", "sysfs", flags | MS_NODEV, NULL) || chdir("/sys"))
        return;
    /* Wait for the input class before mounting the singleton devtmpfs
     * read-only. Early read-only mounts can prevent late node creation.
     * 先等待输入设备枚举，再只读挂载共享的 devtmpfs，避免阻断节点创建。 */
    sleep(3);
    for (unsigned attempt = 0; attempt < 7; ++attempt) {
        if (attempt) sleep(1);
        bool seen[COUNT] = {false};
        scan(USB, "bus/usb/devices", seen);
        scan(EVENT, "class/input", seen);
        if (seen[STORAGE] && seen[KEYBOARD] && seen[INPUT]) break;
    }
    if (mount("devtmpfs", "/dev", "devtmpfs", flags, NULL)) return;
    int screen = open("/dev/tty1", O_WRONLY | O_NOCTTY);
    if (screen < 0 || ioctl(screen, KDSKBMODE, K_OFF)) return;
    int serial = uart();
    int keys = keyboard();
    pid_t child = fork();
    if (!child) {
        if (setgroups(0, NULL) || setgid(65534) || setuid(65534) ||
            prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)) _exit(1);
        alarm(315);
        session(keys, screen, serial);
        if (serial >= 0) tcdrain(serial);
        _exit(0);
    }
    if (keys >= 0) close(keys);
    if (serial >= 0) close(serial);
    close(screen);
    if (child > 0) waitpid(child, NULL, 0);
}

int main(void)
{
    if (getpid() != 1) return 1;
    start_bench();
    for (;;) pause();
}
#endif
