"""Offline recovery state tests. / 恢复状态离线测试。"""
from hashlib import sha256
import json
import unittest

from . import checkpoint


APP = '{"api":1,"id":"org.demo.meter","capability":"memory.read","view":"available_mib"}\n'


def sample(app=APP):
    return dict(generation=1, identity="a"*64, app=app, pin=sha256(app.encode()).hexdigest(),
                allowed=True, task="pending", result=None, files={"z": "hello 42", "a": ""})


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")


class CheckpointTests(unittest.TestCase):
    def reject(self, obj):
        self.assertRaises(ValueError, checkpoint.encode, obj)
        self.assertRaises(ValueError, checkpoint.decode, canonical(obj))

    def test_exact_bytes_and_reopen(self):
        """Preserve inner JSON bytes and sort outer keys. / 内层清单保留原文，外层键排序。"""
        state = sample()
        raw = checkpoint.encode(state)
        self.assertEqual(raw, canonical(state))
        self.assertEqual(checkpoint.encode(dict(state, files={"a": "", "z": "hello 42"})), raw)
        restored = checkpoint.decode(raw)
        self.assertEqual(restored, state)
        restored["files"].clear()
        self.assertEqual(checkpoint.decode(raw), state)

    def test_state_matrix(self):
        """Only pending tasks retain authority. / 仅待执行任务保留授权。"""
        generations = {"pending": 1, "uncertain": 2, "cancelled": 2, "done": 3}
        for task, expected in generations.items():
            for generation in (1, 2, 3, 4):
                for allowed in (False, True):
                    for value in (None, 0, 12345, -1, 0.0, True, False, "1", 10**10):
                        with self.subTest(task=task, generation=generation, allowed=allowed, value=value):
                            state = dict(sample(), generation=generation, task=task, allowed=allowed,
                                         result=value)
                            valid = (type(value) is int and 0 <= value < 10**10
                                     if task == "done" else value is None)
                            if valid and generation == expected and allowed == (task == "pending"):
                                self.assertEqual(checkpoint.decode(checkpoint.encode(state)), state)
                            else:
                                self.reject(state)

    def test_result_bound_to_selected_view(self):
        """Zero is possible only for available memory. / 仅可用内存允许零值。"""
        for view in ("total_mib", "available_mib"):
            state = dict(sample(APP.replace("available_mib", view)), generation=3, task="done",
                         allowed=False, result=0)
            for value in (0, 1, 10**10-1, 10**10):
                state["result"] = value
                if value == 10**10 or (view == "total_mib" and value == 0):
                    self.reject(state)
                else:
                    self.assertEqual(checkpoint.decode(checkpoint.encode(state)), state)

    def test_exact_schema_and_types(self):
        for bad in (None, [], {}, dict(sample(), extra=True)):
            self.reject(bad)
        for key in sample():
            state = sample()
            del state[key]
            self.reject(state)
        for key, values in {
            "generation": (0, -1, True, 1.0, "1", None),
            "identity": (None, "a"*63, "a"*65, "A"*64, "g"*64, "a"*64+"\n"),
            "allowed": (None, 1, 0, "true"),
            "task": (None, "unknown", "DONE", "canceled", []),
            "files": (None, [], {"../a": ""}, {"b"*13: ""}, {"A": "a"}, {"a": "x"*91},
                      {"a": "!"}, {"a": 1}, {"a": "中"}, {str(i): "" for i in range(9)}),
        }.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    self.reject({**sample(), key: value})

    def test_manifest_pin_and_policy(self):
        """A matching pin cannot expand the allowlist. / 摘要匹配也不能扩大许可。"""
        self.reject(dict(sample(), app=APP.rstrip()))
        self.reject(dict(sample(), app=json.loads(APP)))
        for pin in (None, "0"*64, sample()["pin"].upper()):
            self.reject(dict(sample(), pin=pin))
        for app in ("", "é", "{}", APP.replace("memory.read", "memory.write"),
                    APP.replace("available_mib", "unknown"), APP.ljust(1025)):
            self.reject(sample(app))
        state = sample(APP.replace("available_mib", "total_mib").ljust(1024, "\t"))
        state["files"] = {"a"*11 + str(i): "Z"*90 for i in range(8)}
        self.assertEqual(checkpoint.decode(checkpoint.encode(state)), state)

    def test_noncanonical_or_malformed_bytes(self):
        raw = canonical(sample())
        for bad in (None, raw.decode(), bytearray(raw), b"", b"\xff", b"["*4096, raw[:-1],
                    raw+b"\n", raw+raw, raw.ljust(4097), raw.replace(b":1,", b": 1,"),
                    raw.replace(b'"a":""', b'"a":"","a":""'), b'{"allowed":true,'+raw[1:],
                    raw.replace(b'"pending"', br'"p\u0065nding"')):
            self.assertRaises(ValueError, checkpoint.decode, bad)
