"""Package admission and registry invariants, with no disk or network.
纯内存验证包准入和注册表约束，不访问磁盘或网络。
"""
from copy import deepcopy
from hashlib import sha256
import json
import unittest
from unittest.mock import patch

from . import package_store as store, wasm_app


_APP = "org.example.notes"
_BASE = dict(api=1, id=_APP, cap="file.inspect", version=1, wasm="")
# run(x) = x. This is a complete module. / 完整的原值返回模块。
_WASM = "0061736d0100000001060160017f017f030201000707010372756e00000a0601040020000b"


def _pinned(raw):
    return raw, sha256(raw).hexdigest()


def _package(**fields):
    obj = dict(_BASE, **fields)
    return _pinned(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("ascii"))


class Registry(unittest.TestCase):
    def setUp(self):
        self.registry = store.new()

    def rejected(self, method, *args):
        before = deepcopy(self.registry)
        with self.assertRaises(ValueError):
            method(self.registry, *args)
        self.assertEqual(self.registry, before)

    def test_declarative_and_detached_views(self):
        raw, pin = _package()
        self.assertEqual(store.parse(raw, pin), _BASE)
        info = store.install(self.registry, raw, pin)
        self.assertEqual(info, dict(id=_APP, version=1, cap="file.inspect", pin=pin, kind="declarative"))
        self.assertEqual(store.list_apps(self.registry), [info])
        view = store.resolve(self.registry, _APP, pin)
        view.clear()
        info.clear()
        store.list_apps(self.registry)[0].clear()
        self.assertEqual(store.resolve(self.registry, _APP, pin), _BASE)
        self.assertEqual(store.new(), {})
        self.assertIsNone(store.validate(json.loads(json.dumps(self.registry))))

    def test_real_wasm_checked_without_execution(self):
        app_id = ".".join(["a" * 12] * 3)
        raw, pin = _package(id=app_id, version=999, cap="memory.read", wasm=_WASM)
        with patch.object(wasm_app, "execute", side_effect=AssertionError("executed")):
            info = store.install(self.registry, raw, pin)
            self.assertEqual(info, dict(id=app_id, version=999, cap="memory.read", pin=pin, kind="wasm"))
            self.assertEqual(store.resolve(self.registry, app_id, pin)["wasm"], _WASM)
        for code in (_WASM.upper(), _WASM[:-2], _WASM + "00", "00", "a", "ff 00",
                     "ab\n", "xy", 1, None, "00"*513):
            self.rejected(store.install, *_package(wasm=code))

    def test_wire_bound_before_module_decoder(self):
        with patch.object(wasm_app, "validate") as validate:
            self.rejected(store.install, *_package(wasm="11"*513))
            validate.assert_not_called()
            store.parse(*_package(wasm="11"*512))
            validate.assert_called_once_with(b"\x11"*512)

    def test_strict_json_and_pin(self):
        raw, pin = _package()
        for bad in (raw + b"\n", b" " + raw, raw + raw, raw + b"\0", b"\xff", b"",
                    raw.replace(b'"api":1', b'"api":1,"api":1'), raw.replace(b"notes", b"n\\u006ftes"),
                    json.dumps(_BASE, separators=(",", ":")).encode(), b"null", b"[]", b"{}",
                    b'{"api":1}', b" " * 1281):
            self.rejected(store.install, *_pinned(bad))
        for bad in (pin.upper(), pin[:-1], pin + "\n", "0"*64, pin.encode(), None):
            self.rejected(store.install, raw, bad)
        for bad in (bytearray(raw), raw.decode(), memoryview(raw), None):
            self.rejected(store.install, bad, pin)

    def test_types_and_allowlist(self):
        for app_id in ("a.b", "a.b.c.d", ".a.b", "a..b", "a.b.c\n", "a.B.c", "a.b.1",
                       "a.b.中", "a.b." + "x"*13, None, []):
            self.rejected(store.install, *_package(id=app_id))
        for key, values in (("api", [True, 1.0, 0, 2, "1"]), ("version", [True, 1.0, "1", 0, 1000]),
                            ("cap", ["file.protect", "file.write", "memory.read ", [], None])):
            for value in values:
                self.rejected(store.install, *_package(**{key: value}))
        self.rejected(store.install, *_package(grant=True))

    def test_upgrade_reinstall_and_wrong_pin(self):
        _, first = _package()
        store.install(self.registry, *_package())
        second = store.install(self.registry, *_package(version=2, wasm=_WASM))["pin"]
        for method in (store.remove, store.resolve):
            self.rejected(method, _APP, first)
            self.rejected(method, "other.app.id", second)
            self.rejected(method, [], second)
        for installed in (True, False):
            if not installed:
                self.assertIs(store.remove(self.registry, _APP, second), True)
                self.registry = json.loads(json.dumps(self.registry))
                self.assertEqual(store.list_apps(self.registry), [])
                self.rejected(store.resolve, _APP, second)
                self.rejected(store.remove, _APP, second)
            self.rejected(store.install, *_package(version=1))
            self.rejected(store.install, *_package(version=2))
            self.rejected(store.install, *_package(version=3, cap="memory.read"))
        self.assertEqual(store.install(self.registry, *_package(version=3))["version"], 3)

    def test_lifetime_slots_and_sorting(self):
        ids = [f"a.b.{letter}" for letter in "hgfedcba"]
        for app_id in ids:
            store.install(self.registry, *_package(id=app_id))
        self.assertEqual([app["id"] for app in store.list_apps(self.registry)], sorted(ids))
        self.rejected(store.install, *_package())
        store.remove(self.registry, ids[0], _package(id=ids[0])[1])
        self.rejected(store.install, *_package())
        store.install(self.registry, *_package(id=ids[0], version=2))
        self.assertEqual(len(store.list_apps(self.registry)), 8)

    def test_corrupt_unrelated_entry_blocks_all_operations(self):
        _, pin = _package()
        store.install(self.registry, *_package())
        other = "a.b.c"
        store.install(self.registry, *_package(id=other))
        valid = self.registry[other]
        for bad in (None, {}, dict(valid, version=True), dict(valid, cap="memory.read"),
                    dict(valid, pin=None), dict(valid, raw=None), dict(valid, extra=True),
                    dict(valid, raw=valid["raw"] + "\n"), dict(valid, pin=pin),
                    dict(self.registry[_APP]), dict(valid, version=0, pin=None, raw=None)):
            self.registry[other] = bad
            self.rejected(store.validate)
            self.rejected(store.list_apps)
            self.rejected(store.resolve, _APP, pin)
            self.rejected(store.remove, _APP, pin)
            self.rejected(store.install, *_package(version=2))
