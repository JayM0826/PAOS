"""Check the offline report against the UART relay. / 用中继验证离线报告。"""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from . import view


PIN = "ac" * 32


class ViewTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(schema="paos.autonomy.v1", base_sha256=PIN, boots=dict(view.BOOTS),
                         trace=list(view.TRACE), result="FULL DONE 1 12 ON",
                         build_ms=1200, elapsed_ms=8005)

    @unittest.skipUnless(sys.platform == "linux", "Linux serial peers")
    def test_relay(self):
        from . import test_relay
        fixture = test_relay.RelayTests()
        fixture.setUp()
        self.addCleanup(fixture.tearDown)
        data = fixture.exercise()
        data.update(build_ms=123, elapsed_ms=4567, base_sha256=PIN)
        page = view.render(json.dumps(data).encode(), PIN)
        for text in ("4.567 s", "0.123 s", PIN, "FULL DONE 1 12 ON",
                     "13</strong>", "Lost ACK", "Independent fault branches", "隔离故障分支"):
            self.assertIn(text, page)
        for text in ("<script", "<form", "do-not-record", "https://"):
            self.assertNotIn(text, page)

    def test_every_missing_event_denied(self):
        trace = self.data["trace"]
        for i in range(len(trace)):
            with self.subTest(index=i), self.assertRaises(ValueError):
                view.render(json.dumps(dict(self.data, trace=trace[:i] + trace[i + 1:])).encode(), PIN)

    def test_reject_mutations(self):
        for overrides in (dict(boots=dict(view.BOOTS, full=3.0)), dict(boots={}),
                          dict(trace=view.TRACE[::-1]), dict(result="<script>"),
                          dict(base_sha256="ba" * 32), dict(schema="paos.triad.v1"),
                          dict(elapsed_ms=False), dict(build_ms=2**31), dict(private="secret")):
            with self.subTest(keys=overrides.keys()), self.assertRaises(ValueError):
                view.render(json.dumps(dict(self.data, **overrides)).encode(), PIN)

    def test_invalid_json_and_pins(self):
        raw = json.dumps(self.data).encode()
        for bad in (raw + raw, b"\xff", b" " * view.LIMIT + raw, b'{"build_ms": 1,' + raw[1:]):
            with self.assertRaises(ValueError):
                view.render(bad, PIN)
        for bad_pin in (PIN.upper(), PIN[:-1], "", "<script>"):
            with self.assertRaises(ValueError):
                view.render(raw, bad_pin)

    def test_no_echo_on_failure(self):
        with TemporaryDirectory() as temp:
            path = Path(temp).resolve() / "report.json"
            path.write_text('{"private":"must-not-echo"}', encoding="ascii")
            p = subprocess.run([sys.executable, "-B", "-m", "distribution.autonomy.view",
                                str(path), "--sha256", PIN], timeout=15, capture_output=True)
            self.assertEqual(p.returncode, 1)
            self.assertEqual(p.stdout, b"")
            self.assertNotIn(b"must-not-echo", p.stderr)
