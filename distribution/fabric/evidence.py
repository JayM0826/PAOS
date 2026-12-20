"""Independent, offline comparison of guest logs. / 独立离线核对来宾日志。"""

import argparse
import json
import os
from pathlib import Path
import re
import stat

_LIMIT = 1 << 20
_IPS = {"desktop": "10.77.0.11", "server": "10.77.0.12", "edge": "10.77.0.13"}
_MARKERS = (b"BdsDxe: starting Boot", b"PAOS INIT", b"PAOS EXIT", b"FABRIC", b"PANEL")
_INDEX = r"0x[0-9A-Fa-f]{1,8}"
_USB = re.compile(r'BdsDxe: starting Boot[0-9A-Fa-f]{4} "[ -!#-~]{1,256}" from '
                  rf'PciRoot\({_INDEX}\)(?:/Pci\({_INDEX},{_INDEX}\))+/USB\({_INDEX},{_INDEX}\)')


def _read(path: Path) -> list[str]:
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or not 0 < info.st_size <= _LIMIT):
        raise ValueError("expected one bounded regular log")
    flags = getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with open(path, "rb", opener=lambda name, mode: os.open(name, mode | flags)) as stream:
        if not os.path.samestat(info, os.fstat(stream.fileno())):
            raise ValueError("changed log")
        data = stream.read(_LIMIT + 1)
    if len(data) != info.st_size:
        raise ValueError("changed log size")

    # Ignore firmware noise. Do not strip controls or rescue partial marker lines.
    # 忽略固件杂音，拒绝不完整标记及混入控制符的行。
    complete, _, tail = data.rpartition(b"\n")
    if any(marker in tail for marker in _MARKERS):
        raise ValueError("truncated event")
    lines = []
    for line in complete.split(b"\n"):
        if any(marker in line for marker in _MARKERS):
            lines.append(line.removesuffix(b"\r").decode("ascii"))
    role = path.stem
    if (len(lines) < 3 or not _USB.fullmatch(lines[0])
            or lines[1] != f"PAOS INIT {role} {_IPS[role]}"
            or lines[-1] != f"PAOS EXIT {role} 0"):
        raise ValueError(f"{role} USB start, address or exit mismatch")
    return lines[2:-1]


def check(directory: Path, *, disrupt: bool = False) -> dict:
    """Check one complete experiment. No guest imports. / 独立核查一轮完整实验。"""
    if type(disrupt) is not bool:
        raise ValueError("expected boolean interruption mode")
    directory = directory.absolute()
    if (directory.drive.startswith("\\\\") or ".." in directory.parts
            or directory.resolve(strict=True) != directory or not directory.is_dir()):
        raise ValueError("expected plain evidence directory")
    records = {role: _read(directory / (role + ".log")) for role in _IPS}
    edge = records["edge"]
    if len(edge) != 6:
        raise ValueError("incomplete or repeated edge exchange")
    boot = re.fullmatch(r"FABRIC BOOT edge ([0-9a-f]{16})", edge[0])
    sample = re.fullmatch(r"FABRIC SAMPLE 1 ([1-9][0-9]{0,5}) (0|[1-9][0-9]{0,5})", edge[2])
    if not boot or not sample:
        raise ValueError("invalid boot or sample record")
    lab = boot[1]
    total, available = map(int, sample.groups())
    if not (8192 <= total <= 786432 and 0 <= available <= total):
        raise ValueError("impossible memory reading")

    # Recompute using integer KiB. Exactly 20% is NORMAL.
    # 按整数 KiB 独立复算，恰好 20% 为 NORMAL。
    status = "LOW" if available * 5 < total else "NORMAL"
    reading = f"FABRIC SAMPLE 1 {total} {available}"
    result = f"FABRIC RESULT 1 {status}"
    ack = f"FABRIC ACK 1 {status}"
    link = ["FABRIC LOST server", "FABRIC REJOIN server"] if disrupt else []
    events = {
        "desktop": [
            "FABRIC READY desktop", "PANEL READY", *link,
            "FABRIC AUTH edge", reading, "FABRIC AUTH server", result, ack,
            "FABRIC DENIED server", f"PANEL {status}",
        ],
        "server": ["FABRIC AUTH desktop", reading, result, "FABRIC DENIED desktop"],
        "edge": ["FABRIC AUTH desktop", reading, "FABRIC UART ready", ack],
    }
    for role, expected in events.items():
        if records[role] != [f"FABRIC BOOT {role} {lab}", *expected, f"FABRIC DONE {role}"]:
            raise ValueError(f"{role} event mismatch")
    return dict(scope="offline-consistency-only", enrollment=lab, disrupted=disrupt,
                task=1, total_kib=total, available_kib=available, status=status,
                events=sum(map(len, records.values())))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--disrupt", action="store_true")
    args = parser.parse_args()
    try:
        report = check(args.directory, disrupt=args.disrupt)
    except (ValueError, OSError, RuntimeError):
        parser.exit(1, "Fabric evidence rejected / 来宾日志未通过核查\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
