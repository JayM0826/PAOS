"""Offline restarts.sh receipt check. No guest launch or UART replay.
离线核对 restarts.sh 的停机回执，不启动来宾或重放串口。
"""
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import sys

from cts import continuity
from ..resident import identity, inspect_store as disk
from . import anchor, audit, lifetime, provision, reconcile, reports


def _check(ok):
    if not ok:
        raise ValueError("incomplete joint evidence")


def _names(fd, expected):
    remaining = set(expected)
    with os.scandir(fd) as entries:
        for item in entries:
            _check(item.name in remaining)
            remaining.remove(item.name)
    _check(not remaining)


def _core(stack, folder, state, cli):
    # Read sealed snapshots and public enrollment fields only. Historical
    # consistency does not grant launch or require a currently valid leaf.
    # 仅核对密封快照和公开登记字段，历史一致性不授予启动权，也不要求证书今天仍有效。
    results, bindings, pins = {}, {}, {}
    for role in ("desktop", "edge"):
        fd = os.memfd_create("health", os.MFD_ALLOW_SEALING)
        stack.callback(os.close, fd)
        source, unchanged = reconcile._open(stack, folder, role + ".img")
        disk._image(source, fd, state["pins"][role])
        disk._tool(fd)
        root = disk._listing(fd, "/", audit._ROOT)
        _check(audit._read(fd, "/", root, ".resident-role") == (role + "\n").encode())
        sizes = disk._listing(fd, "/enroll", provision._ENROLL)
        _check(audit._read(fd, "/enroll/", sizes, "role") == (role + "\n").encode())
        data = {k: audit._read(fd, "/enroll/", sizes, k) for k in ("ca.crt", "peer.crt", "pins.json")}
        domain, enrollment = anchor.wire(role, data)
        bindings[role] = domain
        leaf = ssl.PEM_cert_to_DER_cert(data["peer.crt"].decode("ascii"))
        pins[role] = json.loads(data["pins.json"])
        _check(pins[role]["local"] == [role, sha256(leaf).hexdigest()])
        sizes = disk._listing(fd, "/session", disk._SESSION)
        _check(sizes["core.lock"] == 0)
        record = audit._record(audit._read(fd, "/session/", sizes, "identity.json"), role, domain, enrollment)
        _check(record.boots == state["boots"] and record.grant and
               record.revision == record.boots + (role == "desktop")
               and identity.Identity(record).device == state["devices"][role])
        db = audit._read(fd, "/session/", sizes, "core.db", 8 << 20)
        results[role] = audit._history(db, role, record, cli)
        _check(len(results[role]) == state["completed"] and unchanged())
        if role == "desktop":
            users = disk._listing(fd, "/users", {**audit._USERS, "reports.json": "100600/1101/1101"})
            raw = audit._read(fd, "/users/", users, "reports.json", reports.MAX_BYTES)
            reports.verify(raw, domain, enrollment, results[role])
        else:
            disk._listing(fd, "/users", audit._USERS)
    _check(results["desktop"] == results["edge"] and bindings["desktop"] == bindings["edge"])
    for role, peer in (("desktop", "edge"), ("edge", "desktop")):
        _check(pins[role]["peers"][peer] == pins[peer]["local"][1])
    return results["desktop"]


def _events(raw, role, device, boot):
    # Require a single USB handoff and a complete, clean shutdown.
    # 要求唯一的 USB 引导交接及完整正常退出。
    prefix, sep, body = raw.decode("ascii").partition("PAOS INIT ")
    _check(sep and "PAOS INIT " not in body and re.fullmatch(
        r"(?:\x1b\[[0-9;=]*[JhH])*(?:BdsDxe: loading (?P<boot>Boot[0-9a-fA-F]{4} "
        r'\"[ -~]{1,160}\" from PciRoot\([0-9a-fA-Fx]{1,16}\)(?:/Pci\([0-9a-fA-Fx,]{1,32}\)){1,8}/USB\([0-9a-fA-Fx,]{1,32}\))'
        r"\r\nBdsDxe: starting (?P=boot)\r\n)", prefix))
    tag, addr = ("READY", "11") if role == "desktop" else ("EDGE", "13")
    lines = body.split("\r\n")
    _check(lines[:2] == [f"{role} 10.77.0.{addr}", f"RESIDENT {tag} {boot} {device} 1 {boot-1}"]
           and lines[-3:] == ["RESIDENT STOP", f"PAOS EXIT {role} 0", ""])
    return lines[2:-3]


def _joint(desktop, edge, boot, history, reconnect):
    expected = [] if reconnect else ["RESIDENT PAGE 9"]
    if boot == 1:
        expected.extend(["RESIDENT CONFIRM", "RESIDENT ALLOWED"])
    expected.append(f"RESIDENT DONE {boot} {history[boot-1]}")
    if reconnect:
        expected.extend(["RESIDENT ERROR", f"RESIDENT DONE 2 {history[1]}"])
    tasks = 2 if reconnect else 1
    _check(desktop == expected + ["RESIDENT PAGE 9"]
           and edge[:2] == ["FABRIC UART ready", "RESIDENT PEER READY"]
           and edge[-1:] == [f"RESIDENT PEER DONE {tasks}"])
    health = found = paired = 0
    present = committed = False
    for event in edge[2:-1]:
        if event == "UNIFIED PEER FOUND":
            _check(not present)
            found += 1
            present = True
        elif event == "UNIFIED PEER PAIRED":
            _check(present and not committed)
            paired += 1
            committed = True
        else:
            health += 1
            _check(re.fullmatch(fr"UNIFIED EDGE HEALTH {health} (NORMAL|LOW)", event))
            present = committed = False
    _check(paired == tasks and found <= 32 and health <= 32)
    return health, paired


def _launch(raw, pin, boot, reconnect, health, paired):
    data = json.loads(raw)
    _check(type(data) is dict and data.keys() == continuity.EVIDENCE
           and raw == (json.dumps(data, sort_keys=True) + "\n").encode("ascii")
           and data["build"] == pin and data["health"] == health and data["pairings"] == paired)
    if not reconnect:
        continuity.launch(data, "once", boot)
        return 0
    span = data["span_ms"]
    offsets = data["offsets_ms"]
    _check(all(type(data[key]) is int for key in continuity.COUNTERS)
           and data["mode"] == "reconnect" and data["allowed"] is True and data["boots"] == 1
           and data["tasks"] == data["completed"] == data["reports"] == 2 and data["denials"] == 0
           and 15000 <= span <= lifetime.COLLECT_MARGIN_SECONDS * 1000
           and offsets == [0, span] and all(type(n) is int for n in offsets))
    return span


def _frames(launch, read, boot, reconnect):
    names = ["000-ready.ppm"]
    if reconnect:
        names.extend(("001-confirm.ppm", "006-page-9.ppm"))
    elif boot == 1:
        names.extend(("001-page-9.ppm", "002-confirm.ppm", "005-page-9.ppm"))
    else:
        names.extend(("001-page-9.ppm", "003-page-9.ppm"))
    _names(launch, [*names, "desktop.log", "edge.log", "evidence.json"])
    for name in names:
        raw = read(launch, name, 7 << 20)
        header = re.match(rb"P6\n([1-9][0-9]{2,3}) ([1-9][0-9]{2,3})\n255\n", raw)
        _check(header)
        width, height = map(int, header.groups())
        _check(800 <= width <= 1920 and 600 <= height <= 1080
               and len(raw) == header.end() + 3*width*height)


def inspect(sequence, pin, cli, expected=None):
    """Caller provides a trusted local Rust reader and independent build pin.
    调用方提供可信的本机 Rust 只读核验程序和独立构建摘要。
    """
    sequence, cli = map(continuity.local_path, (sequence, cli))
    _check(sys.platform == "linux" and os.geteuid() != 0 and cli.resolve(strict=True) == cli
           and cli.is_file() and os.access(cli, os.X_OK) and not cli.is_relative_to(sequence))
    digest = sha256()
    with ExitStack() as stack:
        checks = []

        def acquire(parent, name, directory=True):
            fd, check = reconcile._open(stack, parent, name, directory=directory)
            checks.append(check)
            return fd

        def read(parent, name, limit=2048):
            fd = acquire(parent, name, False)
            size = os.fstat(fd).st_size
            _check(0 < size <= limit)
            raw = os.pread(fd, size+1, 0)
            _check(len(raw) == size)
            digest.update(size.to_bytes(4, "big") + raw)
            return raw

        root = acquire(reconcile._parent(stack, sequence, checks), sequence.name)
        _names(root, ("pair", "reconnect"))
        for name in ("pair", "reconnect"):
            status = stack.enter_context(reconcile.locked_diagnosis(sequence / name, pin))
            _check(status == {"state": "checkpoint_match", "automatic_retry": False})
        seen = set()
        total_health = total_pairs = settled = 0
        for name, count in (("pair", continuity.BOOTS), ("reconnect", 1)):
            trial = acquire(root, name)
            folders = [f"launch-{n:02d}" for n in range(1, count+1)]
            _names(trial, ["lock", "checkpoint.json", "volumes", *folders])
            state = reconcile._record(read(trial, "checkpoint.json"), False)
            reconnect = name == "reconnect"
            _check(state["allowed"] and state["boots"] == count and state["build"] == pin
                   and state["completed"] == (2 if reconnect else count))
            bindings = set(state["devices"].values()) | set(state["pins"].values())
            _check(seen.isdisjoint(bindings))
            seen.update(bindings)
            history = _core(stack, acquire(trial, "volumes"), state, cli)
            settled += len(history)
            for boot, folder in enumerate(folders, 1):
                launch = acquire(trial, folder)
                _frames(launch, read, boot, reconnect)
                logs = [_events(read(launch, role+".log", 16384), role, device, boot)
                        for role, device in sorted(state["devices"].items())]
                health, paired = _joint(*logs, boot, history, reconnect)
                span = _launch(read(launch, "evidence.json"), pin, boot, reconnect, health, paired)
                total_health += health
                total_pairs += paired
        _check(all(check() for check in checks))
    _check(settled == total_pairs == continuity.BOOTS + 2)
    _check(expected is None or expected == digest.hexdigest())
    return dict(schema="paos.beta.health.v1", build=pin, evidence_sha256=digest.hexdigest(),
                cold_boots=continuity.BOOTS, restarts=continuity.BOOTS-1, reconnect_span_ms=span,
                pairings=total_pairs, edge_health=total_health, micro_indicate_settled=settled,
                evidence_pinned=expected is not None, raw_uart_frames="not_recorded",
                authenticity="unverified", physical="not_run",
                automatic_retry=False, system_cases_run=0)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) not in (3, 4):
        print("Usage / 用法: beta_health SEQUENCE PIN CLI [EVIDENCE_SHA256]", file=sys.stderr)
        return 2
    try:
        result = inspect(*args)
    except (ValueError, RuntimeError, OSError, KeyError, TypeError, IndexError, RecursionError,
            OverflowError, subprocess.SubprocessError):
        print("Joint evidence unavailable / 联合证据不可用", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
