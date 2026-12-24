"""Build and inspect PAOS application packages offline. / 离线构建和检查 PAOS 应用包。"""

import argparse
import hashlib
import json
from pathlib import Path
import re

_VERSION = "paos-app 1.0 (api 1)"
_MAX_PACKAGE = 1280
_MAX_MODULE = 512
_MAX_INSTRUCTIONS = 32
_ID = re.compile(r"[a-z]{1,12}(?:\.[a-z]{1,12}){2}")
# One function exported as run(i32) -> i32. No imports, locals or linear memory.
# 单一导出函数 run(i32) -> i32，无导入、额外局部变量或线性内存。
_PREFIX = bytes.fromhex("0061736d01000000 01060160017f017f 03020100 0707010372756e0000 0a")
_OPS = {"+": 0x6A, "-": 0x6B, "*": 0x6C, "&": 0x71, "|": 0x72, "^": 0x73, ">>": 0x76}
_SYMBOLS = {code: symbol for symbol, code in _OPS.items()}


def _module(program):
    if (type(program) is not str or len(program) > _MAX_PACKAGE
            or not program.isascii() or not program.isprintable()):
        raise ValueError("expected printable ASCII program")
    tokens = program.split()
    if not 1 <= len(tokens) <= _MAX_INSTRUCTIONS:
        raise ValueError("expected 1..32 instructions")
    depth = 0
    code = bytearray()
    for token in tokens:
        if token == "value":
            code.extend((0x20, 0))
            depth += 1
        elif re.fullmatch(r"0|[1-9][0-9]?", token) and int(token) <= 63:
            code.extend((0x41, int(token)))
            depth += 1
        elif token in _OPS and depth >= 2:
            code.append(_OPS[token])
            depth -= 1
        else:
            raise ValueError("invalid instruction or missing operand")
    if depth != 1:
        raise ValueError("expected one result")
    code.append(0x0B)
    # At most 65 code bytes. Both lengths use single-byte unsigned LEB128.
    # 指令区最多 65 字节，两处长度均可用单字节无符号 LEB128 编码。
    return _PREFIX + bytes((len(code) + 3, 1, len(code) + 1, 0)) + code


def _program(encoded):
    """Decode for review without executing. Canonical rebuild checks framing below.
    只解码供审核，不执行。后续规范重建核对完整结构。
    """
    if (type(encoded) is not str or len(encoded) > 2 * _MAX_MODULE
            or not re.fullmatch("(?:[a-f0-9]{2})*", encoded)):
        raise ValueError("invalid module hex")
    if not encoded:
        return None
    module = bytes.fromhex(encoded)
    if not module.startswith(_PREFIX) or not module.endswith(b"\x0b"):
        raise ValueError("unsupported module")
    stream = iter(module[len(_PREFIX) + 4:-1])
    tokens = []
    for op in stream:
        if op == 0x20 and next(stream, None) == 0:
            tokens.append("value")
        elif op == 0x41:
            literal = next(stream, None)
            if literal is None or literal > 63:
                raise ValueError("invalid constant")
            tokens.append(str(literal))
        elif op in _SYMBOLS:
            tokens.append(_SYMBOLS[op])
        else:
            raise ValueError("unsupported instruction")
    return " ".join(tokens)


def build(app_id: str, version: int, cap: str, program: str | None = None) -> bytes:
    """Canonical API 1 package. / 构建规范的 API 1 应用包。"""
    if type(app_id) is not str or not _ID.fullmatch(app_id):
        raise ValueError("expected three dot-separated lowercase names, 1..12 letters each")
    if type(version) is not int or not 1 <= version <= 999:
        raise ValueError("expected an integer version in 1..999")
    if type(cap) is not str or cap not in ("memory.read", "file.inspect"):
        raise ValueError("unsupported capability")
    wasm = "" if program is None else _module(program).hex()
    obj = dict(api=1, id=app_id, version=version, cap=cap, wasm=wasm)
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("ascii")


def inspect(raw: bytes) -> dict:
    """Validate exact package bytes and return review metadata. / 校验包原文，返回审核信息。"""
    if type(raw) is not bytes or not 1 <= len(raw) <= _MAX_PACKAGE:
        raise ValueError("invalid package size or type")
    try:
        obj = json.loads(raw.decode("ascii"))
    except (ValueError, RecursionError):
        raise ValueError("invalid package JSON") from None
    if type(obj) is not dict or obj.keys() != {"api", "id", "version", "cap", "wasm"}:
        raise ValueError("invalid package fields")
    program = _program(obj["wasm"])
    if raw != build(obj["id"], obj["version"], obj["cap"], program):
        raise ValueError("noncanonical package or module")
    return dict(api=1, id=obj["id"], cap=obj["cap"], version=obj["version"],
                program=program, size=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def serial(raw: bytes, pin: str) -> list[str]:
    """Return commands only after checking a separately reviewed digest. / 核对独立审核摘要后返回命令。"""
    digest = inspect(raw)["sha256"]
    if type(pin) is not str or pin != digest:
        raise ValueError("reviewed SHA-256 does not match package")
    encoded = raw.hex()
    chunks = ["pkg chunk " + encoded[i:i + 96] for i in range(0, len(encoded), 96)]
    return ["pkg begin " + pin, *chunks, "pkg commit"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--version", action="version", version=_VERSION)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("build", allow_abbrev=False, help="create a new package / 构建新包")
    make.add_argument("app_id")
    make.add_argument("version")
    make.add_argument("cap", choices=("file.inspect", "memory.read"))
    make.add_argument("--program", help="RPN / 逆波兰式: value 0..63 + - * & | ^ >>")
    make.add_argument("-o", "--output", required=True, type=Path)
    review = commands.add_parser("inspect", allow_abbrev=False, help="show review data / 展示审核信息")
    review.add_argument("package", type=Path)
    emit = commands.add_parser("serial", allow_abbrev=False, help="print commands only / 仅打印命令")
    emit.add_argument("package", type=Path)
    emit.add_argument("--pin", required=True, help="independently reviewed SHA-256 / 独立审核的摘要")
    args = parser.parse_args()
    try:
        if args.command == "build":
            if not re.fullmatch("[1-9][0-9]{0,2}", args.version):
                raise ValueError("expected version 1..999")
            raw = build(args.app_id, int(args.version), args.cap, args.program)
            with args.output.open("xb") as out:
                out.write(raw)
        else:
            with args.package.open("rb") as source:
                raw = source.read(_MAX_PACKAGE + 1)
        if args.command == "serial":
            print("\n".join(serial(raw, args.pin)))
        else:
            print(json.dumps(inspect(raw), sort_keys=True))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
