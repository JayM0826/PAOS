"""Replay the native session's serial traffic through the PC consumers.

This host fixture substitutes the kernel samples, model reply and device I/O.
It exercises real guest control flow, accounting, rendering and acceptance
parsers. It makes no assertion about firmware, keyboard hardware or a VM.
宿主夹具仅替换采样、模型回复和设备访问，跨模块核对实际串口顺序，不作为启动证据。
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

import boot_test as boot
import font
import protection
import question_test as question
from test_query import GCC, compile_c, response
import visual


FACE = Path(r"C:\Windows\Fonts\msyh.ttc") if sys.platform == "win32" else Path(font.FONT)
MANUAL = "1231r0"
QUESTION = "anay1r0"


# Keep session(), decide(), receipt(), memory() and compose() in one executable.
# Replace the protected entry points, without modifying any production files.
GUEST = r"""
#define GUEST_FIXTURE
#define PAOS_GUI
#include "guest.c"
#define pc_query installed_query
#include "query.c"
#undef pc_query
#ifdef RASTER
#define pc_draw installed_draw
#include "ui.c"
#undef pc_draw
#endif

static const char *scenario;
static struct ledger state;
static unsigned reads, calls, tick;
static int is(const char *name) { return !strcmp(scenario, name); }
static int model_available(void) { return !is("absent"); }

static int collect(enum page page, struct sample *out)
{
    out->view.pid = 33;
    out->view.model_present = model_available();
    out->view.uptime_ms = (++tick) * 1000;
    if (page == TASKS) { out->view.tasks = 29; return 1; }
    if (page == SERVICES) { out->init_present = 1; return 1; }
    if (page != DEVICE) return 0;
    ++reads;
    FILE *f = tmpfile();
    if (!f) return 0;
    fprintf(f, "MemTotal: 8192 kB\nMemAvailable: %u kB\n", 4000 + reads);
    rewind(f);
    out->cpus = 2;
    int ok = memory(f, &out->view);
    fclose(f);
    return ok;
}

static const char *route(char *reply, int *launched)
{
    ++calls;
    *launched = 1;
    strcpy(reply, is("invalid") ? "{}\n" : REPLY);
    return NULL;
}

enum decision pc_query(char key, int present, int log_fd)
{
    struct policy policy = {.now_ms = 100, .operator_ok = 1, .quota = 8, .model_kib = MODEL_KIB};
    if (key == 'y') {
        if (is("budget")) policy.model_kib = 0;
        if (is("revoked")) policy.operator_ok = 0;
        if (is("timeout")) policy.now_ms += CONFIRM_MS;
    }
    return decide(&state, key, present, log_fd, policy, route);
}

int pc_draw(int fb, enum page page, const struct live_view *view, int zh)
{
    (void)fb;
#ifdef RASTER
    if (is("pixels")) {
        struct canvas c = {.width=800, .height=600, .scale=2, .left=24, .top=20,
                           .pixels=calloc(800*600, 4)};
        if (!c.pixels) return -1;
        compose(&c, page, view, zh);
        FILE *stream = fopen("pixels.bin", "ab");
        if (!stream) { free(c.pixels); return -1; }
        size_t n = fwrite(c.pixels, 4, 800*600, stream);
        free(c.pixels);
        return fclose(stream) || c.failed || n != 800*600;
    }
#else
    (void)page; (void)view; (void)zh;
#endif
    return 0;
}

int main(int argc, char **argv)
{
    if (argc != 2) return 2;
    scenario = argv[1];
    int rc = session(stdin, stdout, stderr, 3);
    printf("calls=%u charges=%u grants=%u reads=%u\n", calls, state.charges, state.grants, reads);
    return rc;
}
"""


class Transcript:
    """Only expose bytes consumed so far. Never jump over an unexpected event."""

    def __init__(self, rows, pixels=None):
        self.rows = [boot.EFI, *rows]  # PID 1 is outside the fixture
        self.cursor = 0
        self.keys = ""
        self.pixels = pixels

    ready = boot.VM.ready

    def lines(self):
        return self.rows[:self.cursor]

    def wait(self, prefix, timeout=None):
        if prefix == "PC READY" and not self.cursor:
            self.cursor = 1
        if self.cursor >= len(self.rows) or not self.rows[self.cursor].startswith(prefix):
            raise RuntimeError("missing or out-of-order guest marker")
        self.cursor += 1
        return self.rows[self.cursor - 1]

    def key(self, key):
        self.keys += key

    def shot(self, name):
        if self.pixels is None:
            return name
        size = 800 * 600 * 4
        with self.pixels.open("rb") as stream:
            stream.seek((self.lines().count("PC GUI") - 1) * size)
            return Image.frombytes("RGB", (800, 600), stream.read(size), "raw", "BGRX")


@unittest.skipUnless(GCC and (sys.platform.startswith("linux") or sys.platform == "win32"),
                     "Linux GCC or Windows MinGW required")
class NativeTranscript(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.root = Path(folder.name)
        source = "#define REPLY " + json.dumps(response()) + "\n" + GUEST
        if FACE.is_file():
            with patch.object(font, "FONT", str(FACE)):
                font.generate(cls.root / "font.h")
            source = "#define RASTER\n" + source
            # ui.c includes font.h from its include path. Supply a temporary
            # compiler search path, never writing into the source checkout.
            with patch.dict(os.environ, {"C_INCLUDE_PATH": str(cls.root)}):
                cls.exe = compile_c(folder.name, "transcript", source)
        else:
            cls.exe = compile_c(folder.name, "transcript", source)

    def capture(self, keys, mode="normal"):
        run = subprocess.run([self.exe, mode], input=keys, cwd=self.root, check=True,
                             timeout=20, capture_output=True, text=True)
        rows = run.stderr.splitlines()
        for row in rows:
            self.assertTrue(boot.MARKER.fullmatch(row) or boot.SAMPLE.fullmatch(row), row)
        self.assertEqual(rows[0], "PC READY")
        self.assertEqual(rows[-1], "PC STOP")
        return rows, run.stdout.splitlines()[-1]

    @unittest.skipUnless(FACE.is_file(), "requires the native raster test font")
    def test_boot_then_query_then_text_with_native_frames(self):
        rows, counters = self.capture(MANUAL + QUESTION + "tq", "pixels")
        vm = Transcript(rows, self.root / "pixels.bin")
        # The only boot evidence substituted here is hardware topology.
        with patch.object(boot, "source_evidence", return_value={}):
            boot.exercise(vm)
        with patch.object(font, "FONT", str(FACE)):
            question.run(vm, self.root)
        self.assertEqual(vm.keys, MANUAL + QUESTION)
        self.assertEqual([vm.wait("PC ") for _ in range(3)], ["PC TEXT", "PC HOME", "PC STOP"])
        self.assertEqual(vm.lines()[1:], rows)
        report = json.loads((self.root / "question.json").read_bytes())
        self.assertEqual(report["manual"], report["result"])
        self.assertEqual(report["result"]["id"], 3)
        visual.refreshed(report["result"], report["refresh"])
        self.assertEqual(counters, "calls=2 charges=2 grants=1 reads=4")

    def test_reject_swapped_receipts_and_duplicate_or_premature_reads(self):
        rows, _ = self.capture(MANUAL + QUESTION + "q")
        first = next(i for i, row in enumerate(rows) if row.startswith("PC RECEIPT "))
        self.assertEqual(rows[first - 1], "PC HOME")

        def replay(data):
            vm = Transcript(data)
            vm.cursor = first + 1
            latest = next(row for row in reversed(data[:first]) if row.startswith("PC DEVICE "))
            vm.sample = visual.parse_sample(latest)
            return question.dialogue(vm)[0]

        self.assertEqual(replay(rows)["confirmed_reads"], 1)
        for marker in ("PC SUGGEST", "PC CANCEL", question.read_mark(3)):
            index = rows.index(marker)
            changed = rows.copy()
            changed[index-1], changed[index] = changed[index], changed[index-1]
            with self.subTest(marker=marker), self.assertRaises(RuntimeError):
                replay(changed)
        for marker in ("PC SUGGEST", "PC CANCEL", question.read_mark(3)):
            changed = rows.copy()
            changed.insert(rows.index(marker) + 1, question.read_mark(3))
            with self.subTest(extra=marker), self.assertRaises(RuntimeError):
                replay(changed)

    def test_denial_replay_and_cancellation_never_sample_the_target(self):
        for mode, reason in (("absent", "no_model"), ("invalid", "invalid_route"),
                             ("budget", "budget"), ("revoked", "revoked"), ("timeout", "timeout")):
            with self.subTest(mode=mode):
                rows, counts = self.capture("ayyq", mode)
                denied = next(row for row in rows if "status=deny" in row)
                self.assertTrue(denied.endswith("reason=" + reason))
                self.assertEqual(rows[rows.index(denied) + 1], "PC DENIED")
                self.assertFalse(any(row.startswith(("PC READ ", "PC RESULT ")) for row in rows))
                calls = int(mode != "absent")
                self.assertEqual(counts, f"calls={calls} charges={calls} grants=0 reads=0")
        for keys in ("anyq", "a0yq", "a2yq", "arYq", "aq"):
            rows, counts = self.capture(keys)
            self.assertEqual(rows[rows.index("PC CANCEL") - 1], question.receipt(1, "cancel", 0, "operator"))
            self.assertEqual(counts, "calls=1 charges=1 grants=0 reads=0")
        rows, counts = self.capture("ayy1q")
        self.assertEqual(counts, "calls=1 charges=1 grants=1 reads=1")
        self.assertEqual([r for r in rows if r.startswith("PC READ ")], [question.read_mark(1)])

    def test_native_protected_session_and_replayed_read_marker(self):
        rows, counts = self.capture("1rtq")
        self.assertEqual(counts, "calls=0 charges=0 grants=0 reads=2")
        protected = [boot.EFI, protection.BEGIN, *rows, protection.END]
        self.assertTrue(protection.session(protected)["text_recovery"])
        protected[protected.index(question.read_mark(2))] = question.read_mark(1)
        with self.assertRaises(ValueError):
            protection.session(protected)


if __name__ == "__main__":
    unittest.main()
