"""Synthetic snapshots only. / 仅使用合成盘面。"""
from hashlib import sha256
import json
import struct
import unittest

from .recovery_oracle import verify


_APP = '{"api":1,"id":"org.demo.meter","capability":"memory.read","view":"available_mib"}'


def record(task, gen, **changes):
    state = dict(identity="ab" * 32, app=_APP, pin=sha256(_APP.encode()).hexdigest(),
                 generation=gen, allowed=task == "pending", task=task,
                 files={"demo": "after" if task == "cancelled" else "before"},
                 result=123 if task == "done" else None)
    state.update(changes)
    return (json.dumps(state, sort_keys=True, separators=(",", ":")) + "\n").encode()


def disk(even=b"", odd=record("pending", 1), water=1, published=True):
    image = bytearray(1 << 20)
    struct.pack_into("4096s", image, 0, b"PAOS-JOURNAL-V1\n")
    for index, data in enumerate((even, odd)):
        start = 4096 + 69632 * index
        image[start + 4096:start + 4096 + len(data)] = data
        if index or published:
            generation = (3 if water == 3 else 1) if index else (2 if even else 0)
            header = struct.pack(">QI32s", generation, len(data), sha256(data).digest())
            struct.pack_into("4063s32sB", image, start, header, sha256(header).digest(), 0xa5)
    prefix = struct.pack(">Q", water)
    struct.pack_into("8s32s", image, 143360, prefix, sha256(b"high-water-v1" + prefix).digest())
    return bytes(image)


_CANCEL = record("cancelled", 2)
_INTENT = record("uncertain", 2)
_DONE = record("done", 3)


class OracleTests(unittest.TestCase):
    def test_phases_are_exclusive(self):
        samples = dict(seed=disk(), prepared=disk(_CANCEL, published=False),
                       committed=disk(_CANCEL, water=2), done=disk(_INTENT, _DONE, 3))
        for name, image in samples.items():
            self.assertIsNone(verify(image, name))
            for phase in samples:
                if phase != name:
                    self.assertRaises(ValueError, verify, image, phase)

    def test_shape(self):
        image = disk()
        for bad in (None, bytearray(image), memoryview(image), image[:-1], image + b"\0"):
            self.assertRaises(ValueError, verify, bad, "seed")
        for phase in ("", "prepare", "check", "DONE", None, []):
            self.assertRaises(ValueError, verify, image, phase)

    def test_corruption(self):
        image = disk(_CANCEL, water=2)
        offsets = [0, 4095, 143360, 143368, 143400, 1048575]
        for start in (4096, 73728):
            offsets.extend(start + n for n in (7, 11, 12, 44, 4063, 4095, 4096, 69631))
        for pos in offsets:
            with self.subTest(pos=pos):
                bad = bytearray(image)
                bad[pos] ^= 1
                self.assertRaises(ValueError, verify, bytes(bad), "committed")

    def test_prepared_requires_exact_unpublished_next_payload(self):
        for data in (b"", _INTENT, _CANCEL[:-1], record("cancelled", 2, identity="cd" * 32)):
            self.assertRaises(ValueError, verify, disk(data, published=False), "prepared")
        self.assertRaises(ValueError, verify, disk(_CANCEL), "prepared")
        self.assertRaises(ValueError, verify, disk(_CANCEL), "committed")
        self.assertRaises(ValueError, verify, disk(_CANCEL, water=2, published=False), "prepared")

    def test_valid_digests_do_not_excuse_wrong_fields(self):
        altered = _APP + " "
        for change in (dict(identity="cc" * 32), dict(identity="X" * 64), dict(allowed=0),
                       dict(pin="a" * 64), dict(app=altered, pin=sha256(altered.encode()).hexdigest()),
                       dict(files={"demo": "before"}), dict(result=1), dict(extra=True)):
            data = record("cancelled", 2, **change)
            self.assertRaises(ValueError, verify, disk(data, water=2), "committed")
        for data in (_CANCEL.replace(b"{", b'{"allowed":false,', 1), _CANCEL + b" ",
                     record("cancelled", 3), _INTENT):
            self.assertRaises(ValueError, verify, disk(data, water=2), "committed")
        self.assertRaises(ValueError, verify, disk(odd=record("pending", True)), "seed")

    def test_done_requires_consumed_intent_and_bounded_result(self):
        for data in (b"", _CANCEL, record("uncertain", 2, allowed=True),
                     record("uncertain", 2, identity="0" * 64)):
            self.assertRaises(ValueError, verify, disk(data, _DONE, 3), "done")
        for result in (0, 1536):
            verify(disk(_INTENT, record("done", 3, result=result), 3), "done")
        for result in (False, None, -1, 1.0, "1", 1537, 65536, 65537, 100000):
            bad = record("done", 3, result=result)
            self.assertRaises(ValueError, verify, disk(_INTENT, bad, 3), "done")
