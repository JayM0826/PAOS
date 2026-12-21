#!/usr/bin/env bash
# Reuse the original linker script and compiler flags with a UART wake-up loop.
# 复用原链接脚本和编译参数，采用串口唤醒机制。
set -euo pipefail
[[ $# == 1 ]] || { echo 'usage: bash distribution/unified/micro/build.sh ABS_EMPTY_OUT' >&2; exit 2; }
base=$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
work=$(mktemp -d)
trap 'rm -f -- "$work"/{indicator.c,layout.ld,build.sh,session.h}; rmdir -- "$work"' EXIT
cp -- "$base"/../../indicator/{layout.ld,build.sh} "$base/indicator.c" "$base/session.h" "$work/"
bash "$work/build.sh" "$1"
