"""Linux owner console resource boundaries. / Linux 所有者控制台资源边界。"""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import broker, documents


_DOC = dict(id="lab.test.inspect", pin="a" * 64, version=1, cap="documents.read")
_SYS = dict(id="lab.test.monitor", pin="b" * 64, version=1, cap="resources.read")


@unittest.skipUnless(sys.platform == "linux", "Linux Full broker")
class Resources(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.b = broker.Broker(self.root)
        self.docs = self.root / "docs" / "notes"
        self.docs.mkdir()
        self.file = self.docs / "文档.txt"
        self.file.write_text("中文\nhello\t1", encoding="utf8")

    def grant(self, actor="owner", scope="notes", ttl=30):
        self.b.grant(_DOC, actor, scope, ttl)

    def read(self, actor="owner"):
        return self.b.snapshot(_DOC, actor)

    def test_no_access_without_grant(self):
        with patch.object(broker, "_read", side_effect=AssertionError):
            for check in (self.b.authorize, self.b.changed, self.b.snapshot):
                with self.assertRaises(ValueError):
                    check(_DOC, "owner")
            self.grant()
            self.assertTrue(self.b.authorize(_DOC, "owner"))
            self.b.revoke(_DOC, "owner")
            with self.assertRaises(ValueError):
                self.b.changed(_DOC, "owner")

    def test_scope_and_wire_encoding(self):
        with self.assertRaises(ValueError):
            self.read()
        for scope in ("", ".", "..", "notes/..", "/root", "a/b", "notes\n", "-"):
            with self.subTest(scope=scope), self.assertRaises(ValueError):
                self.grant(scope=scope)
        for ttl in (0, -1, True, 86401):
            with self.assertRaises(ValueError):
                self.grant(ttl=ttl)
        self.grant()
        for change in (dict(pin="b"*64), dict(version=2), dict(cap="resources.read"),
                       dict(id="lab.other.inspect"), dict(id="../reports")):
            with self.assertRaises(ValueError):
                self.b.snapshot(dict(_DOC, **change), "owner")
        (self.docs / "empty").touch()
        _, data = self.read()
        self.assertEqual(data, ("file\t656d707479\t\nfile\t" + self.file.name.encode().hex()
                                + "\t" + self.file.read_bytes().hex() + "\nprior\t\n").encode())

    def test_recheck_before_publish_and_after_regrant(self):
        self.grant()
        token, _ = self.read()
        self.b.revoke(_DOC, "owner")
        self.grant()
        with self.assertRaises(ValueError):
            self.b.commit(_DOC, "owner", token, "stale")
        token, _ = self.read()
        self.file.write_bytes(b"revised")
        with self.assertRaises(ValueError):
            self.b.commit(_DOC, "owner", token, "stale")
        self.assertEqual(self.b.history(_DOC), [])

    def test_owner_and_ai_intersection(self):
        with self.assertRaises(ValueError):
            self.grant("ai")
        self.grant()
        (self.docs.parent / "public").mkdir()
        with self.assertRaises(ValueError):
            self.grant("ai", "public")
        self.grant("ai")
        token, _ = self.read("ai")
        with self.assertRaises(ValueError):
            self.b.commit(_DOC, "owner", token, "x")
        self.b.revoke(_DOC, "ai")
        with self.assertRaises(ValueError):
            self.read("ai")
        self.read()
        self.grant("ai")
        self.b.revoke(_DOC, "owner")
        self.grant()
        with self.assertRaises(ValueError):
            self.read("ai")
        self.b.invalidate(_DOC["id"])
        with self.assertRaises(ValueError):
            self.read()

    def test_expired_owner_stops_ai_even_during_write(self):
        with patch.object(broker.time, "monotonic", return_value=10) as clock:
            self.grant(ttl=1)
            self.grant("ai")
            token, _ = self.read("ai")
            def expire(_):
                clock.return_value = 11
            with patch.object(os, "fsync", side_effect=expire), self.assertRaises(ValueError):
                self.b.commit(_DOC, "ai", token, "late")
            self.assertEqual(self.b.history(_DOC), [])
            with self.assertRaises(ValueError):
                self.read("ai")

    def test_prohibit_alias_or_special_file(self):
        self.grant()
        target = self.root / "outside"
        target.write_bytes(b"private")
        alias = self.docs / "link"
        for create in (lambda: alias.symlink_to(target), lambda: os.link(target, alias),
                       lambda: os.mkfifo(alias)):
            create()
            with self.assertRaises((ValueError, OSError)):
                self.read()
            alias.unlink()
        self.docs.rename(self.root / "moved")
        self.docs.mkdir()
        with self.assertRaises(ValueError):
            self.read()
        self.docs.rmdir()
        self.docs.symlink_to(self.root / "moved")
        with self.assertRaises(OSError):
            self.grant()

    def test_reject_non_text_or_oversize(self):
        self.grant()
        for content in (b"\xff", b"bad\x00", b"a" * (broker._TEXT+1)):
            self.file.write_bytes(content)
            with self.assertRaises(ValueError):
                self.read()
        self.file.write_bytes(b"x" * broker._TEXT)
        token, packet = self.read()
        self.assertLessEqual(len(packet), 2 * 1024**2)
        with self.assertRaises(ValueError):
            self.b.commit(_DOC, "owner", token, "z" * (broker._REPORT + 1))
        for i in range(broker._FILES):
            (self.docs / str(i)).touch()
        with self.assertRaises(ValueError):
            self.read()

    def test_reopen_event_and_private_report(self):
        self.grant()
        self.assertTrue(self.b.changed(_DOC, "owner"))
        token, _ = self.read()
        self.b.commit(_DOC, "owner", token, "ok")
        with self.assertRaises(ValueError):
            self.b.commit(_DOC, "owner", token, "replay")
        self.b = broker.Broker(self.root)
        self.assertEqual(self.b.history(_DOC), ["ok"])
        self.assertEqual(self.b.history(dict(_DOC, pin="c"*64)), [])
        with self.assertRaises(ValueError):
            self.read()
        self.grant()
        self.assertFalse(self.b.changed(_DOC, "owner"))
        self.assertTrue(self.read()[1].endswith(b"prior\t6f6b\n"))
        self.grant("ai")
        self.assertTrue(self.read("ai")[1].endswith(b"prior\t\n"))
        self.file.write_bytes(b"now")
        self.assertTrue(self.b.changed(_DOC, "owner"))
        (self.docs.parent / "other").mkdir()
        self.grant(scope="other")
        self.assertEqual(self.read()[1], b"prior\t\n")

    def test_atomic_save_fails_closed(self):
        self.grant()
        token, _ = self.read()
        self.b.commit(_DOC, "owner", token, "initial")
        token, _ = self.read()
        with patch.object(os, "replace", side_effect=OSError("disk")), self.assertRaises(OSError):
            self.b.commit(_DOC, "owner", token, "next")
        self.assertEqual(self.b.history(_DOC), ["initial"])
        self.assertEqual(len(list((self.root / "reports").iterdir())), 1)
        with patch.object(os, "fsync", side_effect=[None, OSError("dir")]), self.assertRaises(OSError):
            self.b.commit(_DOC, "owner", token, "next")
        self.assertEqual(self.b.history(_DOC), ["initial", "next"])
        with self.assertRaises(ValueError):
            self.b.commit(_DOC, "owner", token, "duplicate")

    def test_regular_resource_snapshot_and_retention(self):
        with self.assertRaises(ValueError):
            self.b.grant(_SYS, "owner", "notes", 10)
        self.b.grant(_SYS, "owner", "-", 30)
        for n in range(10):
            token, packet = self.b.snapshot(_SYS, "owner")
            self.assertRegex(packet, rb"^cpu\t[1-9][0-9]*\nmem\t[0-9]+\ndisk\t[0-9]+\nprior\t[0-9a-f]*\n$")
            self.b.commit(_SYS, "owner", token, str(n))
        self.assertEqual(self.b.history(_SYS), [str(n) for n in range(2, 10)])
        self.assertEqual(self.b.history(_DOC), [])

    def test_owner_edit_then_forget_during_run(self):
        documents.put(self.root, "draft", "文档", b"first")
        self.grant(scope="draft")
        token, _ = self.read()
        self.b.commit(_DOC, "owner", token, "done")
        self.assertFalse(self.b.changed(_DOC, "owner"))
        documents.put(self.root, "draft", "文档", b"edited")
        self.assertTrue(self.b.changed(_DOC, "owner"))
        token, data = self.read()
        self.assertIn(b"edited".hex().encode(), data)
        self.b.forget(_DOC)
        with self.assertRaises(ValueError):
            self.b.commit(_DOC, "owner", token, "lost")
        self.assertEqual(self.b.history(_DOC), [])
        self.assertEqual((self.docs.parent / "draft" / "文档").read_bytes(), b"edited")
        self.b.forget(_DOC)
        self.b = broker.Broker(self.root)
        self.assertEqual(self.b.history(_DOC), [])

    def test_owner_put_limits_and_sync_failure(self):
        for name in ("..", "", "a/b", "\\other", "\x00", "test\n", "x"*256):
            with self.assertRaises(ValueError):
                documents.put(self.root, "notes", name, b"test")
        for content in (b"z\x00", b"\xff", b"y"*broker._TEXT):
            with self.assertRaises(ValueError):
                documents.put(self.root, "notes", "other", content)
        documents.put(self.root, "notes", self.file.name, b"x"*broker._TEXT)
        with patch.object(os, "fsync", side_effect=OSError("failure")), self.assertRaises(OSError):
            documents.put(self.root, "notes", self.file.name, b"next")
        self.assertEqual(self.file.stat().st_size, broker._TEXT)
        self.assertEqual(list(self.docs.iterdir()), [self.file])
        self.assertEqual(list(self.docs.parent.iterdir()), [self.docs])
        with patch.object(documents, "_FILES", 1), self.assertRaises(ValueError):
            documents.put(self.root, "notes", "other", b"")

    def test_owner_put_reject_alias(self):
        (self.docs.parent / "alias").symlink_to(self.docs)
        with self.assertRaises(OSError):
            documents.put(self.root, "alias", "new", b"content")
        (self.docs / "bad").symlink_to(self.file)
        with self.assertRaises(ValueError):
            documents.put(self.root, "notes", "bad", b"content")
        self.assertNotEqual(self.file.read_bytes(), b"content")

    def test_durable_event_cursor_outlives_report_eviction(self):
        self.grant()
        old, _ = self.read()
        self.b.commit(_DOC, "owner", old, "initial")
        self.grant("ai")
        for n in range(broker._HISTORY):
            token, _ = self.read("ai")
            self.b.commit(_DOC, "ai", token, str(n))
        self.assertNotIn("initial", self.b.history(_DOC))
        with self.assertRaises(ValueError):
            self.b.commit(_DOC, "owner", old, "stale")
        self.b = broker.Broker(self.root)
        self.grant()
        self.assertFalse(self.b.changed(_DOC, "owner"))
        documents.put(self.root, "notes", "other", b"new")
        self.assertTrue(self.b.changed(_DOC, "owner"))

    def test_file_isolation_and_recheck(self):
        app = dict(_DOC, cap="files.read")
        scope = "notes/" + self.file.name
        for invalid in ("notes", "notes/.", "notes/..", "notes/", "notes//x", "notes/../x",
                        "notes/a\\b", "notes/a\n", "notes/" + "x"*256, "../x", "/x", "-"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.b.grant(app, "owner", invalid, 10)
        self.b.grant(app, "owner", scope, 10)
        with self.assertRaises(ValueError):
            self.b.grant(app, "ai", "notes/other", 10)
        self.b.grant(app, "ai", scope, 10)
        other = self.docs / "other"
        other.write_bytes(b"not visible")
        token, data = self.b.snapshot(app, "ai")
        self.assertEqual(data, broker._single(self.file.name, self.file.read_bytes()) + b"prior\t\n")
        other.write_bytes(b"edited")
        self.b.commit(app, "ai", token, "done")
        token, _ = self.b.snapshot(app, "ai")
        self.file.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.b.commit(app, "ai", token, "stale")
        self.file.unlink()
        self.file.symlink_to(other)
        with self.assertRaises(ValueError):
            self.b.snapshot(app, "ai")
        self.b = broker.Broker(self.root)
        self.assertEqual(self.b.history(app), ["done"])
        self.b.grant(app, "owner", "notes/other", 10)
        self.b.grant(app, "ai", "notes/other", 10)
        self.assertTrue(self.b.snapshot(app, "ai")[1].endswith(b"prior\t\n"))

    def test_bounded_session_events(self):
        app = dict(_SYS, cap="events.read")
        with self.assertRaises(ValueError):
            self.b.record_event("put private")
        self.b.grant(app, "owner", "-", 30)
        for _ in range(40):
            self.b.record_event("put")
        token, data = self.b.snapshot(app, "owner")
        self.assertEqual(data, broker._single("events.txt", b"put\n"*32) + b"prior\t\n")
        self.b.commit(app, "owner", token, "ok")
        self.b = broker.Broker(self.root)
        with self.assertRaises(ValueError):
            self.b.snapshot(app, "owner")
        self.b.grant(app, "owner", "-", 30)
        self.assertEqual(self.b.snapshot(app, "owner")[1],
                         broker._single("events.txt", b"") + b"prior\t6f6b\n")

    def test_system_views_gated_and_revocable(self):
        for cap in ("network.read", "process.read", "devices.read"):
            app = dict(_SYS, cap=cap)
            name = cap.split(".")[0] + ".json"
            with patch("distribution.preview.system_views.sample", return_value=[(name, "{}")]) as sample:
                with self.assertRaises(ValueError):
                    self.b.grant(app, "owner", "notes", 30)
                with self.assertRaises(ValueError):
                    self.b.snapshot(app, "owner")
                sample.assert_not_called()
                self.b.grant(app, "owner", "-", 30)
                self.b.grant(app, "ai", "-", 30)
                token, raw = self.b.snapshot(app, "ai")
                sample.assert_called_once_with(cap)
                self.assertEqual(raw, broker._single(name, b"{}") + b"prior\t\n")
                self.b.revoke(app, "owner")
                with self.assertRaises(ValueError):
                    self.b.commit(app, "ai", token, "late")
                self.assertEqual(self.b.history(app), [])
