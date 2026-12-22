#!/usr/bin/env bash
# One overall deadline, including export and all child commands. / 导出和所有子命令共用总时限。
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
[[ $# == 2 && "$1" =~ ^[0-9a-f]{40}$ && "$2" =~ ^(portable|full)$ ]]
work=$(mktemp -d /tmp/paos-cloud.XXXXXXXX)
trap 'python3 -I -B -c "import shutil,sys; shutil.rmtree(sys.argv[1])" "$work"' EXIT
rc=0
env -i PATH="$PATH" HOME="$work" LC_ALL=C.UTF-8 TZ=UTC \
    LD_LIBRARY_PATH="${LD_LIBRARY_PATH:-}" RUSTUP_HOME="${RUSTUP_HOME:-$HOME/.rustup}" \
    PAOS_CACHE="${CARGO_HOME:-$HOME/.cargo}/registry" CARGO_HOME="$work/cargo" \
    CARGO_TARGET_DIR="$work/target" CARGO_NET_OFFLINE=true \
    PAOS_OVMF_CODE="${PAOS_OVMF_CODE:-}" PAOS_QEMU_DATA="${PAOS_QEMU_DATA:-}" \
    timeout -k 10s 300s bash -euo pipefail -s -- "$1" "$2" <<'QA' || rc=$?
clean=$(git status --porcelain)
[[ -z $clean && $(git rev-parse HEAD) == "$1" ]]
mkdir "$HOME/src" "$CARGO_HOME"
ln -s "$PAOS_CACHE" "$CARGO_HOME/registry"
timeout -k 5s 30s git archive "$1" | tar -x -C "$HOME/src"
cmp tools/qa_cloud.sh "$HOME/src/tools/qa_cloud.sh"
cd "$HOME/src"
# Only execute files in the fresh tree. / 只运行新导出目录内的源码。
python3 -I -B -S tools/qa_offline.py bash -euo pipefail -s -- "$1" "$2" <<'CHECK'
flags=()
if [[ $2 == portable ]]; then
    flags=(--exclude paos-local)
    echo "PARTIAL / 局部测试 · paos-local requires independent Linux evidence"
fi
for tool in python3 git gcc clang ld.lld rustc cargo rustfmt cargo-clippy qemu-img \
    qemu-system-x86_64 qemu-system-arm qemu-system-aarch64; do
    command -v "$tool" >/dev/null || { echo "Missing / 缺少 $tool" >&2; exit 1; }
done
python3 -B -c 'import sys, jsonschema; sys.exit(sys.version_info < (3, 11))'
timeout -k 5s 30s python3 -I -B spec/validate.py
timeout -k 5s 30s python3 -I -B - <<'LIGHT'
import sys
sys.path.insert(0, "tools")
import qa_review
sys.exit(qa_review.light(qa_review.digest(qa_review.ROOT)))
LIGHT
rustc -V
cargo -V
rc=0
timeout -k 5s 210s cargo test --workspace --locked --offline --no-fail-fast -j 2 "${flags[@]}" > "$HOME/rust.log" 2>&1 || rc=$?
if [[ $rc != 0 ]]; then tail -15 "$HOME/rust.log" >&2; fi
python3 -I -B tools/qa_counts.py "$HOME/rust.log" "$2" "$rc"
timeout -k 5s 45s python3 -I -B - <<'PY'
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
    data = os.environ.get("PAOS_QEMU_DATA")
    search = ["-L", data] if data else []
    for arch, machine, extra in (("x86_64", "q35",
                                  ["-drive", f"if=pflash,format=raw,readonly=on,file={fw}"]),
                                 ("arm", "mps2-an385", []),
                                 ("aarch64", "virt", ["-cpu", "cortex-a53"])):
        cmds = ("qmp_capabilities", "query-status", "quit")
        p = subprocess.run(["qemu-system-" + arch, "-machine", machine, "-accel", "tcg",
                            "-nodefaults", "-display", "none", "-nic", "none", "-S",
                            "-qmp", "stdio", *search, *extra], cwd=folder, timeout=15, check=True,
                           input="".join(json.dumps(dict(execute=c, id=c)) + "\n" for c in cmds),
                           stdout=subprocess.PIPE, text=True)
        replies = {x["id"]: x for x in map(json.loads, p.stdout.splitlines()) if "id" in x}
        if (any("return" not in replies.get(c, {}) for c in cmds)
                or replies["query-status"]["return"]["status"] != "prelaunch"):
            raise SystemExit("QMP probe failed")
        print(arch, "TCG prelaunch OK")
PY
CHECK
cd - >/dev/null
clean=$(git status --porcelain)
test -z "$clean"
test "$(git rev-parse HEAD)" = "$1"
printf 'Cloud preflight / 云端预检 %s %s\n' "$1" "$2"
QA
case "$rc" in
    124|137) echo "TIMEOUT or killed / 超时或进程终止" >&2 ;;
esac
exit "$rc"
