#!/usr/bin/env bash
# Reuse the Triad source recipe in a private directory, keeping its defaults intact.
# 在私有目录中叠加配置，原三规格配方与构建产物保持不变。
set -euo pipefail
[[ $# == 1 && $EUID != 0 ]] || {
    echo 'usage (non-root): bash distribution/link/kernel/build.sh OUTPUT' >&2
    exit 2
}
here=$(dirname "$(realpath -e "$0")")
base=$here/../../triad/kernel
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
for part in common x86 arm64; do
    cat "$base/$part.config" "$here/$part.config" > "$temp/$part.config"
done
cp "$base/build.sh" "$temp/build.sh"
export PAOS_KERNEL_WORK=${PAOS_KERNEL_WORK:-"$temp/work"}
export PAOS_JOBS=${PAOS_JOBS:-5}
export PAOS_KERNEL_ARCH=all
bash "$temp/build.sh" "$1"
