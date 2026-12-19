"""PC query policy, canonical Rust response and Linux child lifecycle / 权限、帧与子进程。"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

PC = Path(__file__).resolve().parent
LINUX = sys.platform.startswith("linux")
GCC = shutil.which("gcc")


def response(compact=66, context=83, selection="compact", elapsed=7, label="system"):
    result = dict(mode="LOCAL_INTENT", budget_kib=8192, label=label, profile=selection,
                  estimated_kib=4096 if selection == "compact" else 8192, elapsed_us=elapsed)
    reply = dict(mode="LOCAL_ROUTE", operation="standard", standard="status-v1", budget_kib=8192,
                 charge=0, compact_score=compact, context_score=context, selected=selection,
                 dispatches=1, reason="ELIGIBLE", result=result)
    return json.dumps(reply, sort_keys=True, separators=(",", ":")) + "\n"


def compile_c(directory, name, source):
    exe = Path(directory) / (name + (".exe" if sys.platform == "win32" else ""))
    subprocess.run([GCC, "-DPAOS_QUERY", "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-O2",
                    "-I", str(PC), "-x", "c", "-", "-o", str(exe)],
                   input=source, text=True, timeout=60, check=True)
    return exe


POLICY = r"""
#include "query.c"

static int calls;
static const char *fake(char *frame, int *launched)
{
    ++calls;
    *launched = 1;
    size_t n = fread(frame, 1, MAX_REPLY + 1, stdin);
    if (n > MAX_REPLY || memchr(frame, 0, n)) return "oversize";
    frame[n] = 0;
    return NULL;
}

int main(int argc, char **argv)
{
    if (argc != 2) return 1;
    struct ledger state = {0};
    struct policy p = {.now_ms = 100, .model_kib = MODEL_KIB, .quota = 1, .operator_ok = 1};
    int present = 1, reads = 0;
    for (char *k = argv[1]; *k; k++) {
        if (*k == 'b') p.model_kib = MODEL_KIB - 1;
        else if (*k == 't') p.now_ms += CONFIRM_MS;
        else if (*k == 'x') p.operator_ok = 0;
        else if (*k == 'v') p.operator_ok = 1;
        else if (*k == 'm') present = 0;
        else if (*k == 'z') p.quota = 0;
        else if (*k == 'u') p.now_ms = 99;
        else if (decide(&state, *k, present, 1, p, fake) == READ_MEMORY) ++reads;
    }
    printf("calls=%d reads=%d\n", calls, reads);
    return 0;
}
"""


@unittest.skipUnless(GCC and (LINUX or sys.platform == "win32"), "requires Linux GCC or MinGW")
class Policy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.exe = compile_c(folder.name, "policy", POLICY)

    def dialogue(self, keys, data=None):
        return subprocess.run([str(self.exe), keys], input=response() if data is None else data,
                              text=True, capture_output=True, timeout=5, check=True).stdout.splitlines()

    def test_scoped_credit_and_single_use(self):
        self.assertEqual(self.dialogue("ayya"), [
            "PC RECEIPT id=1 status=suggest dispatch=1 grants=0 charges=1 reason=system",
            "PC RECEIPT id=1 status=allow dispatch=1 grants=1 charges=1 reason=confirmed",
            "PC RECEIPT id=1 status=deny dispatch=1 grants=1 charges=1 reason=no_request",
            "PC RECEIPT id=2 status=deny dispatch=1 grants=1 charges=1 reason=quota",
            "calls=1 reads=1"])
        self.assertEqual(self.dialogue("ay", response(33, 50, "context", 1999999))[-1],
                         "calls=1 reads=1")

    def test_fail_before_dispatch(self):
        for keys, reason in (("bay", "budget"), ("zay", "quota"), ("xay", "revoked"),
                             ("may", "no_model"), ("y", "no_request")):
            with self.subTest(keys=keys):
                lines = self.dialogue(keys)
                self.assertIn(f"dispatch=0 grants=0 charges=0 reason={reason}", lines[0])
                self.assertEqual(lines[-1], "calls=0 reads=0")

    def test_recheck_cancel_and_expiration(self):
        for keys, reason in (("any", "operator"), ("axyvy", "revoked"), ("amyy", "no_model"),
                             ("atyy", "timeout"), ("auyy", "timeout"), ("abyy", "budget"),
                             ("azyy", "budget")):
            with self.subTest(keys=keys):
                lines = self.dialogue(keys)
                self.assertIn(f"dispatch=1 grants=0 charges=1 reason={reason}", lines[1])
                self.assertIn("reason=no_request", lines[2])
                self.assertEqual(lines[-1], "calls=1 reads=0")

    def test_canonical_framing_and_selection(self):
        valid = response()
        for value in (response(label="unknown"), response(label="task"), response(67), response(33, 33),
                      response(66, 83, "context"), response(33, 50), response(elapsed=2000000),
                      valid.replace('"elapsed_us":7', '"elapsed_us":07'), valid.replace(":0,", ":1,"),
                      valid.replace('"compact_score":66', '"compact_score":66,"compact_score":66'),
                      valid.replace('"selected":"compact"', '"selected":"context"'),
                      valid.replace('"dispatches":1', '"dispatches":0'), valid[:-1], valid + "\n",
                      valid + "\x00", valid * 2, "{}", ""):
            with self.subTest(value=value):
                lines = self.dialogue("ay", value)
                self.assertIn("status=deny", lines[0])
                self.assertEqual(lines[-1], "calls=1 reads=0")


# Interpose only execv under test. The real pipes, child limits and reap path run.
# 仅替换最后的 execv。按真实路径建立管道、限制和回收子进程。
ROUTE = r"""
#define _GNU_SOURCE
#include <unistd.h>
static int fixture(const char *, char *const []);
#define execv fixture
#include "query.c"
#undef execv
static char *mode;
static int fixture(const char *path, char *const args[])
{
    if (strcmp(path, "/bin/paos") || strcmp(args[0], path) ||
        strcmp(args[1], "route-standard") || args[2]) return -1;
    if (!strcmp(mode, "rust")) return execv("/inputs/paos", args);
    char *const fake[] = {"./model", mode, NULL};
    return execv(fake[0], fake);
}
int main(int argc, char **argv)
{
    if (argc != 2) return 1;
    mode = argv[1];
    struct ledger state = {0};
    struct policy p = {.now_ms = 10, .model_kib = MODEL_KIB, .quota = 1, .operator_ok = 1};
    enum decision r = decide(&state, 'a', 1, 1, p, run_route);
    enum decision y = decide(&state, 'y', 1, 1, p, run_route);
    if ((r == SUGGEST_MEMORY) != (y == READ_MEMORY)) return 2;
    if (waitpid(-1, NULL, WNOHANG) != -1 || errno != ECHILD) return 3;
    return 0;
}
"""

MODEL = r"""
#include <stdio.h>
#include <string.h>
#include <unistd.h>
int main(int argc, char **argv)
{
    const char input[] = "73686f77206d656d6f7279207573616765";
    char buf[128];
    if (argc != 2 || fread(buf, 1, sizeof buf, stdin) != sizeof input - 1 ||
        memcmp(input, buf, sizeof input - 1)) return 1;
    if (!strcmp(argv[1], "oversize")) {
        for (int n = 0; n < 4096; ++n) putchar('X');
    }
    if (!strcmp(argv[1], "stderr")) fputs("unexpected", stderr);
    fputs(RESPONSE, stdout);
    if (!strcmp(argv[1], "sleep")) {
        fclose(stdout);
        fclose(stderr);
        sleep(30);
    }
    return !strcmp(argv[1], "exit");
}
"""


@unittest.skipUnless(LINUX, "requires Linux child process API")
class LinuxRouter(unittest.TestCase):
    def test_real_fork_fixed_input_and_reap(self):
        with tempfile.TemporaryDirectory() as folder:
            compile_c(folder, "model", MODEL.replace("RESPONSE", json.dumps(response())))
            exe = compile_c(folder, "router", ROUTE)
            # The image build mounts its reviewed Rust binary read-only.
            modes = ["ok", "exit", "stderr", "oversize", "sleep"]
            if Path("/inputs/paos").is_file():
                modes.append("rust")
            for mode in modes:
                with self.subTest(mode=mode):
                    lines = subprocess.run([str(exe), mode], cwd=folder, capture_output=True,
                                           text=True, timeout=10, check=True).stdout.splitlines()
                    if mode in ("ok", "rust"):
                        self.assertEqual(lines, [
                            "PC RECEIPT id=1 status=suggest dispatch=1 grants=0 charges=1 reason=system",
                            "PC RECEIPT id=1 status=allow dispatch=1 grants=1 charges=1 reason=confirmed",
                        ])
                    else:
                        reason = "timeout" if mode == "sleep" else "child"
                        self.assertEqual(lines, [
                            f"PC RECEIPT id=1 status=deny dispatch=1 grants=0 charges=1 reason={reason}",
                            "PC RECEIPT id=1 status=deny dispatch=1 grants=0 charges=1 reason=no_request",
                        ])


if __name__ == "__main__":
    unittest.main()
