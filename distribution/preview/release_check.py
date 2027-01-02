"""Read-only private release check. / 只读检查私有候选包。"""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import re
import stat
import subprocess
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from distribution.pc import disk

BASE = set("""
LICENSE NOTICE THIRD-PARTY.txt OVMF_CODE_4M.fd OVMF_VARS_4M.fd START.md
Start-PAOS.ps1 blank.img boot.img examples/developer420/README.md
examples/developer430/build.sh examples/developer430/main.rs
sdk/README.md sdk/controller.py sdk/desktop.py sdk/live.py sdk/paos.py sdk/paos.rs
sdk/planner.py sdk/test_controller.py sdk/test_desktop.py sdk/test_planner.py
sdk/test_preview_sdk.py sdk/winbridge.py
""".split())
for app in ("monitor", "inspector"):
    BASE.update(f"examples/developer420/{app}/{name}" for name in ("main.rs", "manifest.json"))
BASE.update(f"examples/{app}.paos" for app in ("monitor", "inspector", "devices", "events",
                                                "files", "network", "process"))
EXTRA = {"Start.cmd", "sdk/launch453.py", "sdk/install453.py", "sdk/pinyin.py", "sdk/view450.py", "CLEAN.md", "RELEASE.md", "sdk/native_vm.py", "sdk/test_native_vm.py",
         "sdk/doctor.py", "sdk/test_doctor.py"}


def inventory(root):
    disk.check_directory(root)
    found = set()
    folders = {p.as_posix() for name in BASE for p in Path(name).parents}
    for child in root.rglob("*"):
        name = child.relative_to(root).as_posix()
        info = child.lstat()
        disk.require(not getattr(info, "st_reparse_tag", 0), "unexpected reparse point")
        if stat.S_ISDIR(info.st_mode):
            disk.require(name in folders, "unexpected directory")
            continue
        disk.require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size > 0,
                     "non-regular, linked or empty entry")
        if name != "SHA256SUMS":
            found.add(name)
    disk.require("sdk/view450.py" not in found or "sdk/pinyin.py" in found, "missing viewer vocabulary")
    launch = {"Start.cmd", "sdk/launch453.py", "sdk/install453.py"}
    disk.require(not launch & found or launch | {"sdk/doctor.py", "sdk/view450.py", "sdk/native_vm.py"} <= found,
                 "incomplete launcher")
    disk.require(BASE <= found <= BASE | EXTRA, "unexpected bundle inventory")
    return found


def parse_manifest(data, found):
    pins = {}
    for line in data.splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        disk.require(match and match[2] in found and match[2] not in pins, "bad checksum entry")
        pins[match[2]] = match[1]
    disk.require(pins.keys() == found, "incomplete checksums")
    return pins


def esp(root):
    # Use a fixed relative image argument, never user input as an mtools path.
    # mtools 仅接收固定相对文件名。
    listing = subprocess.run(
        ["mdir", "-i", f"boot.img@@{disk.START * disk.SECTOR}", "-a", "-b", "-s", "::/"],
        cwd=root, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C", "HOME": "/nonexistent"},
        timeout=30, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    ).stdout.decode("ascii").splitlines()
    expected = ["::/" + name + "/" for name in disk.DIRS] + ["::/" + name for name in disk.FILES]
    disk.require(sorted(listing) == sorted(expected), "unexpected ESP inventory")


def check(root, expected=None):
    root = Path(root).absolute()
    found = inventory(root)
    manifest = root / "SHA256SUMS"
    disk.require(manifest.stat().st_size <= 16384, "oversized manifest")
    pins = parse_manifest(manifest.read_text(encoding="ascii"), found)
    if expected is not None:
        disk.require(pins["boot.img"] == expected, "unexpected image digest")
    for name, pin in pins.items():
        with (root / name).open("rb") as source:
            disk.require(file_digest(source, "sha256").hexdigest() == pin, "checksum mismatch")
            if name == "boot.img":
                disk.verify_gpt(source)
    esp(root)
    return dict(scope="private-structure-only", boot_sha256=pins["boot.img"], files=len(found),
                compared_boot_pin=expected is not None, public_release=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--boot-sha256")
    args = parser.parse_args()
    print(json.dumps(check(args.bundle, args.boot_sha256)))
