#!/usr/bin/env bash
# Single image entry point for the three guest roles. / 三种来宾角色共用的镜像入口。
set -euo pipefail
[[ $# == 2 ]] || { echo 'usage: image.sh ABS_EMPTY_DIRECTORY ABS_CLI' >&2; exit 2; }
exec bash distribution/pc/build.sh "$1" "$2" --fabric
