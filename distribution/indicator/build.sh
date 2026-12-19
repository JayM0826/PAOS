#!/usr/bin/env bash
# Standalone emulated indicator. / 独立仿真指示器。
set -euo pipefail
umask 022
export LC_ALL=C TZ=UTC
if [[ ( $# -ne 1 && ! ( $# -eq 2 && $2 == --omit-diagnostics ) ) ||
      $1 != /* || ! -d $1 || ! -r $1 || ! -x $1 ||
      $(cd -P -- "$1" && pwd -P) != "${1%/}" ]]; then
    echo 'usage: bash distribution/indicator/build.sh ABS_EMPTY_OUT [--omit-diagnostics]' >&2
    exit 2
fi
out=${1%/}
shopt -s dotglob nullglob
entries=("$out"/*)
if (( ${#entries[@]} )); then
    echo 'expected an empty output directory' >&2
    exit 2
fi

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
work=$(mktemp -d)
trap 'rm -f -- "$work/indicator.o" "$work/indicator.elf"; rmdir -- "$work"' EXIT
flags=()
if [[ $# -eq 2 ]]; then flags+=(-DOMIT_DIAGNOSTICS); fi
clang --target=arm-none-eabi -mcpu=cortex-m3 -mthumb -std=gnu11 -Oz \
    -ffreestanding -fno-stack-protector -fno-ident -Wall -Wextra -Werror \
    "${flags[@]}" -c indicator.c -o "$work/indicator.o"
ld.lld -m armelf -static --no-undefined --build-id=none --fatal-warnings -z max-page-size=256 \
    -T layout.ld "$work/indicator.o" -o "$work/indicator.elf"
set -C
cat "$work/indicator.elf" > "$out/indicator.elf"
