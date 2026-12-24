"""Shared snapshot boundaries. / 共享快照边界测试。"""
from hashlib import sha256
import json
import unittest

from . import documents, journal, notes, recovery_guest, shared_codec


def _wire(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")


class SharedCodecTests(unittest.TestCase):
    def setUp(self):
        self.empty = dict(generation=0, status="absent", result=None)
        self.state = dict(generation=1, identity="a" * 64, root={"a": "A"}, work={}, meter=self.empty)
        self.done = dict(generation=4, status="done", result=0, identity=self.state["identity"],
                         app=recovery_guest._METER.decode("ascii"), pin=recovery_guest._PIN)

    def reject(self, state):
        with self.subTest(state=state):
            with self.assertRaises(ValueError):
                shared_codec.encode(state)
            with self.assertRaises(ValueError):
                shared_codec.decode(_wire(state), state.get("generation", 1))

    def roundtrip(self, state):
        data = shared_codec.encode(state)
        self.assertEqual(data, _wire(state))
        self.assertEqual(shared_codec.decode(data, state["generation"]), state)

    def test_independent_folders_and_meter_generation(self):
        self.roundtrip(self.state)
        files = {str(i).zfill(documents.NAME_LIMIT): "Z" * notes.LIMIT
                 for i in range(documents.MAX_FILES)}
        for meter in (self.done, dict(self.done, generation=3, status="uncertain", result=None),
                      dict(self.done, generation=6, status="removed", result=1536)):
            self.roundtrip(dict(self.state, generation=(1 << 64) - 1, root=files,
                                work=dict.fromkeys(files, "9" * notes.LIMIT), meter=meter))

    def test_minimum_generation_counts_folders_once_each(self):
        files = {"a": "", "b": ""}
        for root, work, minimum in (({}, {}, 4), (files, {}, 5), ({}, files, 5), (files, files, 6)):
            state = dict(self.state, generation=minimum, root=root, work=work, meter=self.done)
            self.roundtrip(state)
            self.reject(dict(state, generation=minimum - 1))
        self.reject(dict(self.state, root={}, generation=5, meter=self.done))
        self.reject(dict(self.state, work=files))
        self.roundtrip(dict(self.state, work=files, generation=2))

    def test_invalid_envelope(self):
        for generation in (0, -1, True, 1.0, 1 << 64):
            self.reject(dict(self.state, generation=generation))
        for identity in ("A" * 64, "a" * 63, "0" * 65, "g" * 64, None):
            self.reject(dict(self.state, identity=identity))
        self.reject(dict(self.state, extra=None))
        for key in self.state:
            state = self.state.copy()
            del state[key]
            self.reject(state)

    def test_folder_limits(self):
        for folder in ("root", "work"):
            for files in ([], {"": ""}, {"A": ""}, {"a/b": ""}, {"a" * 13: ""},
                          {"a": "x" * 91}, {"a": "\n"}, {"a": "é"}, {"a": None},
                          {str(i): "" for i in range(9)}):
                self.reject(dict(self.state, generation=2, **{folder: files}))

    def test_meter_identity_manifest_and_reachability(self):
        self.reject(dict(self.state, meter=self.done))
        other = self.done["app"] + "\n"
        for meter in ([], {}, dict(self.empty, generation=False), dict(self.empty, denied=True),
                      dict(self.empty, result=0), dict(self.empty, status="installed"),
                      dict(self.done, identity="b" * 64), dict(self.done, pin="0" * 64),
                      dict(self.done, app=other, pin=sha256(other.encode("ascii")).hexdigest()),
                      dict(self.done, app=other), dict(self.done, result=True),
                      dict(self.done, result=1537), dict(self.done, generation=4.0),
                      dict(self.done, generation=3), dict(self.done, status="uncertain"),
                      dict(self.done, result=None), dict(self.done, denied=False)):
            self.reject(dict(self.state, generation=9, meter=meter))

    def test_wire_corruption_and_journal_binding(self):
        data = _wire(self.state)
        for generation in (True, 1.0, 2):
            with self.assertRaises(ValueError):
                shared_codec.decode(data, generation)
        for bad in (None, bytearray(data), b"", b"\xff", b"[]", data[:-1], data + b" ",
                    b"[" * journal.MAX_BYTES, b" " * (journal.MAX_BYTES + 1),
                    data.replace(b'"a":"A"', b'"a":"B","a":"A"'),
                    data.replace(b'"status":', b'"status":"done","status":'),
                    data.replace(b'"generation":1', b'"generation":2,"generation":1')):
            with self.assertRaises(ValueError):
                shared_codec.decode(bad, 1)
