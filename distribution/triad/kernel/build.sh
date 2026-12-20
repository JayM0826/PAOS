#!/usr/bin/env bash
# Dual-target, out-of-tree Linux build. / 双目标 Linux 树外构建。
set -euo pipefail

die() { printf '%s\n' "$*" >&2; exit 1; }
[[ $# == 1 ]] || die "usage: PAOS_LINUX_SRC=... bash kernel/build.sh OUTPUT"
: "${PAOS_LINUX_SRC:?set PAOS_LINUX_SRC to unpacked Debian linux-source-6.12}"
src=$(realpath -e "$PAOS_LINUX_SRC")
here=$(dirname "$(realpath -e "$0")")
jobs=${PAOS_JOBS:-6}
[[ $jobs =~ ^[1-9][0-9]?$ ]] || die 'PAOS_JOBS must be in 1..99'
case ${PAOS_KERNEL_ARCH:-all} in
    x86) artifacts=(bzImage x86.config) ;;
    arm64) artifacts=(Image arm64.config) ;;
    all) artifacts=(bzImage x86.config Image arm64.config) ;;
    *) die 'PAOS_KERNEL_ARCH must be x86, arm64 or all' ;;
esac

[[ $(uname -sm) == 'Linux x86_64' && $EUID != 0 ]] || die 'expected unprivileged Linux x86_64 builder'
[[ ! -L $1 ]] || die 'refusing output symlink'
mkdir -p -- "$1"
out=$(realpath -e "$1")
for name in "${artifacts[@]}"; do
    [[ ! -e $out/$name && ! -L $out/$name ]] || die "refusing to overwrite $name"
done
work=${PAOS_KERNEL_WORK:-"$out/work"}
mkdir -p -- "$work"
work=$(realpath -e "$work")
exec 9< "$work"
flock -n 9 || die 'kernel object directory in use'
[[ $(make -sC "$src" kernelversion) == 6.12.122 ]] || die 'expected Linux 6.12.122'
export KBUILD_BUILD_USER=paos KBUILD_BUILD_HOST=triad KBUILD_BUILD_VERSION=1
export KBUILD_BUILD_TIMESTAMP='Thu Jan 1 00:00:00 UTC 1970' LC_ALL=C

build() {
    local arch=$1 prefix=$2 image=$3 obj="$work/$1"
    local cc=${prefix}gcc
    if command -v ccache >/dev/null; then cc="ccache $cc"; fi
    local makecmd=(make -s -C "$src" "O=$obj" "ARCH=$arch" "CROSS_COMPILE=$prefix" "CC=$cc")
    mkdir -p "$obj"
    cat "$here/common.config" "$here/$arch.config" > "$obj/triad.config"
    KCONFIG_ALLCONFIG="$obj/triad.config" "${makecmd[@]}" allnoconfig
    [[ -s $obj/.config ]] || die "empty $arch .config"
    if grep -Fvx -f "$obj/.config" "$obj/triad.config" >&2; then
        die "missing required $arch Linux options"
    elif [[ $? != 1 ]]; then
        die "could not check $arch Linux options"
    fi
    "${makecmd[@]}" -j"$jobs" "$image"
    install -m 644 "$obj/arch/$arch/boot/$image" "$out/$image"
    install -m 644 "$obj/.config" "$out/$arch.config"
}

if [[ ${PAOS_KERNEL_ARCH:-all} != arm64 ]]; then build x86 '' bzImage; fi
if [[ ${PAOS_KERNEL_ARCH:-all} != x86 ]]; then build arm64 aarch64-linux-gnu- Image; fi
