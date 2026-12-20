"""Check a closed assistant recording offline. / 离线核查已结束的助手实验。"""
import argparse
import json
import os
from pathlib import Path
import re
import stat

from ..fabric.evidence import _USB
from . import panel_check

_ADDRESS = {"desktop": "10.77.0.11", "edge": "10.77.0.13", "server": "10.77.0.12",
            "resume": "offline"}
_QUERY = {"compare": "compare device memory", "show": "show memory usage"}
_MARKERS = (b"BdsDxe: starting Boot", b"PAOS ", b"Traceback (", b"FABRIC", b"ASSIST", b"PANEL")
_MEMORY = r"([1-9][0-9]{0,5}) (0|[1-9][0-9]{0,5})"


class RecordingError(ValueError):
    """Diagnostic without untrusted file contents or paths. / 不带外部文件内容或路径的诊断。"""


def _read(path: Path, limit: int) -> bytes:
    info = path.lstat()
    if not (stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= limit):
        raise RecordingError(f"invalid recording file {path.name}")
    flags = os.O_NOFOLLOW | os.O_NONBLOCK
    with open(path, "rb", opener=lambda name, mode: os.open(name, mode | flags)) as stream:
        if not os.path.samestat(info, os.fstat(stream.fileno())):
            raise RecordingError(f"changed recording file {path.name}")
        data = stream.read(limit + 1)
    if len(data) != info.st_size:
        raise RecordingError(f"changed recording size {path.name}")
    return data


class _Log:
    """Consume each recorded marker once. / 按序核对每个标记。"""

    def __init__(self, output: Path, role: str, cut: bool):
        data = _read(output / (role + ".log"), 1 << 20)
        complete, _, tail = data.rpartition(b"\n")
        if (cut and tail) or any(token in tail for token in _MARKERS):
            raise RecordingError(f"{role} truncated event")
        try:
            # Firmware may print binary escapes. Once PID 1 starts, consume every line.
            # 固件可能输出转义字节。进入 PID 1 后逐行检查到退出为止。
            lines = []
            active = False
            for raw in complete.split(b"\n"):
                if active or any(token in raw for token in _MARKERS):
                    lines.append(raw.removesuffix(b"\r").decode("ascii"))
                    if raw.startswith(b"PAOS INIT "):
                        active = True
                    elif raw.startswith(b"PAOS EXIT "):
                        active = False
        except UnicodeDecodeError:
            raise RecordingError(f"{role} malformed event") from None
        if len(lines) < 3 or not _USB.fullmatch(lines[0]) or lines[1] != f"PAOS INIT {role} {_ADDRESS[role]}":
            raise RecordingError(f"{role} USB boot or identity mismatch")
        if cut:
            if not complete.rpartition(b"\n")[-1].removesuffix(b"\r").startswith(b"ASSIST COMMIT "):
                raise RecordingError("unexpected desktop activity after commit")
        elif lines.pop() != f"PAOS EXIT {role} 0":
            raise RecordingError(f"{role} exit mismatch")
        self.events = lines[2:]
        self.role = role
        self.index = 0

    def take(self, pattern: str) -> tuple[str, ...]:
        if self.index >= len(self.events):
            raise RecordingError(f"{self.role} missing event {self.index + 1}")
        match = re.fullmatch(pattern, self.events[self.index])
        self.index += 1
        if not match:
            raise RecordingError(f"{self.role} mismatch at event {self.index}")
        return match.groups()

    def expect(self, *lines: str) -> None:
        for line in lines:
            self.take(re.escape(line))

    def memory(self, prefix: str) -> tuple[int, int]:
        total, available = map(int, self.take(prefix + " " + _MEMORY))
        if not (8192 <= total <= 786432 and available <= total):
            raise RecordingError(f"{self.role} invalid memory reading")
        return total, available


def check(output: Path, *, cut: bool) -> dict:
    """Compare recorded events without executing guest tasks. / 离线比对记录，不执行来宾任务。"""
    if type(cut) is not bool:
        raise RecordingError("expected boolean cut mode")
    output = output.absolute()
    if ".." in output.parts or output.resolve(strict=True) != output or not output.is_dir():
        raise RecordingError("expected plain evidence directory")
    frames = ["QUERY", "CONFIRM", "RESUME"] if cut else ["QUERY", "CONFIRM", "RESULT", "RESUME"]
    expected = {role + ".log" for role in _ADDRESS} | {phase.lower() + ".ppm" for phase in frames}
    with os.scandir(output) as entries:
        for path in entries:
            if path.name not in expected:
                raise RecordingError("unexpected recording file")
            expected.remove(path.name)
    if expected:
        raise RecordingError("incomplete recording")

    logs = {role: _Log(output, role, cut and role == "desktop") for role in _ADDRESS}
    desktop, edge, server, resume = (logs[key] for key in ("desktop", "edge", "server", "resume"))
    lab, = desktop.take(r"FABRIC BOOT desktop ([0-9a-f]{16})")
    for log in (edge, server, resume):
        log.expect(f"FABRIC BOOT {log.role} {lab}")

    desktop.expect("ASSIST QUERY")
    query, = desktop.take(r"ASSIST CONFIRM (compare|show)")
    desktop.expect(f"ASSIST APPROVED {query}", "ASSIST SYSTEM 350 650")
    _, desktop_kib = desktop.memory("ASSIST DESKTOP")
    server_total, server_kib = server.memory("ASSIST SERVER")
    desktop.expect(f"ASSIST SERVER {server_total} {server_kib}", "FABRIC AUTH edge")
    edge.expect("FABRIC AUTH desktop")
    edge_total, edge_kib = edge.memory("FABRIC SAMPLE 1")

    # Recompute from the three readings before looking at any declared result.
    # 根据三端读数独立复算，再核对结果。可用内存相同时优先取名称字典序最小的设备。
    available = {"desktop": desktop_kib, "edge": edge_kib, "server": server_kib}
    winner = min(available, key=lambda name: (-available[name], name))
    status = "LOW" if 5 * edge_kib < edge_total else "NORMAL"
    sample = f"FABRIC SAMPLE 1 {edge_total} {edge_kib}"
    result = f"FABRIC RESULT 1 {status}"
    ack = f"FABRIC ACK 1 {status}"
    edge.expect("FABRIC UART ready", ack, "FABRIC DONE edge")
    server.expect("FABRIC AUTH desktop", sample, result, "FABRIC DENIED desktop", "FABRIC DONE server")
    desktop.expect(sample, "FABRIC AUTH server", result, ack, "FABRIC DENIED server",
                   f"ASSIST COMMIT {winner}")
    if not cut:
        desktop.expect(f"ASSIST RESULT {winner}", "FABRIC DONE desktop")
    resume.expect(f"ASSIST RECEIPT {query} {desktop_kib} {edge_kib} {server_kib} {status} {winner} 350 650",
                  "ASSIST DENIED replay", f"ASSIST RESUME {winner}", "FABRIC DONE resume")
    for log in logs.values():
        if log.index != len(log.events):
            raise RecordingError(f"{log.role} extra events")

    captions = {"QUERY": "", "CONFIRM": _QUERY[query], "RESULT": winner, "RESUME": winner}
    for phase in frames:
        data = _read(output / (phase.lower() + ".ppm"), panel_check.MAX_BYTES)
        try:
            panel_check.check_bytes(data, phase, captions[phase])
        except ValueError:
            raise RecordingError(f"{phase} frame mismatch") from None
    return dict(scope="offline-consistency-only", enrollment=lab, query=query, winner=winner, status=status,
                cost=350, remaining=650, **available, cut=cut, events=sum(x.index for x in logs.values()))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cut", action="store_true")
    args = parser.parse_args()
    try:
        report = check(args.output, cut=args.cut)
    except RecordingError as exc:
        parser.exit(1, f"Assistant recording rejected / 助手实验记录未通过核查 · {exc}\n")
    except (ValueError, OSError, RuntimeError):
        parser.exit(1, "Assistant recording rejected / 助手实验记录未通过核查\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
