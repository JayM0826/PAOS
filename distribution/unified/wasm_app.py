"""Strict WebAssembly MVP integer expressions. / WebAssembly MVP 整数表达式严格子集。

One exported run(i32) -> i32, no imports, memory or control flow. The
interpreter validates the entire module before evaluating any instruction.
仅导出 run(i32) -> i32，禁止导入、内存与控制流。解释器先验证完整模块再计算。
"""

MAX_BYTES = 512
MAX_INSTRUCTIONS = 32
MAX_STACK = 32
_MASK = 0xffffffff

# Canonical sections: version 1, one type, one function, one export, code tag.
# 固定规范编码：版本 1、一个类型、一个函数、一个导出及代码节标记。
_PREFIX = bytes.fromhex(
    "0061736d 01000000"
    " 01 06 01 60 01 7f 01 7f"
    " 03 02 01 00"
    " 07 07 01 03 72756e 00 00"
    " 0a"
)
_BINARY = {
    0x6a: lambda a, b: a + b,
    0x6b: lambda a, b: a - b,
    0x6c: lambda a, b: a * b,
    0x71: lambda a, b: a & b,
    0x72: lambda a, b: a | b,
    0x73: lambda a, b: a ^ b,
    0x76: lambda a, b: a >> (b & 31),
}


def _require(ok):
    if not ok:
        raise ValueError("invalid WebAssembly expression")


def _decode(raw):
    _require(type(raw) is bytes and len(raw) <= MAX_BYTES and raw.startswith(_PREFIX))
    tail = raw[len(_PREFIX):]
    # All permitted lengths and immediates fit in one canonical LEB128 byte.
    # 允许的长度及立即数均为单字节规范 LEB128 编码。
    _require(5 <= len(tail) <= 127 and tail[0] == len(tail) - 1 and tail[1] == 1
             and tail[2] == len(tail) - 3 and tail[3] == 0 and tail[-1] == 0x0b)
    end = len(tail) - 1
    pos, depth = 4, 0
    code = []
    while pos < end:
        _require(len(code) < MAX_INSTRUCTIONS)
        op = tail[pos]
        pos += 1
        arg = None
        if op in (0x20, 0x41):
            _require(pos < end and depth < MAX_STACK)
            arg = tail[pos]
            _require(arg == 0 if op == 0x20 else arg <= 63)
            pos += 1
            depth += 1
        else:
            _require(op in _BINARY and depth >= 2)
            depth -= 1
        code.append((op, arg))
    _require(depth == 1)
    return code


def validate(raw: bytes) -> None:
    """Reject any module outside this subset. / 拒绝子集外的任何模块。"""
    _decode(raw)


def execute(raw: bytes, value: int) -> int:
    """Supply a nonnegative signed i32, return unsigned bits. / 输入非负有符号 i32，返回无符号位值。"""
    _require(type(value) is int and 0 <= value <= 0x7fffffff)
    code = _decode(raw)
    stack = []
    for op, arg in code:
        if op == 0x20:
            stack.append(value)
        elif op == 0x41:
            stack.append(arg)
        else:
            right = stack.pop()
            left = stack.pop()
            stack.append(_BINARY[op](left, right) & _MASK)
    return stack[0]
