"""Offline consistency of one mesh exchange. / 仅复核一次协同记录的内部一致性。"""
import json
import os
from pathlib import Path
import re

from distribution.constellation import four, machines
from . import schedule


REPORT = "mesh.json"
MAX_BYTES = 32768
ROLES = {"edge": "EDGE", "server-a": "SERVER", "server-b": "SERVER", "micro": "MICRO"}


def _snapshot(transcript):
    # Four greetings, two offers and replies, three request/reply pairs,
    # four STOP/BYE pairs and four terminations. / 只接受一次完整的 26 条记录。
    if type(transcript) is not list or len(transcript) != 26:
        raise ValueError("invalid mesh transcript")
    rows = []
    for row in transcript:
        if (type(row) is not list or len(row) != 3
                or any(type(s) is not str or not 1 <= len(s) <= machines.LIMIT for s in row)):
            raise ValueError("invalid mesh frame")
        rows.append(row.copy())
    return rows


def _reconstruct(transcript):
    rows = iter(transcript)
    greetings = [[peer, "rx", "READY " + role] for peer, role in ROLES.items()]
    if sorted(next(rows) for _ in ROLES) != sorted(greetings):
        raise ValueError("missing or unexpected mesh greeting")

    def expect(peer, op, value):
        if next(rows) != [peer, op, value]:
            raise ValueError("unexpected mesh event")

    def memory(peer, kind):
        sender, op, frame = next(rows)
        match = re.fullmatch(kind + r" 1 ([1-9][0-9]{0,7}) (0|[1-9][0-9]{0,7})", frame)
        if (sender, op) != (peer, "rx") or not match:
            raise ValueError("unexpected mesh reading")
        total, available = map(int, match.groups())
        if not available <= total <= machines.MEMORY * 1024:
            raise ValueError("impossible mesh reading")
        return total, available

    offers = {}
    for peer in ("server-a", "server-b"):
        expect(peer, "tx", "OFFER 1")
        offers[peer] = memory(peer, "CAPACITY")
    selected, reason = schedule.explain(offers)
    expect("edge", "tx", "READ 1")
    total, available = memory("edge", "SAMPLE")
    expect(selected, "tx", f"SAMPLE 1 {total} {available}")
    pressure = "LOW" if 5 * available < total else "NORMAL"
    expect(selected, "rx", f"RESULT 1 {total} {available} {pressure}")
    expect("micro", "tx", "SHOW 1 " + pressure)
    ack = "ACK 1 " + pressure
    expect("micro", "rx", ack)
    for peer, role in ROLES.items():
        expect(peer, "tx", "STOP")
        expect(peer, "rx", "BYE " + role)
    for peer in ROLES:
        expect(peer, "shutdown", "host-terminated" if peer == "micro" else "guest-shutdown")
    outcome = dict(selected=selected, total_kib=total, available_kib=available, pressure=pressure, ack=ack)
    # Strings only. Report the recomputed selection, never a live grant or receipt of payment.
    # 仅以字符串记录复算依据，不推定现场授权或支付事实。
    return outcome, dict(policy=schedule.Decision().revision, reason=reason, selected=selected)


def _replay(transcript):
    return _reconstruct(transcript)[0]


def _report(images, elf, transcript, outcome):
    transcript = _snapshot(transcript)
    expected, recomputed = _reconstruct(transcript)
    # In Python True == 1 == 1.0. / 拒绝等值的布尔型和浮点型替换。
    if (type(outcome) is not dict or len(outcome) != len(expected)
            or any(type(key) is not str for key in outcome)
            or any(type(outcome.get(k)) is not type(v) or outcome[k] != v for k, v in expected.items())):
        raise ValueError("mesh outcome mismatch")
    linux, arm = four.inputs(images, elf)
    return dict(schema="paos.mesh.v1", scope="offline-consistency-only", physical="not_run",
                images_sha256=linux, elf_sha256=arm, transcript=transcript, recomputed=recomputed,
                transcript_sha256=machines.sha(four.encode(transcript)), outcome=expected)


def _paths(images, elf, folder):
    machines.local(images, directory=True)
    machines.local(elf)
    machines.local(folder, directory=True)
    if (images.is_relative_to(folder) or folder.is_relative_to(images)
            or elf.is_relative_to(folder) or elf.is_relative_to(images)):
        raise ValueError("separate mesh inputs and evidence required")


def prepare(images: Path, elf: Path, folder: Path) -> None:
    """Check the destination before starting guests. / 启动来宾前检查输出目录。"""
    _paths(images, elf, folder)
    with os.scandir(folder) as entries:
        if next(entries, None) is not None:
            raise ValueError("expected an empty mesh evidence directory")


def save(images: Path, elf: Path, folder: Path, transcript, outcome, *, expected_inputs=None) -> dict:
    """Validate before creating a fresh record. / 验证成功后才新建记录。"""
    prepare(images, elf, folder)
    data = _report(images, elf, transcript, outcome)
    if expected_inputs is not None and (data["images_sha256"], data["elf_sha256"]) != expected_inputs:
        raise ValueError("changed recording inputs")
    with (folder / REPORT).open("xb") as stream:
        stream.write(four.encode(data))
    return data


def check(images: Path, elf: Path, folder: Path) -> dict:
    """No guests, sockets or authentication. / 不启动来宾，不联网，不验证身份。"""
    _paths(images, elf, folder)
    with os.scandir(folder) as entries:
        first = next(entries, None)
        if first is None or first.name != REPORT or next(entries, None) is not None:
            raise ValueError("unexpected mesh evidence set")
    path = folder / REPORT
    info = path.lstat()
    size = machines.local(path)
    if size > MAX_BYTES:
        raise ValueError("oversized mesh evidence")
    flags = getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with open(path, "rb", opener=lambda name, mode: os.open(name, mode | flags)) as stream:
        if not os.path.samestat(info, os.fstat(stream.fileno())):
            raise ValueError("mesh evidence replaced during open")
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) != size:
        raise ValueError("mesh evidence size changed")
    try:
        data = json.loads(raw.decode("ascii"), object_pairs_hook=machines.unique)
    except (ValueError, RecursionError, machines.Failure):
        raise ValueError("invalid mesh JSON") from None
    if type(data) is not dict:
        raise ValueError("invalid mesh record")
    expected = _report(images, elf, data.get("transcript"), data.get("outcome"))
    if data != expected:
        raise ValueError("mesh evidence mismatch")
    return expected
