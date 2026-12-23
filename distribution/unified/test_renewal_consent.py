"""Synthetic stopped pairs only. / 仅使用合成停机卷对。"""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import time
from unittest import TestCase, skipUnless
from unittest.mock import patch

from . import renewal_consent as consent


BUILD = "a"*64


@skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account")
class Consent(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.now = int(time()) + 10
        self.clock = self.enterContext(patch.object(consent, "time_ns", return_value=self.now*10**9))
        self.state = dict(build=BUILD, boots=1, completed=1, allowed=False,
                          pins=dict(desktop="1"*64, edge="2"*64),
                          devices=dict(desktop="3"*16, edge="4"*16))
        self.save()
        self.dates = {role: (self.now-100, self.now+offset)
                      for role, offset in (("desktop", 400), ("edge", 500), ("ca", 600))}
        self.pair = self.enterContext(patch.object(consent, "_pair", return_value=(self.dates, 0)))

    def save(self):
        path = self.root / "checkpoint.json"
        path.write_text(json.dumps(self.state, sort_keys=True)+"\n", encoding="ascii")
        path.chmod(0o600)

    def validate(self, req):
        consent.validate(req, self.root, BUILD, consent.fingerprint(req))

    def test_window(self):
        req = consent.request(self.root, BUILD)
        self.assertNotEqual(req["nonce"], consent.request(self.root, BUILD)["nonce"])
        self.assertEqual(req["expires_utc"], self.now+300)
        self.clock.return_value += 299*10**9
        self.validate(json.loads(json.dumps(req, sort_keys=True)))
        self.clock.return_value += 10**9
        self.assertRaises(consent.ConsentError, self.validate, req)
        self.clock.return_value = (self.now-1)*10**9
        self.assertRaises(consent.ConsentError, self.validate, req)

    def test_short_ca_and_clock(self):
        self.dates["ca"] = (self.now, self.now+3)
        self.assertEqual(consent.inspect(self.root, BUILD)["remaining_seconds"], 3)
        req = consent.request(self.root, BUILD)
        self.assertEqual(req["expires_utc"], self.now+3)
        self.clock.side_effect = [self.now*10**9, self.now*10**9-1]
        self.assertRaises(consent.ConsentError, consent.inspect, self.root, BUILD)
        self.clock.side_effect = None
        self.clock.return_value += 3*10**9
        self.assertRaises(consent.ConsentError, consent.request, self.root, BUILD)

    def test_exact_request(self):
        req = consent.request(self.root, BUILD)
        for confirmation in (None, True, "", "0"*64, consent.fingerprint(req)+" "):
            self.assertRaises(consent.ConsentError, consent.validate, req, self.root, BUILD, confirmation)
        for key, value in (("build", "b"*64), ("scope", "launch"), ("allowed", 0),
                           ("boots", True), ("extra", ""), ("epoch", "c"*64), ("devices", {}),
                           ("pins", {}), ("nonce", "a"), ("expires_utc", self.now+301)):
            with self.subTest(key=key):
                self.assertRaises(consent.ConsentError, self.validate, {**req, key: value})

    def test_changed_pair(self):
        req = consent.request(self.root, BUILD)
        self.state["pins"]["edge"] = "9"*64
        self.save()
        self.assertRaises(consent.ConsentError, self.validate, req)
        self.state["allowed"] = True
        self.save()
        self.assertRaises(consent.ConsentError, consent.request, self.root, BUILD)
        for name in ("pending", "next", "demo-final.json"):
            path = self.root / name
            path.touch()
            self.assertRaises(consent.ConsentError, consent.inspect, self.root, BUILD)
            path.unlink()


@skipUnless(sys.platform == "linux" and os.geteuid() != 0, "ordinary Linux account")
class StoppedPair(TestCase):
    def test_device_binding_and_read_only(self):
        from ..fabric import enroll
        from ..resident import identity
        from .test_audit import _build, _stamp, _write

        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        folder = root / "volumes"
        folder.mkdir(mode=0o700)
        enroll.provision(root / "keys", approve=True)
        pins, devices = {}, {}
        for role in ("desktop", "edge"):
            tree = root / role
            session = tree / "session"
            session.mkdir(mode=0o700, parents=True)
            tree.chmod(0o755)
            _write(tree / "PAOS-RESIDENT-90", b"PAOS-ASSIST-60\n", 0o644)
            _write(tree / ".resident-role", role.encode("ascii")+b"\n")
            (tree / "users").mkdir(mode=0o700)
            if role == "desktop":
                _write(tree / "users/reports.json", b"{}")
            credentials = tree / "enroll"
            (root / "keys" / role).rename(credentials)
            with (patch.multiple(identity, ROOT=session, STATE=credentials),
                  patch.dict(os.environ, RESIDENT_FRESH="1")):
                device = identity.boot(role)
                if role == "desktop":
                    device.allow()
                    device.revoke()
                devices[role] = device.device
            _write(session / "core.db", b"synthetic")
            _write(session / "core.lock", b"")
            _write(credentials / "role", role.encode("ascii")+b"\n")
            image = folder / (role+".img")
            _build(tree, image, role, None)
            pins[role] = sha256(image.read_bytes()).hexdigest()
        before = _stamp(folder)
        state = dict(build=BUILD, allowed=False, completed=1, boots=1, devices=devices, pins=pins)
        path = root / "checkpoint.json"
        _write(path, (json.dumps(state, sort_keys=True)+"\n").encode("ascii"))
        req = consent.request(root, BUILD)
        consent.validate(req, root, BUILD, consent.fingerprint(req))
        devices["desktop"], devices["edge"] = devices["edge"], devices["desktop"]
        path.write_text(json.dumps(state, sort_keys=True)+"\n", encoding="ascii")
        self.assertRaises(consent.ConsentError, consent.inspect, root, BUILD)
        self.assertEqual(before, _stamp(folder))
