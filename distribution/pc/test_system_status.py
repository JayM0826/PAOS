"""PC status frame and isolated child / 系统状态严格帧与隔离子进程。"""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


GCC = shutil.which("gcc")
PC = Path(__file__).resolve().parent
VIEW = r"""
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
struct live_view {
    unsigned long long sample_id;
    int system_valid;
    unsigned int interfaces, mounts, swaps;
    unsigned long long state_kib;
};
"""


def compile_fixture(folder, name, source):
    target = Path(folder) / (name + (".exe" if sys.platform == "win32" else ""))
    subprocess.run([GCC, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                    "-I", str(PC), "-x", "c", "-", "-o", str(target)],
                   input=VIEW + source, text=True, timeout=60, check=True)
    return target


PARSER = r"""
#include "system_status.h"
#ifdef _WIN32
#include <io.h>
#endif
#include <fcntl.h>
int main(void)
{
#ifdef _WIN32
    if (_setmode(_fileno(stdin), _O_BINARY) == -1)
        return 1;
#endif
    if (pc_status(NULL))
        return 2;
    int length;
    while ((length = getchar()) != EOF) {
        char line[255];
        struct live_view view = {73, 1, 9, 8, 7, 6};
        if (fread(line, 1, (size_t)length, stdin) != (size_t)length)
            return 3;
        int valid = pc_status_parse(&view, line, (size_t)length);
        if (view.sample_id != 73 || valid != view.system_valid)
            return 4;
        printf("%d %u %u %u %llu\n", valid, view.interfaces, view.mounts,
               view.swaps, view.state_kib);
    }
    return ferror(stdin) != 0;
}
"""


# Interpose identity checks and the executable only in this test translation unit.
# Real fork, pipes, resource limits, execve, deadline and waitpid are exercised.
# 仅在测试中注入身份和可执行文件，进程、管道、资源限制、超时和回收走真实路径。
PROCESS = r"""
#include <sys/prctl.h>
#include <unistd.h>
static char *mode;
static int attempts;
static int ids(uid_t *r, uid_t *e, uid_t *s)
{
    *r = *e = 1101;
    *s = strcmp(mode, "saved_uid") ? 1101 : 0;
    return 0;
}
static int groups(gid_t *r, gid_t *e, gid_t *s)
{
    *r = *s = 1101;
    *e = strcmp(mode, "gid") ? 1101 : 0;
    return 0;
}
static int extra(int n, gid_t *list)
{
    return n || list || !strcmp(mode, "supplementary");
}
static int privileges(int op, ...)
{
    return op == PR_GET_NO_NEW_PRIVS && strcmp(mode, "privileged") != 0;
}
static pid_t counted_fork(void)
{
    ++attempts;
    return fork();
}
static int substitute(const char *, char *const [], char *const []);
#define getresuid ids
#define getresgid groups
#define getgroups extra
#define prctl privileges
#define fork counted_fork
#define execve substitute
#include "system_status.h"
#undef execve
#undef fork
#undef prctl
#undef getgroups
#undef getresgid
#undef getresuid

static int substitute(const char *path, char *const args[], char *const env[])
{
    if (strcmp(path, "/bin/paos") || strcmp(args[0], path) ||
        strcmp(args[1], "pc-status") || args[2] || !env || env[0] ||
        fcntl(77, F_GETFD) != -1 || errno != EBADF || !strcmp(mode, "exec_error"))
        return -1;
    char *const child[] = {args[0], args[1], mode, NULL};
    return execve("/proc/self/exe", child, env);
}

static int reply(const char *scenario)
{
    struct rlimit limit;
    char byte;
    if (read(0, &byte, 1) != 0 || !environ || environ[0] ||
        getrlimit(RLIMIT_CORE, &limit) || limit.rlim_cur || limit.rlim_max ||
        getrlimit(RLIMIT_AS, &limit) || limit.rlim_cur != (64u << 20) ||
        limit.rlim_cur != limit.rlim_max)
        return 20;
    if (!strcmp(scenario, "empty"))
        return 0;
    if (!strcmp(scenario, "stall"))
        sleep(30);
    if (!strcmp(scenario, "oversize")) {
        for (int i = 0; i < 65536; ++i)
            putchar('x');
        return 0;
    }
    fputs("PC STATUS interfaces=1 mounts=0", stdout);
    fflush(stdout);
    usleep(2000);
    fputs(" swaps=2 state_kib=65536\n", stdout);
    fflush(stdout);
    if (!strcmp(scenario, "stderr"))
        fputs("unexpected", stderr);
    if (!strcmp(scenario, "nul"))
        putchar(0);
    if (!strcmp(scenario, "signal"))
        raise(SIGKILL);
    if (!strcmp(scenario, "closed_stall")) {
        fclose(stdout);
        fclose(stderr);
        sleep(30);
    }
    return !strcmp(scenario, "error");
}

int main(int argc, char **argv)
{
    if (argc == 3)
        return reply(argv[2]);
    if (argc != 2 || dup2(0, 77) != 77 || !getenv("PAOS_TEST_PARENT"))
        return 1;
    mode = argv[1];
    int allowed = strcmp(mode, "saved_uid") && strcmp(mode, "gid") &&
                  strcmp(mode, "supplementary") && strcmp(mode, "privileged");
    int expected = !strcmp(mode, "ok");
    int free_fd = dup(0);
    if (free_fd < 0 || close(free_fd))
        return 2;
    struct live_view view = {73, 1, 9, 8, 7, 6};
    if (pc_status(&view) != expected || view.system_valid != expected ||
        view.sample_id != 73 || attempts != allowed)
        return 3;
    if (view.interfaces != (unsigned)expected || view.mounts ||
        view.swaps != 2u * expected || view.state_kib != 65536u * expected)
        return 4;
    if (dup(0) != free_fd || fcntl(77, F_GETFD) < 0)
        return 5;
    if (waitpid(-1, NULL, WNOHANG) != -1 || errno != ECHILD)
        return 6;
    return 0;
}
"""


def line(interfaces=0, mounts=0, swaps=0, state=65536):
    return (f"PC STATUS interfaces={interfaces} mounts={mounts} swaps={swaps} "
            f"state_kib={state}\n").encode("ascii")


@unittest.skipUnless(GCC, "requires GCC")
class SystemStatus(unittest.TestCase):
    def test_exact_frame_and_numeric_bounds(self):
        maximum, capacity = 2**32 - 1, 2**64 - 1
        valid = [(0, 0, 0, 65536), (1, 20, 300, 1), (maximum, maximum, maximum, capacity)]
        bad = [line()[:n] for n in range(len(line()))]
        bad.extend([line(state=0), line(state=capacity + 1), line(interfaces=maximum + 1),
                    line(mounts=maximum + 1), line(swaps=maximum + 1),
                    line().replace(b"swaps", b"mounts"), line().replace(b"PC", b"pc"),
                    line().replace(b" ", b"\t"), line().replace(b"=", b"= "),
                    line().replace(b"0", b"\0", 1), line().replace(b"0", b"\xff", 1),
                    line() + line(), line() + b"\0", b" " + line(), line() + b"x",
                    line()[:-1] + b"\r\n", line()[:-1] + b" \n", b"x" * 255])
        for field in ("interfaces", "mounts", "swaps", "state"):
            for value in ("", "+1", "-1", "00", "01", "1.0", "0x1", "1e1"):
                bad.append(line(**{field: value}))
        vectors = [line(*v) for v in valid] + bad
        expected = [(1, *v) for v in valid] + [(0, 0, 0, 0, 0)] * len(bad)
        with tempfile.TemporaryDirectory() as folder:
            exe = compile_fixture(folder, "parser", PARSER)
            stream = b"".join(bytes([len(v)]) + v for v in vectors)
            rows = subprocess.run([str(exe)], input=stream, capture_output=True, check=True,
                                  timeout=10).stdout.splitlines()
        self.assertEqual(len(rows), len(expected))
        for vector, row, wanted in zip(vectors, rows, expected):
            with self.subTest(frame=vector):
                self.assertEqual(tuple(map(int, row.split())), wanted)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux guest process API")
    def test_fixed_argv_isolation_deadline_and_reap(self):
        with tempfile.TemporaryDirectory() as folder:
            exe = compile_fixture(folder, "status", PROCESS)
            for case in ("ok", "saved_uid", "gid", "supplementary", "privileged", "exec_error",
                         "empty", "stderr", "nul", "signal", "oversize", "error", "stall", "closed_stall"):
                with self.subTest(case=case):
                    result = subprocess.run([str(exe), case], input=b"must not reach child",
                                            env={"PAOS_TEST_PARENT": "private"}, capture_output=True,
                                            check=True, timeout=8)
                    self.assertEqual((result.stdout, result.stderr), (b"", b""))


if __name__ == "__main__":
    unittest.main()
