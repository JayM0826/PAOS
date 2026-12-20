#!/usr/bin/env bash
# One read-only USB image for four lab boots. / 四次实验启动共用一份只读 U 盘镜像。
set -euo pipefail
[[ $# == 2 ]] || { echo 'usage: image.sh ABS_EMPTY_DIRECTORY ABS_CLI' >&2; exit 2; }
exec bash distribution/pc/build.sh "$1" "$2" --assistant
