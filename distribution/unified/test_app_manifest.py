"""Offline manifest admission tests. / 声明式应用清单离线准入测试。"""
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

from . import app_manifest


SAMPLE = dict(api=1, id="org.demo.meter", capability="memory.read", view="available_mib")
RAW = json.dumps(SAMPLE, separators=(",", ":")).encode("ascii")
PIN = sha256(RAW).hexdigest()


class ManifestTests(unittest.TestCase):
    def reject(self, raw):
        self.assertRaises(ValueError, app_manifest.parse, raw, sha256(raw).hexdigest())

    def test_both_views_and_id_limits(self):
        """Accept both bounded views and fresh results. / 接受两种视图，结果相互独立。"""
        for name in ("a.b.c", "org.demo.meter", ".".join(["a" * 16] * 3)):
            for view in ("available_mib", "total_mib"):
                expected = dict(SAMPLE, id=name, view=view)
                raw = json.dumps(expected, sort_keys=True).encode("ascii")
                pin = sha256(raw).hexdigest()
                result = app_manifest.parse(raw, pin)
                self.assertEqual(result, expected)
                result.clear()
                self.assertEqual(app_manifest.parse(raw, pin), expected)

    def test_exact_bytes_before_json(self):
        """Reject changed bytes even when JSON semantics match. / 即使语义相同也拒绝字节变化。"""
        with patch.object(app_manifest.json, "loads") as load:
            for pin in (None, True, PIN.encode(), "0"*64, PIN.upper(), PIN[:-1], PIN+"\n"):
                self.assertRaises(ValueError, app_manifest.parse, RAW, pin)
            for raw in (None, bytearray(RAW), memoryview(RAW), RAW.decode(), RAW+b"\n",
                        RAW.replace(b"available_mib", b"total_mib")):
                self.assertRaises(ValueError, app_manifest.parse, raw, PIN)
            for raw in (b"", RAW.ljust(1025), RAW+b"\xff"):
                self.reject(raw)
            load.assert_not_called()
        raw = RAW.ljust(1024)
        self.assertEqual(app_manifest.parse(raw, sha256(raw).hexdigest()), SAMPLE)

    def test_duplicate_and_malformed_json(self):
        """Reject duplicate keys including escaped aliases. / 拒绝重复键及其转义别名。"""
        for raw in (b"[]", b"null", b"1", b"{}", RAW[:-1], RAW+b"{}", b"["*1024,
                    b'{"api":1,' + RAW[1:], br'{"\u0061pi":2,' + RAW[1:],
                    b'{"view":"total_mib",' + RAW[1:], RAW.replace(b":1,", b":NaN,")):
            self.reject(raw)

    def test_exact_fields_and_capabilities(self):
        """Reject executable instructions and alternate permissions. / 拒绝可执行指令和其他权限。"""
        for field in SAMPLE:
            self.reject(json.dumps({k: v for k, v in SAMPLE.items() if k != field}).encode())
        for field in ("entrypoint", "code", "path", "pin", "permissions"):
            self.reject(json.dumps({**SAMPLE, field: "extra"}).encode())
        for field, values in {
            "api": (True, False, 1.0, 0, 2, "1", None, []),
            "id": (None, {}, "a.b", "a.b.c.d", ".b.c", "a..c", "a.b.", "A.b.c",
                   "a.1.c", "a.b-c.d", "a/b.c.d", "a.b.c\n", "é.b.c", "a." + "b"*17 + ".c"),
            "capability": ("memory.write", "memory.*", ["memory.read"], None),
            "view": ("raw", "available_mib ", "TOTAL_MIB", None, {}, ["available_mib"]),
        }.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    self.reject(json.dumps({**SAMPLE, field: value}).encode())
