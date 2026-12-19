#!/usr/bin/env bash
# Native, non-root Linux lab. Inputs must be trusted independently.
# 在本地 Linux 以普通用户运行，输入来源由操作者单独核对。
set -euo pipefail
umask 077
unset GLOBIGNORE
export LC_ALL=C TZ=UTC PYTHONDONTWRITEBYTECODE=1
if [[ $# != 1 || $1 != /* || ! -d $1 || ! -O $1 || ! -r $1 || ! -w $1 || ! -x $1 ||
      $(realpath -e -- "$1") != "$1" ||
      $EUID == 0 || $(uname -sm) != 'Linux x86_64' ]]; then
    echo "usage (non-root Linux x86_64): bash distribution/local/lab.sh ABS_EMPTY_DIRECTORY" >&2
    exit 2
fi
out=$1
[[ $(stat -c %a -- "$out") == 700 ]] || { echo 'Use a private 0700 directory' >&2; exit 2; }
shopt -s nullglob dotglob
files=("$out"/*)
[[ ${#files[@]} == 0 ]] || { echo 'Output directory is not empty' >&2; exit 2; }
[[ -x /inputs/paos && -f /inputs/paos && ! -L /inputs/paos ]] || {
    echo 'Supply the reviewed executable at /inputs/paos' >&2
    exit 2
}
# Private directories prevent a cached object or a partial build becoming a result.
# 各角色写入独立目录。每次重新核对产物，不复用上次的结果。
jobs_limit=$(python3 -B - <<'PY'
from distribution.local.verify import host_limits
cpus, mib = host_limits()
if not mib or mib < 3072:
    raise SystemExit("Need at least 3 GiB free for emulation")
print(max(1, min(4, cpus, mib // 1024)))
PY
)
mkdir -- "$out"/{edge,server,desktop,images,minimal,headless}
pids=()
cancel() {
    trap - INT TERM HUP
    # GNU timeout forwards TERM to its managed process group.
    # 由 GNU timeout 转发信号并回收各个独立进程组。
    local child
    local -a active=()
    mapfile -t active < <(jobs -pr)
    for child in "${active[@]}"; do kill -TERM "$child" 2>/dev/null || :; done
    # A child may ignore TERM after timeout's immediate child exits.
    # 直接子进程退出后，同组后代仍可能忽略 TERM。
    sleep 0.3
    for child in "${active[@]}"; do
        kill -KILL -- "-$child" 2>/dev/null || :
    done
    wait || :
    exit 130
}
trap cancel INT TERM HUP
finish_wave() {
    local failed=0 pid
    for pid in "${pids[@]}"; do
        wait "$pid" || failed=1
    done
    pids=()
    (( failed == 0 ))
}
echo "Local Linux build slots: $jobs_limit"
sha256sum /inputs/paos > "$out/cli.sha256"
for role in edge server desktop minimal; do
    if [[ $role == minimal ]]; then
        timeout -k 10s 180 bash distribution/indicator/build.sh "$out/minimal" --omit-diagnostics &
    else
        timeout -k 10s 180 bash distribution/constellation/build.sh "$out/$role" /inputs/paos --role "$role" &
    fi
    pids+=("$!")
    if (( ${#pids[@]} == jobs_limit )); then finish_wave; fi
done
finish_wave
for role in edge server desktop; do
    cmp "$out/edge/vmlinuz" "$out/$role/vmlinuz"
    cp -- "$out/$role/$role.gz" "$out/images/"
done
cp -- "$out/edge/vmlinuz" "$out/images/"
sha256sum -c "$out/cli.sha256"
python3 -B distribution/constellation/inventory.py "$out/images"
timeout -k 10s 300 python3 -B distribution/constellation/headless.py "$out/images" "$out/headless" &
pids+=("$!")
if (( jobs_limit == 1 )); then finish_wave; fi
timeout -k 10s 150 python3 -B -m distribution.indicator.link "$out/minimal/indicator.elf" --omit-diagnostics &
pids+=("$!")
finish_wave
python3 -B distribution/constellation/headless.py --check "$out/images" "$out/headless"
echo 'PASS local Linux build and emulation'
