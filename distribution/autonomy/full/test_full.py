"""Signed guest controller, real local Core and disposable test identities.
签名控制器、实际本地 Core 和临时测试身份。"""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
TRUST = HERE.parent / "trust"

# Test only. Frames never leave captured subprocess pipes.
# 仅限测试。签名消息只在受控子进程管道传送。
PEER = r"""
#include "trust.h"
#include <stdio.h>
#include <string.h>
#include <sodium.h>
int main(int argc, char **argv) {
    struct trust_ctx ctx;
    char frame[512];
    if (argc != 3 || trust_load(&ctx, argv[1], 1)) return 1;
    if (!strcmp(argv[2], "binding")) {
        unsigned char digest[32];
        if (trust_binding(&ctx, digest)) return 1;
        puts(sodium_bin2hex(frame, sizeof frame, digest, sizeof digest));
    } else {
        int fetch = !strcmp(argv[2], "fetch");
        if (fgets(frame, sizeof frame, stdin)) {
            frame[strcspn(frame, "\n")] = 0;
            if (trust_verify(&ctx, fetch ? FETCH : DELEGATE, frame)) return 1;
        }
        if (trust_sign(&ctx, fetch ? RESULT : ACCEPT, frame)) return 1;
        puts(frame);
    }
    trust_clear(&ctx);
    return 0;
}
"""

# Link-time clock control only in this host test. / 仅本机测试在链接时替换时钟。
CLOCK = r"""
#include <stdlib.h>
#include <time.h>
time_t __real_time(time_t *);
time_t __wrap_time(time_t *p) {
    static int calls;
    const char *v = getenv("TEST_CLOCK");
    if (v && (++calls >= atoi(v))) return (time_t)1;
    return __real_time(p);
}
"""


class Full(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cli = Path(os.environ.get("PAOS_CLI", "target/release/paos")).absolute()
        if not cls.cli.is_file():
            raise FileNotFoundError("Set PAOS_CLI to the trusted local Rust CLI")
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name)
        cls.guest = cls.root / "guest"
        cls.peer = cls.root / "peer"
        sodium = Path(os.environ["PAOS_SODIUM"])
        flags = ["gcc", "-O2", "-std=gnu11", "-Wall", "-Wextra", "-Werror",
                 "-I", sodium / "include", "-I", TRUST]
        lib = [TRUST / "trust.c", sodium / "lib/x86_64-linux-gnu/libsodium.a"]
        for keydir in (cls.root, cls.root / "other"):
            keydir.mkdir(mode=0o700, exist_ok=True)
            subprocess.run(["bash", TRUST / "build.sh", keydir], check=True, timeout=60)
        (cls.root / "clock.c").write_text(CLOCK)
        (cls.root / "peer.c").write_text(PEER)
        subprocess.run([*flags, "-DFULL_HOST_TEST", HERE / "init.c", cls.root / "clock.c",
                        "-Wl,--wrap=time", *lib, "-o", cls.guest], check=True, timeout=60)
        subprocess.run([*flags, cls.root / "peer.c", *lib, "-o", cls.peer], check=True, timeout=60)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "core.db"

    def edge(self, op, frame=b"", other=False):
        key = (self.root / "other" if other else self.root) / "edge.key"
        return subprocess.check_output([self.peer, key, op], input=frame, timeout=10)

    def inspect(self):
        owner = self.edge("binding").strip()
        result = subprocess.check_output([self.cli, "system-read", self.db, owner],
                                         input=b'{"op":"inspect","id":"lighting"}\n', timeout=10)
        return json.loads(result)["ok"]

    def exchange(self, request, reply=b"", *, ok=False, sent=False, clock=0, cli=None, key=None):
        proc = subprocess.run([self.guest, cli or self.cli, self.db, key or self.root / "full.key"],
                              input=request + reply, capture_output=True, timeout=20,
                              env=dict(os.environ, TEST_CLOCK=str(clock or 99)))
        self.assertEqual(proc.returncode, 0 if ok else 1)
        lines = proc.stdout.split(b"\n")
        self.assertTrue(lines[-1] == b"")
        if key:
            self.assertTrue(lines == [b"DENY", b""])
            return
        self.assertEqual(len(lines), 4 if sent else 3)
        self.assertTrue(lines[0] == b"FULL READY")
        if sent:
            self.edge("fetch" if request == b"RESUME\n" else "start", lines[1] + b"\n")
        expected = b"FULL OFFLINE" if request == b"START\n" else b"FULL DONE 1 12 ON"
        self.assertTrue(lines[-2] == (expected if ok else b"DENY"))

    def test_delegation(self):
        self.exchange(b"START\n", self.edge("start"), ok=True, sent=True)
        self.assertEqual(self.inspect(), {"state": "DONE", "next": 1, "result": "accepted"})

    def test_fetch(self):
        self.exchange(b"RESUME\n", self.edge("fetch"), ok=True, sent=True)
        self.assertEqual(self.inspect(), {"state": "DONE", "next": 1, "result": "lux12.on"})

    def test_other_session(self):
        self.exchange(b"RESUME\n", self.edge("fetch", other=True), sent=True)
        self.assertNotEqual(self.inspect()["state"], "DONE")

    def test_wrong_operation(self):
        self.exchange(b"START\n", self.edge("fetch"), sent=True)
        self.assertNotEqual(self.inspect()["state"], "DONE")

    def test_tamper_no_retry(self):
        reply = self.edge("fetch")
        self.exchange(b"RESUME\n", reply.replace(b"12 ON", b"11 ON") + reply, sent=True)
        self.assertNotEqual(self.inspect()["state"], "DONE")

    def test_lost_reply(self):
        self.exchange(b"START\n", sent=True)
        self.assertNotEqual(self.inspect()["state"], "DONE")

    def test_no_unsigned_fallback(self):
        self.exchange(b"START\n", b"ACCEPT 1\n", sent=True)
        self.assertNotEqual(self.inspect()["state"], "DONE")

    def test_bad_record_size_before_packaging(self):
        private = self.db.parent
        (private / "bzImage").write_bytes(b"placeholder")
        key = private / "full.key"
        key.write_bytes(b"incomplete")
        key.chmod(0o600)
        proc = subprocess.run(["bash", HERE / "build.sh", private],
                              capture_output=True, timeout=10)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn(b"invalid key file", proc.stderr)
        self.assertFalse((private / "full.img").exists())

    def test_wrong_key_role(self):
        self.exchange(b"START\n", key=self.root / "edge.key")
        self.assertFalse(self.db.exists())

    def test_clock_before_issuance(self):
        self.exchange(b"START\n", clock=1)
        self.assertFalse(self.db.exists())

    def test_clock_invalid_after_dispatch(self):
        self.exchange(b"START\n", self.edge("start"), sent=True, clock=4)
        self.assertNotEqual(self.inspect()["state"], "DONE")

    def test_no_dispatch_without_core(self):
        self.exchange(b"START\n", cli="/bin/false")

    def test_no_database_reuse(self):
        self.db.write_bytes(b"existing")
        self.exchange(b"RESUME\n")
        self.assertEqual(self.db.read_bytes(), b"existing")

    def test_invalid_inputs(self):
        for line in (b"START 2\n", b"START", b"RESUME\r\n", b"S\x00TART\n", b"x" * 32 + b"\n"):
            self.exchange(line)
            self.assertFalse(self.db.exists())

    def test_frame_bound(self):
        self.exchange(b"RESUME\n", b"x" * 512 + b"\n" + self.edge("fetch"), sent=True)
        self.assertNotEqual(self.inspect()["state"], "DONE")


if __name__ == "__main__":
    unittest.main()
