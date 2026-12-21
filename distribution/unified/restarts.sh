#!/usr/bin/env bash
# Run in a private disposable Linux lab only. / 仅限私有的一次性 Linux 实验目录。
set -euo pipefail
umask 077
if [[ $# != 5 || $5 != --approve || $4 != /* || $4 == *'/../'* ]]; then
    echo 'Usage: bash distribution/unified/restarts.sh BUNDLE PIN CLI NEW_ABSOLUTE_DIR --approve' >&2
    exit 2
fi
pause=${PAOS_RESTART_PAUSE_SECONDS:-0}
if [[ ! $pause =~ ^(0|[1-9][0-9]{0,2})$ ]] || ((pause > 600)); then
    echo 'Invalid pause / 等待时间应为 0–600 秒' >&2
    exit 2
fi
images=$1
pin=$2
cli=$3
root=$4
[[ $(id -u) != 0 && $(realpath -m -- "$root") == "$root" ]]
[[ "$root/" != "$(realpath -e -- "$images")/"* ]]
mkdir -m 0700 -- "$root"
base=(python3 -B -m distribution.unified.run "$images" "$pin" "$cli")
for ((i=1; i<=21; i++)); do
    if ((i > 1 && pause > 0)); then sleep "$pause"; fi
    fresh=()
    if ((i == 1)); then fresh=(--fresh); fi
    # Each launch is a separate process. Never rerun on a nonzero exit.
    # 每次独立启动，任何异常立即停止，不重试。
    "${base[@]}" "$root/pair" --approve --mode once "${fresh[@]}"
    if ((i == 2)); then
        python3 -B -m distribution.unified.test_panel "$root/pair" --empty --confirm
    fi
done
python3 -B - "$root/pair" <<'PY'
from pathlib import Path
import json
import sys

root = Path(sys.argv[1])
for n in range(1, 22):
    state = json.loads((root / f"launch-{n:02d}" / "evidence.json").read_bytes())
    if (state["mode"] != "once" or state["allowed"] is not True or state["tasks"] != 1
            or state["denials"] or state["pairings"] < 1 or
            any(state[key] != n for key in ("boots", "reports", "completed"))):
        sys.exit("cold restart mismatch / 冷重启证据不一致")
print("PASS 21 boots, 20 restarts / 21 次启动、20 次重启")
PY
"${base[@]}" "$root/reconnect" --approve --fresh --mode reconnect
