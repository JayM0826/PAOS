/* One fixed median service. / 只执行一次固定的中位数计算。 */
#define _GNU_SOURCE
#include <limits.h>
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <stddef.h>
#include <stdint.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

#if !defined(__linux__) || !defined(__x86_64__) || defined(__ILP32__)
#error "Requires Linux x86-64 LP64 / 仅支持 Linux x86-64 LP64"
#endif

static int cap(int resource, rlim_t value)
{
    const struct rlimit limit = {value, value};
    return setrlimit(resource, &limit);
}

/* All comparisons precede the read. Unknown ABIs and calls kill the process.
 * 读取前完成全部检查。未知 ABI 或系统调用立即终止进程。 */
#define LOAD(field) BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, field))
#define KILL BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_KILL_PROCESS)
#define ALLOW BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW)
#define PIPE_IO(call, fd) \
    BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, call, 0, 4), \
    LOAD(args[0]), \
    BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, fd, 0, 1), \
    ALLOW, KILL

static int isolate(void)
{
    struct sock_filter rules[] = {
        LOAD(arch),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, AUDIT_ARCH_X86_64, 1, 0),
        KILL,
        LOAD(nr),
        PIPE_IO(SYS_read, STDIN_FILENO),
        PIPE_IO(SYS_write, STDOUT_FILENO),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_exit_group, 0, 1),
        ALLOW, KILL
    };
    const struct sock_fprog program = {sizeof rules / sizeof rules[0], rules};
    struct stat in, out;
    if (getuid() == 0 || geteuid() != getuid() || getegid() != getgid() ||
        fstat(STDIN_FILENO, &in) || !S_ISFIFO(in.st_mode) ||
        fstat(STDOUT_FILENO, &out) || !S_ISFIFO(out.st_mode) ||
        close_range(2, UINT_MAX, 0) ||
        cap(RLIMIT_CORE, 0) || cap(RLIMIT_FSIZE, 0) || cap(RLIMIT_NOFILE, 2) ||
        cap(RLIMIT_NPROC, 0) || cap(RLIMIT_AS, 16u << 20) || cap(RLIMIT_CPU, 1) ||
        prctl(PR_SET_DUMPABLE, 0, 0, 0, 0) ||
        prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0))
        return -1;
    return prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &program);
}

static int serve(void)
{
    /* EOF delimits one request. The extra word detects overflow.
     * 以 EOF 标记唯一请求的结束。多留一个整数以检测超长输入。 */
    uint32_t data[32];
    size_t used = 0;
    for (;;) {
        ssize_t n = read(STDIN_FILENO, (char *)data + used, sizeof data - used);
        if (n < 0)
            return 1;
        if (n == 0)
            break;
        used += (size_t)n;
        if (used == sizeof data)
            return 1;
    }
    size_t count = used / sizeof data[0];
    if (used % sizeof data[0] || count % 2 == 0)
        return 1;
    for (size_t i = 0; i < count; i++) {
        uint32_t value = data[i];
        if (value > 1000000)
            return 1;
        size_t j = i;
        while (j > 0 && data[j - 1] > value) {
            data[j] = data[j - 1];
            j--;
        }
        data[j] = value;
    }
    return write(STDOUT_FILENO, &data[count / 2], sizeof data[0]) == sizeof data[0] ? 0 : 1;
}

int main(int argc, char **argv)
{
    (void)argv;
    if (argc != 1 || isolate())
        _exit(1);
    _exit(serve());
}
