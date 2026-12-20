#!/usr/bin/env bash
# Preserve the original one-shot fixture and reuse its board and linker unchanged.
# 保留原有单次演示，直接复用原板级代码与链接脚本。
set -euo pipefail
[[ $# == 1 ]] || { echo 'usage: bash distribution/resident/micro/build.sh ABS_EMPTY_OUT' >&2; exit 2; }
base=$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
work=$(mktemp -d)
trap 'rm -f -- "$work"/{indicator.c,layout.ld,build.sh,session.h}; rmdir -- "$work"' EXIT
cp -- "$base"/../../indicator/{indicator.c,layout.ld,build.sh} "$base/session.h" "$work/"
bash "$work/build.sh" "$1"
