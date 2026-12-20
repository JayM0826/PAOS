/* Check isolated QEMU devices. No route or external address.
 * 核对隔离仿真设备，不设置路由和外部地址。 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/rtc.h>
#include <net/if.h>
#include <stdio.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/socket.h>
#include <termios.h>
#include <time.h>
#include <unistd.h>

#ifdef __aarch64__
#define SERIAL "/dev/ttyAMA0"
#define AUX "/dev/ttyAMA1"
#else
#define SERIAL "/dev/ttyS0"
#define AUX "/dev/ttyS1"
#endif

static const char *check(void)
{
    struct ifreq request = { .ifr_name = "eth0" };
    int net = socket(AF_INET, SOCK_DGRAM | SOCK_CLOEXEC, 0);
    int rtc = open("/dev/rtc0", O_RDONLY | O_CLOEXEC);
    int aux = open(AUX, O_RDWR | O_NOCTTY | O_NONBLOCK | O_CLOEXEC);
    struct rtc_time now;
    struct termios tty;
    if (net < 0) return "SOCKET ERROR";
    if (rtc < 0 || ioctl(rtc, RTC_RD_TIME, &now) || now.tm_year < 120 ||
        time(NULL) < 1577836800)
        return "RTC ERROR";
    if (aux < 0 || tcgetattr(aux, &tty)) return "UART2 ERROR";
    cfmakeraw(&tty);
    if (tcsetattr(aux, TCSANOW, &tty)) return "UART2 ERROR";
    if (access("/dev/hwrng", F_OK)) return "RNG ERROR";
    int no_nic = 0;
    for (int i = 0; i < 50; i++) {
        if (!access("/dev/vda", F_OK)) {
            if (!ioctl(net, SIOCGIFFLAGS, &request))
                return request.ifr_flags & IFF_LOOPBACK ? "LOOPBACK" : "eth0 RTC RNG vda UART2";
            if (errno != ENODEV) return "IOCTL ERROR";
            no_nic = 1;
        }
        usleep(100000);
    }
    return no_nic ? "NO NIC" : "DISK ERROR";
}

int main(void)
{
    if (getpid() != 1) return 1;
    struct termios tty;
    if (mount("devtmpfs", "/dev", "devtmpfs", MS_NOSUID | MS_NOEXEC, NULL))
        for (;;) pause();
    int output = open(SERIAL, O_WRONLY | O_NOCTTY);
    if (output < 0 || tcgetattr(output, &tty)) for (;;) pause();
    cfmakeraw(&tty);
    if (!tcsetattr(output, TCSANOW, &tty)) {
        dprintf(output, "\nLINK READY\n");
        dprintf(output, "LINK %s\n", check());
        tcdrain(output);
    }
    for (;;) pause();
}
