#!/usr/bin/env bash
# Offline acceptance in a prepared Linux cloud checkout. / 在已准备的云端检出中离线验收。
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
[[ $# == 1 && "$1" =~ ^[0-9a-f]{40}$ && $(git rev-parse HEAD) == "$1" ]]
test -z "$(git status --porcelain)"
for tool in python3 git gcc clang ld.lld rustc cargo rustfmt cargo-clippy qemu-img \
    qemu-system-x86_64 qemu-system-arm qemu-system-aarch64; do
    command -v "$tool" >/dev/null || { echo "Missing / 缺少 $tool" >&2; exit 1; }
done
python3 -B -c 'import sys, jsonschema; sys.exit(sys.version_info < (3, 11))'
python3 -B spec/validate.py
python3 -B -m unittest distribution.unified.test_services
rustc -V
cargo -V
cargo test --workspace --locked --offline -j 2
python3 -I -B - <<'PY'
from pathlib import Path
import os
import json
import subprocess
import tempfile

fw = next((p for p in (Path(os.environ.get("PAOS_OVMF_CODE", "")),
                       Path("/usr/share/OVMF/OVMF_CODE_4M.fd"),
                       Path("/usr/share/OVMF/OVMF_CODE.fd")) if p.is_file()), None)
if fw is None:
    raise SystemExit("Missing x86 OVMF")
with tempfile.TemporaryDirectory() as folder:
    image = Path(folder) / "blank.qcow2"
    subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", str(image), "1M"], check=True, timeout=10)
    subprocess.run(["qemu-img", "check", "-q", str(image)], check=True, timeout=10)
    for arch, machine, extra in (("x86_64", "q35", ["-bios", str(fw)]),
                                 ("arm", "mps2-an385", []),
                                 ("aarch64", "virt", ["-cpu", "cortex-a53"])):
        cmds = ("qmp_capabilities", "query-status", "quit")
        p = subprocess.run(["qemu-system-" + arch, "-machine", machine, "-accel", "tcg",
                            "-nodefaults", "-display", "none", "-nic", "none", "-S",
                            "-qmp", "stdio", *extra], cwd=folder, timeout=15, check=True,
                           input="".join(json.dumps(dict(execute=c, id=c)) + "\n" for c in cmds),
                           stdout=subprocess.PIPE, text=True)
        replies = {x["id"]: x for x in map(json.loads, p.stdout.splitlines()) if "id" in x}
        if (any("return" not in replies.get(c, {}) for c in cmds)
                or replies["query-status"]["return"]["status"] != "prelaunch"):
            raise SystemExit("QMP probe failed")
        print(arch, "TCG prelaunch OK")
PY
test -z "$(git status --porcelain)"
printf 'Cloud preflight / 云端预检 %s\n' "$1"
