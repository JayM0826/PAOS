#!/usr/bin/env bash
# Local operator only. Assemble an empty private RC; never embed an existing session.
# 仅供本地操作员组装私有候选包，不打包任何既有会话。
set -euo pipefail
umask 077
export LC_ALL=C
[[ $# == 4 ]] || { echo 'bundle.sh ABS_EMPTY_DIR ABS_BUILT_USB_IMAGE ABS_EXAMPLES_DIR ABS_PROBES_DIR' >&2; exit 2; }
cd "$(dirname "$0")/../.."
python3 -IB - "$@" <<'PY'
import json
import os
from pathlib import Path
import shutil
import stat
import sys

sys.path.insert(0, os.getcwd())
from distribution.preview import make_disk
from sdk.preview import paos

out, image, packages, probes = map(Path, sys.argv[1:])


def require(ok):
    if not ok:
        raise ValueError("private preview bundle input refused")


def include(src, dst):
    info = src.lstat()
    require(src.absolute() == src.resolve() and stat.S_ISREG(info.st_mode) and info.st_size)
    dst = out / dst
    dst.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with src.open("rb") as f, dst.open("xb") as g:
        shutil.copyfileobj(f, g)


for path in (out, image, packages, probes):
    require(path.is_absolute() and path.resolve() == path)
require(out.is_dir() and packages.is_dir() and not any(out.iterdir())
        and out.stat().st_uid == os.geteuid() and not out.stat().st_mode & 0o077)
for name in ("OVMF_CODE_4M.fd", "OVMF_VARS_4M.fd"):
    include(Path("/usr/share/OVMF") / name, name)
include(image, "boot.img")
include(Path("distribution/preview/Start-PAOS.ps1"), "Start-PAOS.ps1")
for name in ("LICENSE", "NOTICE", "runtime/paos-runner/THIRD-PARTY.txt"):
    include(Path(name), Path(name).name)
include(Path("distribution/preview/START.md"), "START.md")
for doc in ("CLEAN.md", "RELEASE.md"):
    include(Path("distribution/preview") / doc, doc)
sdk = Path("sdk/preview")
include(Path("distribution/preview/Start.cmd"), "Start.cmd")
for name in ("launch453.py", "install453.py", "pinyin.py", "view450.py", "doctor.py", "test_doctor.py", "native_vm.py", "test_native_vm.py", "paos.py", "live.py", "controller.py", "desktop.py", "planner.py", "winbridge.py", "paos.rs", "test_controller.py", "test_desktop.py", "test_planner.py", "test_preview_sdk.py"):
    include(sdk / name, Path("sdk") / name)
for doc in sdk.glob("*.md"):
    include(doc, Path("sdk") / doc.name)
sources = Path("examples/developer420")
include(sources / "README.md", sources / "README.md")
for app in ("inspector", "monitor"):
    for name in ("main.rs", "manifest.json"):
        src = sources / app / name
        include(src, src)
    rel = Path("examples") / (app + ".paos")
    include(packages / rel.name, rel)
    info = paos.inspect(out / rel)
    manifest = json.loads((out / sources / app / "manifest.json").read_text(encoding="utf-8"))
    require({key: info[key] for key in ("id", "version", "cap", "tool")} == manifest)
for name in ("build.sh", "main.rs"):
    src = Path("examples/developer430") / name
    include(src, src)
for kind in ("files", "process", "network", "devices", "events"):
    rel = Path("examples") / (kind + ".paos")
    include(probes / rel.name, rel)
    info = paos.inspect(out / rel)
    require(info["cap"] == kind + ".read" and info["tool"] == "probe." + kind
            and info["id"] == "org.example." + kind)
make_disk.create(out / "blank.img")
PY
cd "$1"
# Produce the manifest last. / 最后生成清单。
find . -type f ! -name SHA256SUMS -printf '%P\0' | sort -z | xargs -0 sha256sum -- > SHA256SUMS
sha256sum -c --strict SHA256SUMS
