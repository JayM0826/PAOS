"""Integer module execution and rejection. / 整数模块执行与拒绝测试。"""
import os
import unittest

from . import wasm_app as wasm


_PLUS_ONE = bytes.fromhex("0061736d0100000001060160017f017f030201000707010372756e00000a09010700200041016a0b")
_VALUE = b"\x20\x00"


def _module(expression):
    body = b"\x00" + expression + b"\x0b"
    section = bytes((1, len(body))) + body
    return _PLUS_ONE[:29] + bytes((10, len(section))) + section


def _constant(n):
    return bytes((0x41, n))


class IntegerModule(unittest.TestCase):
    def reject(self, raw):
        with self.assertRaises(ValueError):
            wasm.validate(raw)
        with self.assertRaises(ValueError):
            wasm.execute(raw, 7)

    def test_standard_example_and_parameter(self):
        self.assertEqual(_module(_VALUE + _constant(1) + b"\x6a"), _PLUS_ONE)
        self.assertIsNone(wasm.validate(_PLUS_ONE))
        self.assertEqual(wasm.execute(_PLUS_ONE, 0), 1)
        self.assertEqual(wasm.execute(_PLUS_ONE, 0x7fffffff), 0x80000000)
        self.assertEqual(wasm.execute(_module(_VALUE * 2 + b"\x6c"), 9), 81)
        self.assertEqual(wasm.execute(_module(_VALUE), 0x7fffffff), 0x7fffffff)
        for n in range(64):
            self.assertEqual(wasm.execute(_module(_constant(n)), 0), n)

    def test_binary_operators(self):
        for op, expected in ((0x6a, 30), (0x6b, 24), (0x6c, 81), (0x71, 3),
                             (0x72, 27), (0x73, 24), (0x76, 3)):
            raw = _module(_VALUE + _constant(3) + bytes((op,)))
            self.assertEqual(wasm.execute(raw, 27), expected)

    def test_intermediate_wrap_and_unsigned_shift(self):
        minus_one = _constant(0) + _constant(1) + b"\x6b"
        self.assertEqual(wasm.execute(_module(minus_one), 0), 0xffffffff)
        self.assertEqual(wasm.execute(_module(minus_one + _constant(1) + b"\x6a"), 0), 0)
        for shift in (0, 1, 31, 32, 33, 63):
            expr = minus_one + _constant(shift) + b"\x76"
            self.assertEqual(wasm.execute(_module(expr), 0), 0xffffffff >> (shift % 32))
        square = _VALUE * 2 + b"\x6c"
        self.assertEqual(wasm.execute(_module(square + _constant(1) + b"\x76"), 0x7fffffff), 0)

    def test_exact_types_and_size_limit(self):
        for raw in (None, "", bytearray(_PLUS_ONE), memoryview(_PLUS_ONE), _PLUS_ONE.ljust(513, b"\0")):
            self.reject(raw)
        for value in (True, False, -1, 2**31, 1.0, "0", None, []):
            with self.assertRaises(ValueError):
                wasm.execute(_PLUS_ONE, value)

    def test_truncation_header_sizes_locals_and_extra_sections(self):
        for n in range(len(_PLUS_ONE)):
            self.reject(_PLUS_ONE[:n])
        # Mutate each fixed byte through the local declaration count.
        # 逐字节篡改固定头、各节长度及局部变量声明数量。
        for i in range(34):
            self.reject(_PLUS_ONE[:i] + bytes([_PLUS_ONE[i] ^ 1]) + _PLUS_ONE[i+1:])
        for raw in (_PLUS_ONE + b"\x00\x01\x00", _PLUS_ONE[:8] + b"\x05\x03\x01\x00\x01" + _PLUS_ONE[8:],
                    _PLUS_ONE[:8] + b"\x02\x01\x00" + _PLUS_ONE[8:], _PLUS_ONE[:-1] + b"\x01",
                    _PLUS_ONE[:30] + b"\x89\x00" + _PLUS_ONE[31:]):
            self.reject(raw)

    def test_stack_instruction_and_immediate_bounds(self):
        self.assertEqual(wasm.execute(_module(_VALUE * 16 + b"\x6a" * 15), 2), 32)
        for expr in (b"", _VALUE * 2, b"\x6a", _VALUE + b"\x6a", _VALUE * 17 + b"\x6a" * 16,
                     _VALUE * 33, b"\x20", b"\x41", b"\x20\x01", b"\x20\x80\x00",
                     _constant(64), _constant(127), b"\x41\x80\x00", _VALUE + b"\x0b"):
            self.reject(_module(expr))

    def test_reject_all_other_binary_opcodes(self):
        for opcode in range(256):
            if opcode not in (0x6a, 0x6b, 0x6c, 0x71, 0x72, 0x73, 0x76):
                self.reject(_module(_VALUE * 2 + bytes((opcode,))))


@unittest.skipUnless(os.getenv("PAOS_WASM_NODE"), "optional local Node.js engine")
class IndependentEngine(unittest.TestCase):
    def test_v8_generated_programs(self):
        """Compare only generated expressions. / 仅对自动生成的表达式交叉验证。"""
        import json
        import random
        import subprocess

        node = os.environ["PAOS_WASM_NODE"]
        self.assertTrue(os.path.isabs(node) and os.path.isfile(node))
        rng = random.Random(341350)
        modules = []
        expected = []
        for i in range(256):
            parts = [_VALUE if rng.randrange(2) else _constant(rng.randrange(64))
                     for _ in range(1 + i % 16)]
            while len(parts) > 1:
                k = rng.randrange(len(parts) - 1)
                op = rng.choice((0x6a, 0x6b, 0x6c, 0x71, 0x72, 0x73, 0x76))
                parts[k:k+2] = [parts[k] + parts[k+1] + bytes((op,))]
            raw = _module(parts[0]) if i else _PLUS_ONE
            values = [0, 1, 31, 32, 0x7fffffff, rng.randrange(0x80000000)]
            modules.append([raw.hex(), values])
            expected.append([wasm.execute(raw, x) for x in values])
        script = """
            let input = '';
            process.stdin.on('data', s => input += s);
            process.stdin.on('end', () => {
                const results = JSON.parse(input).map(([hex, values]) => {
                    const raw = Buffer.from(hex, 'hex');
                    if (!WebAssembly.validate(raw)) throw Error('invalid module');
                    const {run} = new WebAssembly.Instance(new WebAssembly.Module(raw)).exports;
                    return values.map(x => run(x) >>> 0);
                });
                process.stdout.write(JSON.stringify(results));
            });
        """
        env = {"SystemRoot": os.environ["SystemRoot"]} if os.name == "nt" else {}
        check = subprocess.run([node, "-e", script], env=env, input=json.dumps(modules),
                               text=True, capture_output=True, check=True, timeout=30)
        self.assertEqual(json.loads(check.stdout), expected)
