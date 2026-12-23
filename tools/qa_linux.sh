#!/usr/bin/env bash
# Run only in a trusted, clean Linux checkout. / 仅用于可信、干净的 Linux 检出。
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
if [[ $# != 3 || "$1" != --virtual-only || ! "$2" =~ ^[0-9a-f]{40}$ ]]; then
    echo "Usage: bash tools/qa_linux.sh --virtual-only COMMIT smoke|reconnect|endurance-8h" >&2
    exit 2
fi
case "$3" in
    smoke|reconnect) mode=$3 ;;
    endurance-8h) mode=endurance ;;
    *) exit 2 ;;
esac
[[ $(uname -sm) == 'Linux x86_64' && $EUID -ne 0 ]]
clean=$(git status --porcelain)
[[ $(git rev-parse HEAD) == "$2" && -z "$clean" ]]
for tool in cargo rustc python3 qemu-system-x86_64 qemu-system-arm clang ld.lld \
            openssl mcopy mkfs.fat sgdisk grub-mkstandalone flock; do
    command -v "$tool" >/dev/null || { echo "Missing / 缺少 $tool" >&2; exit 1; }
done
timeout -k 5s 20s python3 -I -B -c 'from PIL import Image'
lab="$HOME/qa-lab"
mkdir -p "$lab"
python3 -I -B - "$lab" <<'PY'
from pathlib import Path
import os
import shutil
import sys
lab = Path(sys.argv[1])
for path in (lab, lab / "runs"):
    if path != lab:
        path.mkdir(mode=0o700, exist_ok=True)
    st = path.stat()
    if (path.resolve() != path or st.st_uid != os.getuid() or st.st_mode & 0o077
            or path.is_relative_to(Path.cwd()) or shutil.disk_usage(path).free < 3 * 1024**3):
        raise SystemExit("Require private native storage outside checkout, 3 GiB free")
PY
case $(stat -f -c %T "$lab/runs") in
    ext2/ext3|btrfs|xfs) ;;
    *) echo "Require Linux storage / 需要 Linux 原生文件系统" >&2; exit 1 ;;
esac
exec 9<"$lab/runs"
flock -n 9 || { echo "Lab busy / 台架忙" >&2; exit 1; }
job=$(mktemp -d "$lab/runs/$mode.XXXXXXXX")
printf 'Run / 运行 %s\n' "${job##*/}"
printf '%s\n' "$2" > "$job/commit"
printf '%s\n' "$mode" > "$job/mode"
# A missing success marker means inspect this attempt, never resume automatically.
# 未见成功标记须核查现场，不自动恢复。
trap 'echo "STOP / 已停止，请检查私有目录" >&2' ERR
mkdir "$job/src"
timeout -k 5s 60s git archive "$2" | timeout -k 5s 60s tar -x -C "$job/src"
cmp tools/qa_linux.sh "$job/src/tools/qa_linux.sh"
cd "$job/src"
export LC_ALL=C.UTF-8 TZ=UTC CARGO_TARGET_DIR="$lab/target"
timeout -k 10s 900s cargo build --locked --offline --release -p paos-cli --no-default-features -j 4 > "$job/build.log" 2>&1
install -m 755 "$CARGO_TARGET_DIR/release/paos" "$job/paos"
timeout -k 10s 900s python3 -B -m distribution.unified.build --profile all --target all \
    --out "$job/images" --cli "$job/paos" > "$job/pin" 2>> "$job/build.log"
pin=$(cat "$job/pin")
[[ "$pin" =~ ^[a-f0-9]{64}$ ]]
timeout -k 10s 900s python3 -B -m distribution.unified.build --profile all --target all \
    --out "$job/images" --verify "$pin" >> "$job/build.log" 2>&1
python3 -B -m distribution.unified.run "$job/images" "$pin" "$job/paos" "$job/pair" \
    --fresh --approve --mode "$mode" > "$job/results.jsonl" 2> "$job/run.log"
if [[ "$mode" == smoke ]]; then
    python3 -B -m distribution.unified.test_panel "$job/pair" --history
fi
python3 -I -B tools/qa_finish.py "$job" "$2" "$pin" "$mode"
