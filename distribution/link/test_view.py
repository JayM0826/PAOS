"""Exercise offline link evidence validation. / 离线链路证据校验。"""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from . import view


PIN = "ac" * 32
ORDER = ("ok", "ok", "bad", "stale", "ok")


def fixture():
    runs = [dict(case=case, boots=dict(full=1, edge=1, micro=int(case == "ok")),
                 trace=list(view.TRACE[case]), result=view.TRACE[case][-1][6:], elapsed_ms=2222)
            for case in ORDER]
    return dict(schema="paos.link.v1", mode="exercise", bundle_sha256=PIN, physical="not_run",
                runs=runs, revoked_exports_denied=2, elapsed_ms=12001)


def render(data):
    return view.render(json.dumps(data).encode(), PIN)


class ViewTests(unittest.TestCase):
    def test_page(self):
        page = render(fixture())
        for text in (PIN, "13</strong>", "12.001 s", "TCP + mTLS", "UART", "可信串口",
                     "ESP32-S3", "FULL DENY", "FULL TLS REJECT", "default-src 'none'"):
            self.assertIn(text, page)
        self.assertEqual(page.count("FULL RESULT 1 LUX 12"), 3)
        self.assertEqual(page.count("Stayed off"), 2)
        for text in ("<script", "<form", "<iframe", "https://"):
            self.assertNotIn(text, page)

    @unittest.skipUnless(sys.platform == "linux", "Linux FD inheritance")
    def test_with_relay(self):
        from .test_relay import TestLink
        data = fixture()
        data["runs"] = [dict(TestLink().exercise(case), elapsed_ms=1234) for case in ORDER]
        self.assertEqual(render(data).count("1.234 s"), 5)

    def test_each_event_and_guest(self):
        for i, case in enumerate(ORDER):
            for j in range(len(view.TRACE[case])):
                data = fixture()
                del data["runs"][i]["trace"][j]
                with self.subTest(run=i, event=j), self.assertRaises(ValueError):
                    render(data)
            for role in ("full", "edge", "micro"):
                data = fixture()
                boots = data["runs"][i]["boots"]
                for bad in (1 - boots[role], float(boots[role]), bool(boots[role])):
                    boots[role] = bad
                    with self.subTest(run=i, role=role, bad=bad), self.assertRaises(ValueError):
                        render(data)

    def test_reject_mutations(self):
        runs = fixture()["runs"]
        for fields in (dict(schema="paos.triad.v1"), dict(mode="read"), dict(private="secret"),
                       dict(physical="ok"), dict(elapsed_ms=False), dict(elapsed_ms=100),
                       dict(revoked_exports_denied=1), dict(revoked_exports_denied=2.0),
                       dict(runs=runs[::-1]), dict(runs=runs[:-1]), dict(runs=runs + runs[:1])):
            with self.subTest(keys=fields.keys()), self.assertRaises(ValueError):
                render(dict(fixture(), **fields))
        for fields in (dict(case="ok"), dict(result="FULL DENY"), dict(elapsed_ms=0),
                       dict(elapsed_ms=True), dict(extra="<script>"), dict(boots={}),
                       dict(trace=view.TRACE["bad"]), dict(elapsed_ms=2**31)):
            data = fixture()
            data["runs"][3].update(fields)
            with self.subTest(keys=fields.keys()), self.assertRaises(ValueError):
                render(data)

    def test_invalid_data(self):
        raw = json.dumps(fixture()).encode()
        for bad in (b"\xff", b" " * view.LIMIT + raw, raw + raw,
                    raw.replace(b'"full": 1', b'"full": 1, "full": 1')):
            with self.assertRaises(ValueError):
                view.render(bad, PIN)
        for bad_pin in (PIN.upper(), PIN[:-1], "ab" * 32, "<script>"):
            with self.assertRaises(ValueError):
                view.render(raw, bad_pin)

    def test_cli(self):
        with TemporaryDirectory() as temp:
            path = Path(temp).resolve() / "report.json"
            cmd = [sys.executable, "-B", "-m", "distribution.link.view", str(path), "--sha256", PIN]
            path.write_bytes(json.dumps(fixture()).encode())
            result = subprocess.run(cmd, timeout=20, capture_output=True, check=True)
            self.assertEqual(result.stdout.decode("utf-8"), render(fixture()))
            path.write_bytes(b'{"private":"must-not-echo"}')
            bad = subprocess.run(cmd, timeout=20, capture_output=True)
            self.assertEqual(bad.returncode, 1)
            self.assertFalse(bad.stdout)
            self.assertNotIn(b"must-not-echo", bad.stderr)
