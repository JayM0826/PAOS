#!/usr/bin/env bash
# Pick one build-time role. / 在构建期固定角色。
set -euo pipefail
[[ $# == 3 ]] || { echo 'usage: image.sh ABS_EMPTY_DIRECTORY ABS_CLI full|edge' >&2; exit 2; }
case $3 in
    full) option=--unified ;;
    edge) option=--unified-edge ;;
    *) echo 'expected full or edge' >&2; exit 2 ;;
esac
exec bash distribution/pc/build.sh "$1" "$2" "$option"
