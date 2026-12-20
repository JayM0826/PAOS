#!/usr/bin/env bash
# Freestanding Cortex-M3 build. / 构建可独立运行的 Cortex-M3 固件。
set -euo pipefail
umask 022
export LC_ALL=C TZ=UTC

if [[ $# -ne 1 || ! -d $1 || ! -w $1 || -L $1 ]]; then
    echo 'usage: bash distribution/triad/micro/build.sh OUT_DIR' >&2
    exit 2
fi
out=$(cd -P -- "$1" && pwd -P)
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
work=$(mktemp -d -- "$out/.micro.XXXXXXXX")
trap 'rm -f -- "$work/micro.o" "$work/micro.elf"; rmdir -- "$work"' EXIT
clang --target=arm-none-eabi -mcpu=cortex-m3 -mthumb -std=gnu11 -Oz \
    -ffreestanding -fno-stack-protector -fno-ident -Wall -Wextra -Werror \
    -c mps2.c -o "$work/micro.o"
ld.lld -m armelf -static --no-undefined --build-id=none --fatal-warnings -z max-page-size=256 \
    -T ../../indicator/layout.ld "$work/micro.o" -o "$work/micro.elf"
# Publish once without replacing an existing link or file. / 原子发布，禁止覆盖已有链接或文件。
ln -T -- "$work/micro.elf" "$out/micro.elf"
