#!/usr/bin/env bash
# A shared, read-only boot image for two isolated lab roles.
# 两个隔离实验角色共用的只读启动镜像。
set -euo pipefail
[[ $# == 2 ]] || { echo 'usage: image.sh ABS_EMPTY_DIRECTORY ABS_CLI' >&2; exit 2; }
exec bash distribution/pc/build.sh "$1" "$2" --resident
