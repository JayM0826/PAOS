#!/usr/bin/env bash
# PC Live lab / PC 独立启动实验。Only the disposable image build accesses APT.
set -euo pipefail
umask 022

# Exercise the actual runtime ABI, kernel and UEFI boot path before any PC image exists.
smoke() {
    test "$EUID" -ne 0
    test "$(dpkg --print-architecture)" = amd64
    cp /usr/local/share/paos/container-build-lock.txt /out/
    dpkg-query -W > /out/packages.txt
    kernels=(/boot/vmlinuz-*)
    test "${#kernels[@]}" -eq 1
    kernel=${kernels[0]}
    release=${kernel#/boot/vmlinuz-}
    test -s "/lib/modules/$release/modules.dep"
    grep -E '^CONFIG_(FB[^=]*|FRAMEBUFFER_CONSOLE|DRM[^=]*)=' "/boot/config-$release" > /out/display.txt
    code=/usr/share/OVMF/OVMF_CODE_4M.fd
    vars=/usr/share/OVMF/OVMF_VARS_4M.fd
    font=/usr/share/fonts/truetype/wqy/wqy-microhei.ttc
    sha256sum "$kernel" "$code" "$vars" "$font" /inputs/paos > /out/boot-inputs.sha256
    file "$kernel" /inputs/paos
    qemu-system-x86_64 --version
    grub-mkstandalone --version
    /inputs/paos intent-manifest </dev/null > /out/intent-manifest.json
    python3 -B - "$font" <<'PY'
import json
import sys
from PIL import ImageFont

with open("/out/intent-manifest.json") as f:
    manifest = json.load(f)
if (manifest["service"] != "paos.local.intent" or manifest["local_only"] is not True
        or manifest["standard"] != "status-v1" or manifest["charge"] != 0):
    raise SystemExit("unexpected intent-manifest")
font = ImageFont.truetype(sys.argv[1], size=24)
glyphs = [bytes(font.getmask(char)) for char in "状态"]
if not all(map(any, glyphs)) or glyphs[0] == glyphs[1]:
    raise SystemExit("missing Chinese glyphs")
print("CJK glyphs", font.getname(), sys.argv[1])
PY

    mkdir -p /tmp/root/dev /tmp/root/sys
    cp /bin/busybox /tmp/root/busybox
    gcc -static -O2 -Wall -Werror -x c -o /tmp/root/probe - <<'C'
#include <stdio.h>
#include <sys/utsname.h>
int main(void) {
    struct utsname u;
    if (uname(&u)) return 1;
    return printf("PAOS_PC_UEFI %s %s\n", u.machine, u.release) < 0;
}
C
    cat > /tmp/root/init <<'INIT'
#!/busybox sh
set -eu
/busybox mount -t devtmpfs devtmpfs /dev
exec </dev/console >/dev/console 2>&1
/busybox mount -t sysfs sysfs /sys
test -d /sys/firmware/efi
/probe
exec /busybox poweroff -f
INIT
    chmod 0755 /tmp/root/init
    (cd /tmp/root && find . -print0 | cpio --null -o -H newc --owner=0:0) | gzip -n > /tmp/initrd.gz
    cp "$vars" /tmp/vars.fd
    timeout -k 5s 120s qemu-system-x86_64 -machine q35 -accel tcg -m 512 \
        -display none -monitor none -serial stdio -nic none -no-reboot \
        -drive "if=pflash,unit=0,format=raw,readonly=on,file=$code" \
        -drive if=pflash,unit=1,format=raw,file=/tmp/vars.fd \
        -kernel "$kernel" -initrd /tmp/initrd.gz -append "console=ttyS0 rdinit=/init panic=-1" \
        </dev/null > /out/serial.log 2>&1
    tr -d '\r' < /out/serial.log | grep -Fx "PAOS_PC_UEFI x86_64 $release"
}

if [[ $# == 1 && $1 == --smoke ]]; then
    smoke
    exit
fi

fail() { printf 'PAOS PC: %s\n' "$*" >&2; exit 1; }
[[ $# == 1 && $1 == "${RUNNER_TEMP:?}/pc-live-x86_64" ]] || fail 'expected a fresh CI output path'
[[ $EUID != 0 && $(uname -sm) == "Linux x86_64" ]] || fail 'use an ordinary Linux x86_64 account'
[[ $RUNNER_TEMP == /* && $RUNNER_TEMP != *[,\"]* && ! $RUNNER_TEMP =~ [[:cntrl:]] ]] ||
    fail 'unsupported temporary path'
cd -- "$(dirname -- "$0")/../.."
artifact=$1
mkdir -m 0700 -- "$artifact"
work=$(mktemp -d "$RUNNER_TEMP/paos-pc.XXXXXXXX")
mkdir -- "$work"/{src,inputs,smoke,first,second,boot}
image=paos-live-x86_64.img

# Container scratch is never uploaded wholesale. On failure retain only bounded
# diagnostics and the completed stage logs, never the unverified disk.
finish() {
    local status=$?
    trap - EXIT
    python3 -B - "$work" "$artifact" "$status" <<'PY' || status=1
from pathlib import Path
import re
import shutil
import sys

work, output = map(Path, sys.argv[1:3])
total = 0
for phase in ("boot", "smoke", "first", "second"):
    folder = work / phase
    for src in sorted(folder.rglob("*")):
        rel = src.relative_to(folder)
        if (phase in {"first", "second"} and len(rel.parts) > 1 and rel.parts[0] != "evidence"):
            continue
        if (src.is_symlink() or not src.is_file() or src.stat().st_nlink != 1
                or not all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", p) for p in rel.parts)
                or src.suffix not in {".log", ".txt", ".json", ".sha256", ".png", ".ppm", ".bmp"}):
            continue
        size = src.stat().st_size
        if size > 16 * 1024**2 or total + size > 128 * 1024**2:
            continue
        dst = output / ("evidence" if phase == "boot" else phase) / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        total += size
boot = output / "evidence"
if sys.argv[3] == "0" and (work / "src/distribution/pc/build.sh").exists():
    if not any(f.is_file() and f.stat().st_size for f in boot.rglob("*")):
        raise SystemExit("missing boot evidence")
PY
    if [[ $status == 0 && -f $work/src/distribution/pc/build.sh ]]; then
        cp "$work/first/$image" "$artifact/$image"
    fi
    printf 'exit_code=%s\nphysical_hardware=not_run\n' "$status" > "$artifact/result.txt"
    (cd "$artifact" && find . -type f ! -path ./SHA256SUMS -print0 |
        LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS && sha256sum --check --quiet SHA256SUMS)
    exit "$status"
}
trap finish EXIT

commit=$(git rev-parse HEAD)
[[ $commit == "${GITHUB_SHA:?}" ]] || fail 'unexpected source commit'
git diff --exit-code --quiet HEAD --
git archive "$commit" | tar -xf - -C "$work/src"
export SOURCE_DATE_EPOCH
SOURCE_DATE_EPOCH=$(git show -s --format=%ct "$commit")
[[ -x target/debug/paos && ! -L target/debug/paos ]] || fail 'missing pilot binary'
sha256sum target/debug/paos Cargo.lock rust-toolchain.toml distribution/pc/{Dockerfile,ci.sh} \
    > "$artifact/inputs.sha256"
strip --strip-debug -o "$work/inputs/paos" target/debug/paos
chmod 0555 "$work/inputs/paos"
{
    printf 'commit=%s\nsource_date_epoch=%s\n' "$commit" "$SOURCE_DATE_EPOCH"
    rustc --version
    cargo --version
    strip --version
} > "$artifact/source.txt"

[[ -z ${BUILDX_BUILDER:-} && -z ${BUILDKIT_HOST:-} ]] || fail 'unexpected builder override'
if [[ -n ${DOCKER_HOST:-} && -z ${DOCKER_CONTEXT:-} ]]; then
    endpoint=$DOCKER_HOST
else
    endpoint=$(docker context inspect --format '{{.Endpoints.docker.Host}}')
fi
[[ $endpoint == unix:///* && $(docker version --format '{{.Server.Os}}/{{.Server.Arch}}') == linux/amd64 ]] ||
    fail 'expected a local Linux amd64 Docker engine'
pc=$work/src/distribution/pc
docker build --pull --platform linux/amd64 --iidfile "$artifact/environment-image.txt" - \
    < "$pc/Dockerfile" 2>&1 | tee "$artifact/environment.log"
builder=$(cat "$artifact/environment-image.txt")
[[ $builder =~ ^sha256:[0-9a-f]{64}$ ]] || fail 'missing environment image ID'
base=(docker run --rm --pull=never --platform linux/amd64 --user "$(id -u):$(id -g)"
    --network none --cap-drop=ALL --security-opt no-new-privileges --workdir /src
    --env SOURCE_DATE_EPOCH --env GITHUB_SHA
    --mount "type=bind,source=$work/src,target=/src,readonly")
run=("${base[@]}" --mount "type=bind,source=$work/inputs,target=/inputs,readonly")
tests=0
"${run[@]}" "$builder" python3 -B -m unittest discover -s distribution/pc 2>&1 |
    tee "$artifact/tests.log" || tests=$?
if [[ -z $(find "$pc" -name 'test*.py' -print -quit) && ( $tests == 0 || $tests == 5 ) ]]; then
    printf 'PC unit tests: not_run (no test modules in this revision)\n' | tee -a "$artifact/tests.log"
elif [[ $tests != 0 ]]; then
    fail 'PC tests failed'
fi
"${run[@]}" --mount "type=bind,source=$work/smoke,target=/out" "$builder" \
    bash distribution/pc/ci.sh --smoke 2>&1 | tee "$artifact/smoke.log"

if [[ -e $pc/build.sh || -L $pc/build.sh ]]; then
    [[ -f $pc/build.sh && ! -L $pc/build.sh && -f $pc/boot_test.py && ! -L $pc/boot_test.py ]] ||
        fail 'both PC build and boot verification scripts are required'
    for stage in first second; do
        "${run[@]}" --mount "type=bind,source=$work/$stage,target=/out" "$builder" \
            bash distribution/pc/build.sh /out /inputs/paos 2>&1 | tee "$artifact/$stage.log"
        disk=$work/$stage/$image
        [[ -f $disk && -s $disk && ! -L $disk && $(stat -c %h "$disk") == 1 ]] || fail 'missing PC image'
        (cd "$work" && sha256sum "$stage/$image") >> "$artifact/rebuild.sha256"
    done
    cmp "$work/first/$image" "$work/second/$image"
    test ! -L "$work/first/evidence"
    mkdir -p -- "$work/first/evidence"
    "${run[@]}" --mount "type=bind,source=$work/first,target=/out,readonly" \
        --mount "type=bind,source=$work/boot,target=/out/evidence" "$builder" \
        python3 -B distribution/pc/boot_test.py /out 2>&1 | tee "$artifact/boot.log"
    # A second cold boot deliberately has no diagnostic port.
    # 另一次冷启动明确移除诊断串口，只依靠本地输入、画面和关机事件验收。
    "${run[@]}" --mount "type=bind,source=$work/first,target=/out,readonly" "$builder" \
        python3 -B distribution/pc/no_uart.py /out 2>&1 | tee -a "$artifact/boot.log"
    "${run[@]}" --mount "type=bind,source=$work/first,target=/out,readonly" \
        --mount "type=bind,source=$work/boot,target=/out/evidence" "$builder" \
        python3 -B distribution/pc/system_probe.py /out 2>&1 | tee -a "$artifact/boot.log"
    # Separate cold boot. Keep the original three-boot packet independently replayable.
    # 另起一次冷启动，保持原三次启动归档可独立复验。
    "${run[@]}" --mount "type=bind,source=$work/first,target=/out,readonly" "$builder" \
        python3 -B distribution/pc/session_probe.py /out
    (cd "$work" && sha256sum --check --quiet "$artifact/rebuild.sha256")
fi
# Keep the isolated guest pack outside the PC Live release candidate.
# 多机实验包单独归档，不进入 PC Live 启动介质。
lab="$RUNNER_TEMP/paos-constellation"
mkdir -m 0700 -- "$lab"
printf '%s\n' "$commit" > "$lab/source.txt"
"${base[@]}" "$builder" python3 -B -m unittest discover -s distribution/local -v 2>&1 |
    tee "$lab/local-tests.log"
"${base[@]}" "$builder" python3 -B -m unittest discover -s distribution/mesh -v 2>&1 |
    tee "$lab/mesh-tests.log"
"${base[@]}" "$builder" python3 -B -m unittest discover -s distribution/fabric -v 2>&1 |
    tee "$lab/fabric-tests.log"
"${base[@]}" "$builder" python3 -B -m unittest discover -s distribution/forge -v 2>&1 |
    tee "$lab/forge-tests.log"
# The policy example uses synthetic data. Its output stays separate from guest receipts.
# 策略示例使用合成数据，与真实来宾回执分开保存。
"${base[@]}" "$builder" python3 -B -m distribution.forge.policy |
    tee "$lab/policy-example.json"
# Keep firmware outside PC Live and never attach Linux storage to the board.
# 固件与 PC Live 分开归档。仿真板不接入 Linux 存储。
"${base[@]}" "$builder" python3 -B -m unittest discover -s distribution/indicator -v 2>&1 |
    tee "$lab/indicator-tests.log"
# Build only the requested role. Pass the CLI to PC and Server alone.
# 每次仅构建指定角色。只给 PC 和 Server 挂载各自的 CLI。
mkdir -m 0700 -- "$lab/plans"
forge() {
    local key=$1 profile=$2 target=$3 role=$4 ui=$5
    shift 5
    local dest="$work/selected-$key"
    local -a box=("${base[@]}")
    case $key in
        pc) box+=(--mount "type=bind,source=$work/inputs,target=/inputs,readonly") ;;
        server) box+=(--mount "type=bind,source=$work/trimmed,target=/inputs,readonly") ;;
    esac
    mkdir -m 0700 -- "$dest"
    "${box[@]}" --mount "type=bind,source=$dest,target=/selected" "$builder" \
        python3 -B -m distribution.forge build /selected --revision "$commit" \
            --profile "$profile" --target "$target" --role "$role" --ui "$ui" "$@"
    cp -- "$dest/build.json" "$lab/plans/$key.json"
}
forge pc full x86_64-pc desktop panel
cmp "$work/first/$image" "$work/selected-pc/$image"
for variant in indicator minimal; do
    flags=()
    omit=()
    if [[ $variant == minimal ]]; then flags+=(--omit-diagnostics); omit+=(--omit diagnostics); fi
    forge "$variant" micro mps2-an385 indicator none "${omit[@]}"
    mkdir -m 0700 -- "$lab/$variant"
    cp -- "$work/selected-$variant/indicator.elf" "$lab/$variant/"
    "${base[@]}" --mount "type=bind,source=$lab/$variant,target=/firmware,readonly" "$builder" \
        python3 -B -m distribution.indicator.link /firmware/indicator.elf "${flags[@]}" 2>&1 |
        tee "$lab/$variant.log"
done
[[ $(stat -c %s "$lab/minimal/indicator.elf") -lt $(stat -c %s "$lab/indicator/indicator.elf") ]] ||
    fail 'diagnostic omission did not reduce the ELF'
"${run[@]}" "$builder" python3 -B -m unittest discover -s distribution/constellation -v 2>&1 |
    tee "$lab/tests.log"
# Build from a source tree that cannot access UI assets via relative includes.
# 从不含界面资源的源码副本构建无屏程序，常规 PC 镜像保留独立输入。
mkdir -m 0700 -- "$work/headless" "$work/trimmed"
(cd "$work/src" && CARGO_TARGET_DIR="$work/rust-lab" python3 -B tools/verify_core_headless.py --build "$work/headless")
strip --strip-debug -o "$work/trimmed/paos" "$work/headless/paos"
chmod 0555 "$work/trimmed/paos"
run=("${base[@]}" --mount "type=bind,source=$work/trimmed,target=/inputs,readonly")
mkdir -m 0700 -- "$lab/images" "$lab/headless" "$work/reference"
forge collector edge qemu-x86_64 collector none
forge desktop full qemu-x86_64 desktop panel
forge server full qemu-x86_64 server none
cp -- "$work/selected-collector/"{vmlinuz,edge.gz} "$work/selected-desktop/desktop.gz" \
    "$work/selected-server/server.gz" "$lab/images/"
# Prove that the old multi-role build agrees with the booted selections.
# 核对原有整组构建和实际启动的逐角色产物。
"${run[@]}" --mount "type=bind,source=$work/reference,target=/images" "$builder" \
    bash distribution/constellation/build.sh /images /inputs/paos
for file in vmlinuz edge.gz server.gz desktop.gz; do
    cmp "$work/reference/$file" "$lab/images/$file"
done
"${base[@]}" --mount "type=bind,source=$lab,target=/lab,readonly" \
    --mount "type=bind,source=$work/first,target=/pc,readonly" "$builder" \
    python3 -B -m distribution.forge.bundle /lab "/pc/$image" --revision "$commit"
"${run[@]}" --mount "type=bind,source=$lab/images,target=/images,readonly" "$builder" \
    python3 -B distribution/constellation/inventory.py /images
headless=("${run[@]}" --mount "type=bind,source=$lab/images,target=/images,readonly"
    --mount "type=bind,source=$lab/headless,target=/results" "$builder"
    python3 -B distribution/constellation/headless.py)
"${headless[@]}" /images /results
"${headless[@]}" --check /images /results
mkdir -m 0700 -- "$lab/evidence"
demo=("${run[@]}" --mount "type=bind,source=$lab/images,target=/images,readonly"
    --mount "type=bind,source=$lab/evidence,target=/results" "$builder"
    python3 -B distribution/constellation/run.py)
"${demo[@]}" /images /results
"${demo[@]}" --check /images /results
# Only the trimmed ARM guest receives the classification. Keep the three-guest
# record intact and independently recheck the new evidence before export.
# 分级仅发给精简版 ARM 来宾。保留三机记录，四机记录复验后再导出。
mkdir -m 0700 -- "$lab/four" "$lab/replay"
four=("${base[@]}" --mount "type=bind,source=$lab/images,target=/images,readonly"
    --mount "type=bind,source=$lab/minimal,target=/micro,readonly")
"${four[@]}" --mount "type=bind,source=$lab/four,target=/results" "$builder" \
    python3 -B -m distribution.constellation.four /images /micro/indicator.elf /results
four+=(--mount "type=bind,source=$lab/four,target=/results,readonly")
"${four[@]}" "$builder" python3 -B -m distribution.constellation.four --check \
    /images /micro/indicator.elf /results
"${four[@]}" --mount "type=bind,source=$lab/replay,target=/render" "$builder" \
    python3 -B -m distribution.constellation.replay /images /micro/indicator.elf /results /render/demo.html
# Run independently from the desktop recording, with two separate Server processes.
# 与桌面回放分开启动，使用两个独立的 Server 进程。
mkdir -m 0700 -- "$lab/mesh"
mesh=("${base[@]}" --mount "type=bind,source=$lab/images,target=/images,readonly"
    --mount "type=bind,source=$lab/minimal,target=/micro,readonly")
"${mesh[@]}" --mount "type=bind,source=$lab/mesh,target=/results" "$builder" \
    python3 -B -m distribution.mesh /images /micro/indicator.elf /results
"${mesh[@]}" --mount "type=bind,source=$lab/mesh,target=/results,readonly" "$builder" \
    python3 -B -m distribution.mesh --check /images /micro/indicator.elf /results
# Disposable lab only. Keep secrets in private tmpfs and the disk in build scratch.
# 临时身份只进入私有内存目录。CI 只留日志、面板画面和镜像摘要。
mkdir -m 0700 -- "$work/fabric" "$lab/fabric"
"${run[@]}" --mount "type=bind,source=$work/fabric,target=/usb" "$builder" \
    bash distribution/fabric/image.sh /usb /inputs/paos
for record in image.sha256 inputs.sha256 manifest.txt drivers.txt; do
    cp "$work/fabric/$record" "$lab/fabric-$record"
done
"${base[@]}" --mount "type=bind,source=$work/fabric,target=/usb,readonly" \
    --mount "type=bind,source=$lab/minimal,target=/micro,readonly" \
    --mount "type=bind,source=$lab/fabric,target=/results" "$builder" \
    python3 -B distribution/fabric/run.py "/usb/$image" /micro/indicator.elf /results --approve --disrupt || {
        # Keep only bounded captures and role logs, never enrollment or QMP scratch.
        # 仅留受限画面和角色日志，登记材料与控制目录不进入归档。
        mkdir -m 0700 "$work/boot/fabric"
        for item in desktop.log server.log edge.log ready.ppm result.ppm rejected-ready.ppm rejected-result.ppm; do
            f="$lab/fabric/$item"
            [[ -f $f && ! -L $f && $(stat -c %s "$f") -le 8388608 ]] || continue
            cp -- "$f" "$work/boot/fabric/$item"
        done
        fail 'guest integration failed'
    }
"${base[@]}" --mount "type=bind,source=$lab/fabric,target=/results,readonly" "$builder" \
    python3 -B distribution/fabric/evidence.py /results --disrupt | tee "$lab/fabric.json"
# Use the same Core binary in an isolated local recovery trial. Keep test keys
# and databases on private ephemeral storage outside the exported artifacts.
# 复用镜像中的核心，凭据和测试库仅留在临时盘，不进入归档。
continuity=("${run[@]}" --env PAOS_CORE_CLI=/inputs/paos
    --tmpfs /tmp:rw,exec,nosuid,nodev,size=192m,mode=1777)
"${continuity[@]}" "$builder" python3 -B -W error -m unittest discover -s distribution/continuity -t . -v 2>&1 |
    tee "$lab/continuity-tests.log"
"${continuity[@]}" "$builder" sh -ec '
    umask 077
    d=$(mktemp -d)
    cc -std=c11 -O2 -Wall -Wextra -Werror distribution/continuity/worker.c -o "$d/worker"
    exec python3 -B -W error -m distribution.continuity.demo /inputs/paos "$d/worker"
' | tee "$lab/continuity.json"
# One immutable boot image, two fresh enrollments, two recovery boots.
# 同一份只读启动镜像，两次独立登记及恢复启动。
# Run both profiles against the exact headless CLI included on the USB.
# 黑盒与来宾回归均使用即将打包到镜像的同一无界面命令行程序。
"${run[@]}" --env PAOS_CORE_CLI=/inputs/paos "$builder" \
    python3 -B -W error -m unittest discover -s distribution/corelab -t . -v 2>&1 |
    tee "$lab/core-tests.log"
"${run[@]}" "$builder" python3 -B -m distribution.corelab.check /inputs/paos |
    tee "$lab/core-check.json"
"${run[@]}" --env PAOS_CORE_CLI=/inputs/paos "$builder" \
    python3 -B -W error -m unittest discover -s distribution/assistant -t . -v 2>&1 |
    tee "$lab/assistant-tests.log"
mkdir -m 0700 -- "$work/assistant"
"${run[@]}" --mount "type=bind,source=$work/assistant,target=/usb" "$builder" \
    bash distribution/assistant/image.sh /usb /inputs/paos
for record in image.sha256 inputs.sha256 components.sha256 manifest.txt drivers.txt; do
    cp "$work/assistant/$record" "$lab/assistant-$record"
done
assistant=("${base[@]}" --mount "type=bind,source=$work/assistant,target=/usb,readonly"
    --mount "type=bind,source=$lab/minimal,target=/micro,readonly")
for scenario in normal cut; do
    results="$lab/assistant-$scenario"
    mkdir -m 0700 -- "$results"
    mode=()
    query="compare device memory"
    if [[ $scenario == cut ]]; then
        mode=(--cut)
        query="show memory usage"
    fi
    "${assistant[@]}" --mount "type=bind,source=$results,target=/results" "$builder" \
        python3 -B -m distribution.assistant.run "/usb/$image" /micro/indicator.elf /results \
        --approve --query "$query" "${mode[@]}" || {
            mkdir -m 0700 -- "$work/boot/assistant-$scenario"
            for item in desktop.log server.log edge.log resume.log query.ppm confirm.ppm result.ppm resume.ppm \
                rejected-query.ppm rejected-confirm.ppm rejected-result.ppm rejected-resume.ppm; do
                f="$results/$item"
                [[ -f $f && ! -L $f && $(stat -c %s "$f") -le 8388608 ]] || continue
                cp -- "$f" "$work/boot/assistant-$scenario/"
            done
            fail "assistant $scenario failed"
        }
    "${assistant[@]}" --mount "type=bind,source=$results,target=/results,readonly" "$builder" \
        python3 -B -m distribution.assistant.evidence /results "${mode[@]}" |
        tee "$lab/assistant-$scenario.json"
done
"${run[@]}" --mount "type=bind,source=$lab/assistant-normal,target=/normal,readonly" \
    --mount "type=bind,source=$lab/assistant-cut,target=/cut,readonly" "$builder" \
    python3 -B -m distribution.corelab.profiles /inputs/paos /normal /cut |
    tee "$lab/core-profiles.json"
(cd "$work/assistant" && sha256sum --check --quiet image.sha256)
# Archive the tested USB separately from default PC Live. Never export the state disk.
# 单独保存受测仿真镜像，不与默认 Live 混放，永不导出状态盘。
mkdir -m 0700 -- "$lab/assistant"
cp -- "$work/assistant/$image" "$lab/assistant/$image"
cmp "$work/assistant/$image" "$lab/assistant/$image"
# Resident runs only after previous guests have exited. Never export enrollment or volumes.
# 常驻系统在既有来宾退出后再启动，不导出登记材料和状态卷。
"${continuity[@]}" "$builder" python3 -B -W error -m unittest discover -s distribution/resident -t . -v 2>&1 |
    tee "$lab/resident-tests.log"
mkdir -m 0700 -- "$work/resident" "$work/indicator" "$work/resident-check"
"${run[@]}" --mount "type=bind,source=$work/resident,target=/usb" "$builder" \
    bash distribution/resident/image.sh /usb /inputs/paos
"${base[@]}" --mount "type=bind,source=$work/indicator,target=/firmware" "$builder" \
    bash distribution/resident/micro/build.sh /firmware
"${base[@]}" --mount "type=bind,source=$work/resident,target=/usb,readonly" \
    --mount "type=bind,source=$work/indicator,target=/firmware,readonly" \
    --mount "type=bind,source=$work/resident-check,target=/results" "$builder" \
    python3 -B -m distribution.resident.run "/usb/$image" /firmware/indicator.elf /results \
    --approve --mode smoke > /dev/null
"${base[@]}" --mount "type=bind,source=$work/resident-check,target=/results,readonly" "$builder" \
    python3 -B -m distribution.resident.evidence --mode smoke /results | tee "$lab/resident-check.json"
"${base[@]}" --mount "type=bind,source=$work/resident-check,target=/results,readonly" "$builder" \
    python3 -B -m distribution.resident.test_frames /results/boot-00 | tee "$lab/resident-frames.log"

(cd "$work/resident" && sha256sum --check --quiet image.sha256)
(cd "$work" && sha256sum "resident/$image" indicator/indicator.elf) > "$lab/resident.sha256"

# No credentials, network or attached state disks. / 无凭据、无网络、无附加状态盘。
"${continuity[@]}" "$builder" python3 -B -W error -m unittest discover -s distribution/standalone -t . -v 2>&1 |
    tee "$lab/standalone-tests.log"
mkdir -m 0700 -- "$work/standalone" "$lab/standalone-check"
"${run[@]}" --mount "type=bind,source=$work/standalone,target=/usb" "$builder" \
    bash distribution/standalone/image.sh /usb /inputs/paos
(cd "$work/standalone" && sha256sum --check --quiet image.sha256)
pin=$(sha256sum "$work/standalone/$image" | cut -d' ' -f1)
"${base[@]}" --mount "type=bind,source=$work/standalone,target=/usb,readonly" \
    --mount "type=bind,source=$lab/standalone-check,target=/results" "$builder" \
    python3 -B -m distribution.standalone.run "/usb/$image" /results --sha256 "$pin"
"${base[@]}" --mount "type=bind,source=$lab/standalone-check,target=/results,readonly" "$builder" \
    python3 -B -m distribution.standalone.test_panel /results
(cd "$work/standalone" && sha256sum --check --quiet image.sha256)
cp "$work/standalone/image.sha256" "$lab/standalone.sha256"

# Unified Alpha. Private enrollment and writable volumes stay in disposable temp storage.
# 统一系统。私有登记材料和可写卷仅进入一次性临时目录。
unified=("${run[@]}" --env PAOS_CORE_CLI=/inputs/paos
    --tmpfs /tmp:rw,exec,nosuid,nodev,size=512m,mode=1777)
"${unified[@]}" "$builder" python3 -B -W error -m unittest discover -s distribution/unified -t . -v 2>&1 |
    tee "$lab/unified-tests.log"
"${unified[@]}" "$builder" python3 -B -W error -m unittest cts.test_unified
"${unified[@]}" "$builder" python3 -B -W error -m cts.unified > "$lab/unified-cts.json"
mkdir -m 0700 -- "$work/unified"
"${run[@]}" --mount "type=bind,source=$work/unified,target=/candidate" "$builder" \
    python3 -B -m distribution.unified.build --profile all --target all \
    --out /candidate/images --cli /inputs/paos
pin=$(sha256sum "$work/unified/images/manifest.json" | cut -d' ' -f1)
cp "$work/unified/images/manifest.json" "$lab/unified-manifest.json"
# Exercise the same Full image with only a read-only USB disk. Keep frames private.
# 同一 Full 镜像只接只读 USB 盘启动，画面保留在临时目录。
"${unified[@]}" --mount "type=bind,source=$work/unified,target=/candidate,readonly" "$builder" \
    bash -euc '
        mkdir -m 0700 /tmp/ramcheck
        image=/candidate/images/full/paos-live-x86_64.img
        python3 -B -m distribution.standalone.run "$image" /tmp/ramcheck \
            --sha256 "$1" --unified --workspace
        mkdir -m 0700 /tmp/local-check
        python3 -B -m distribution.standalone.persistent "$image" /tmp/local-check/probe --sha256 "$1"
        python3 -B -m distribution.standalone.beta_probe "$image" /tmp/local-check/beta --sha256 "$1"
        python3 -B -m distribution.standalone.alpha_lab "$image" /tmp/local-check/alpha --sha256 "$1"
        # Fresh declaration outside the image. / 镜像之外的声明。
        printf "%s" "{\"api\":1,\"id\":\"org.demo.meter\",\"capability\":\"memory.read\",\"view\":\"available_mib\"}" > /tmp/local-check/meter.json
        python3 -B -m distribution.standalone.core_vm --app /tmp/local-check/meter.json \
            --pin aeac766f337a1d57ab41f247b0eeb1d87cff9c2cd7ca4c3cf305170dc5bac635 \
            --sha256 "$1" "$image" /tmp/local-check/core
    ' ramcheck "$(sha256sum "$work/unified/images/full/paos-live-x86_64.img" | cut -d' ' -f1)"
"${unified[@]}" --mount "type=bind,source=$work/unified,target=/candidate,readonly" "$builder" \
    bash -euc '
        python3 -B -m distribution.unified.run /candidate/images "$1" /inputs/paos /tmp/private \
            --fresh --approve --mode smoke
        python3 -B -m distribution.unified.test_panel /tmp/private --history >&2
    ' smoke "$pin" | tee "$lab/unified-smoke.json"
# Run separately. Keep volumes and all frames inside the disposable mount.
# 分开运行，私有卷和画面留在临时挂载内。
"${unified[@]}" --mount "type=bind,source=$work/unified,target=/candidate,readonly" "$builder" \
    bash -euc '
        python3 -B -m distribution.unified.run /candidate/images "$1" /inputs/paos /tmp/desk \
            --fresh --approve --mode showcase
        python3 -B -m distribution.unified.check_showcase /tmp/desk >&2
    ' showcase "$pin" | tee "$lab/unified-showcase.json"
# Opt in on one push, or use a manual CI run. Never collect private volumes.
# 在指定推送或手动 CI 验证长序列，禁止收集私有状态卷。
if [[ ${GITHUB_EVENT_NAME:-} == workflow_dispatch || ${PAOS_UNIFIED_EXTENDED:-} == 1 ||
      ( ${GITHUB_EVENT_NAME:-} == push && $(git log -1 --format=%s) == *'[unified-21]'* ) ]]; then
    "${run[@]}" --tmpfs /tmp:rw,exec,nosuid,nodev,size=1g,mode=1777 \
        --mount "type=bind,source=$work/unified,target=/candidate,readonly" "$builder" \
        bash distribution/unified/restarts.sh /candidate/images "$pin" /inputs/paos \
        /tmp/sequence --approve | tee "$lab/unified-restarts.log"
fi

(cd "$lab" && find . -type f ! -path ./SHA256SUMS -print0 |
    LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS && sha256sum --check --quiet SHA256SUMS)
sha256sum --check --quiet "$artifact/inputs.sha256"
[[ $(git rev-parse HEAD) == "$commit" ]] || fail 'source commit changed'
