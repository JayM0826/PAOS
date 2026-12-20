#!/usr/bin/env bash
# Build a Pi 3B probe without media access or network.
# 离线构建 Pi 3B 诊断文件，不接触实体介质。
set -euo pipefail
umask 077
[[ $# = 1 && $EUID != 0 && $(uname -sm) = 'Linux x86_64' ]] || {
    echo "usage (non-root): bash hardware/armboard/build.sh NEW-DIR" >&2
    exit 2
}
src=$(realpath -e "${PAOS_LINUX_SRC:?set PAOS_LINUX_SRC, see README.md}")
here=$(dirname "$(realpath -e "$0")")
jobs=${PAOS_JOBS:-4}
[[ $jobs =~ ^[1-9][0-9]?$ && ! -e $1 && ! -L $1 ]] || exit 2
[[ $(make -sC "$src" kernelversion) == 6.12.122 ]] || exit 2
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
cache=${PAOS_PI_WORK:-"$temp/obj"}
mkdir -p -- "$cache"
obj=$(realpath -e "$cache")
exec 9< "$obj"
flock -n 9 || { echo 'board cache busy' >&2; exit 2; }

mkdir -- "$1"
out=$(realpath -e -- "$1")
mkdir "$out/boot" "$out/lab"
cd "$here/../.."

export KBUILD_BUILD_USER=paos KBUILD_BUILD_HOST=pi3b KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP='Thu Jan 1 00:00:00 UTC 1970' LC_ALL=C
cc=aarch64-linux-gnu-gcc
if command -v ccache >/dev/null; then cc="ccache $cc"; fi
args=(make -s -C "$src" O="$obj" ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- "CC=$cc")
cat distribution/triad/kernel/{common,arm64}.config "$here/pi3b.config" > "$temp/want"
KCONFIG_ALLCONFIG="$temp/want" "${args[@]}" allnoconfig >&2
if grep -Fvx -f "$obj/.config" "$temp/want" >&2; then
    echo 'unresolved Pi 3B options' >&2
    exit 1
elif [[ $? != 1 ]]; then
    exit 1
fi
"${args[@]}" -j"$jobs" Image broadcom/bcm2837-rpi-3-b.dtb >&2
install -m 600 "$obj/.config" "$out/kernel.config"
install -m 600 "$obj/arch/arm64/boot/Image" "$out/boot/kernel8.img"

# Use Linux's own dtc. / 使用同版本 Linux 所带的 dtc。
cpp -P -nostdinc -undef -D__DTS__ -x assembler-with-cpp \
    -I"$src/arch/arm/boot/dts/broadcom" -I"$src/scripts/dtc/include-prefixes" \
    -I"$src/include" "$here/pi3b.dts" |
    "$obj/scripts/dtc/dtc" -Wno-unit_address_vs_reg -Wno-simple_bus_reg \
    -I dts -O dtb -o "$out/boot/paos-pi3b.dtb"
install -m 600 "$here/config.txt" "$here/cmdline.txt" "$out/boot/"
aarch64-linux-gnu-gcc -O2 -Wall -Wextra -Werror -std=c11 -s -static \
    -fstack-protector-strong -D_FORTIFY_SOURCE=2 "$here/probe.c" -o "$temp/init"
python3 -B - "$temp/init" "$out/boot/probe.gz" <<'PY'
import gzip
from pathlib import Path
import stat
import sys

from distribution.pc.state_pack import regular, write_newc

entries = {name: (stat.S_IFDIR | 0o755, b"") for name in ("dev", "sys")}
entries["init"] = (stat.S_IFREG | 0o755, regular(Path(sys.argv[1]), 2 << 20))
with Path(sys.argv[2]).open("xb") as raw:
    with gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0) as stream:
        write_newc(stream, entries)
PY

# The original task fixture is QEMU only. / 原委托程序只在 QEMU 中使用。
bash distribution/triad/edge/build.sh "$out/lab"
(
    cd "$out"
    sha256sum boot/* kernel.config lab/edge.cpio.gz > SHA256SUMS
    sha256sum SHA256SUMS
)
