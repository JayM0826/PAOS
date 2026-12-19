"""Live UI lifetime, exit handshake and boot budget / 前端生命周期、退出握手和开机额度。"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

if __package__:
    from .test_guest import FIXTURE, build
    from .test_query import response
else:
    from test_guest import FIXTURE, build
    from test_query import response


PC = Path(__file__).resolve().parent


class Lifetime(unittest.TestCase):
    def test_init_does_not_treat_success_or_signal_as_shutdown(self):
        if sys.platform == "win32":
            git = shutil.which("git")
            if not git:
                self.skipTest("requires Git Bash")
            shell = [Path(git).parent.parent / "bin" / "bash.exe"]
            if not shell[0].is_file():
                self.skipTest("requires Git Bash")
        else:
            shell = ["busybox", "sh"] if shutil.which("busybox") else ["/bin/sh"]
        init = (PC / "init.sh").read_text(encoding="utf-8")
        # Only the final supervisor loop, with every external action substituted.
        # 仅取监控循环，替换全部外部动作，不启动真实设备或执行关机。
        loop = init[init.index("\n/bin/sessiond\n"):]
        loop = loop.replace("/bin/sessiond", "controller").replace("/busybox sleep 1", ":")
        script = """
n=0
controller() {
    n=$((n+1))
    echo "start $n $PAOS_UI_RECOVERY"
    case "$n" in
        1) return 0 ;;
        2) return 65 ;;
        3) return 139 ;;
        4) return 64 ;;
        *) exit 2 ;;
    esac
}
PAOS_UI_RECOVERY=0
storage_guard() { echo "$1"; }
shutdown() { echo OFF; }
""" + loop
        result = subprocess.run([*shell, "-uc", script], capture_output=True, text=True,
                                timeout=10, check=True)
        self.assertEqual(result.stdout.splitlines(), [
            "start 1 0", "PC SESSION unavailable", "start 2 1", "PC SESSION unavailable",
            "start 3 1", "PC SESSION unavailable", "start 4 1", "END", "OFF"])

    @unittest.skipUnless(shutil.which("gcc"), "requires GCC")
    def test_operator_actions_and_cancellation(self):
        with tempfile.TemporaryDirectory() as folder:
            exe = build(folder, "lifetime", FIXTURE)
            for keys, code, last in (("xq", 65, "PC RESTART"), ("aXyq", 65, "PC RESTART"),
                                     ("\x1bOXq", 0, "PC STOP"), ("", 1, "PC HOME")):
                with self.subTest(keys=keys):
                    run = subprocess.run([exe], input=keys, text=True,
                                         capture_output=True, timeout=10)
                    self.assertEqual(run.returncode, code)
                    self.assertEqual(run.stderr.splitlines()[-1], last)
                    self.assertIn("reads=0 pending=0", run.stdout)
                    if code == 65:
                        self.assertNotIn("PC STOP", run.stderr)
                    if keys.startswith("a"):
                        self.assertIn("PC CANCEL\nPC RESTART", run.stderr)

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux process and descriptor APIs")
    def test_private_channels_and_boot_lifetime_ledger(self):
        # No privileged process or terminal. Use the real IPC and query policy,
        # with the model and authorization fixture isolated inside a child.
        # 不操作特权进程或终端。使用真实通道和策略，模型与身份测试替身仅在子进程中执行。
        with tempfile.TemporaryDirectory() as folder:
            source = SERVICE.replace("REPLY", json.dumps(response()))
            exe = build(folder, "service", source)
            run = subprocess.run([exe], timeout=15, text=True, capture_output=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(run.stderr.count("status=suggest"), 8)
            self.assertEqual(run.stderr.count("status=cancel"), 8)
            self.assertIn("reason=quota", run.stderr)
            self.assertNotIn("status=allow", run.stderr)


SERVICE = r"""
#define PAOS_QUERY
#define main controller_entry
#include "sessiond.c"
#undef main
#define pc_query original_query
#include "query.c"
#undef pc_query
#include <assert.h>

static struct ledger budget;
static const char *route(char *out, int *launched)
{
    strcpy(out, REPLY);
    *launched = 1;
    return NULL;
}

enum decision pc_query(char key, int present, int fd)
{
    (void)present;
    struct policy p = {.now_ms = 1, .model_kib = MODEL_KIB, .quota = 8, .operator_ok = 1};
    return decide(&budget, key, 1, fd, p, route);
}

static int check(int status, const char *text)
{
    int p[2];
    assert(!pipe(p));
    assert(write(p[1], text, strlen(text)) == (ssize_t)strlen(text));
    close(p[1]);
    int result = outcome(status, p[0]);
    close(p[0]);
    return result;
}

int main(void)
{
    assert(check(0, "q") == 1 && check(SIGKILL, "q") == 1);
    assert(check(64 << 8, "") == 1 && check(64 << 8, "qq") == 1);
    assert(check(64 << 8, "x") == 1 && check(65 << 8, "q") == 1);
    assert(check(64 << 8, "q") == 64 && check(65 << 8, "x") == 65);
    int c[2];
    assert(!socketpair(AF_UNIX, SOCK_SEQPACKET, 0, c));
    pid_t pid = fork();
    assert(pid >= 0);
    if (!pid) {
        close(c[0]);
        int fd;
        while ((fd = transfer(c[1], -1)) >= 0) {
            assert(send(c[1], "r", 1, MSG_NOSIGNAL) == 1);
            serve(fd);
            close(fd);
            assert(!budget.pending_until);
        }
        return !(budget.dispatch == 8 && budget.charges == 8 && !budget.grants);
    }
    close(c[1]);
    for (int n = 0; n < 9; ++n) {
        int fd = endpoint(&c[0]);
        assert(fd >= 0 && c[0] >= 0);
        assert(send(fd, "y", 1, MSG_NOSIGNAL) == 1 && session_byte(fd, 1000) == DENIED);
        assert(send(fd, "a", 1, MSG_NOSIGNAL) == 1);
        assert(session_byte(fd, 1000) == (n == 8 ? DENIED : SUGGEST_MEMORY));
        if (!n) {
            assert(send(fd, "yq", 2, MSG_NOSIGNAL) == 2);
            assert(session_byte(fd, 1000) == -1);
        }
        close(fd); /* Simulate a front end disappearing at confirmation. */
    }
    close(c[0]);
    int status;
    assert(waitpid(pid, &status, 0) == pid && WIFEXITED(status) && !WEXITSTATUS(status));
    int disabled = -1, fd = endpoint(&disabled);
    assert(fd >= 0 && send(fd, "a", 1, MSG_NOSIGNAL) == -1);
    close(fd);
    return 0;
}
"""
