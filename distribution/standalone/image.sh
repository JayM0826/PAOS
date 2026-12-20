#!/usr/bin/env bash
# Offline, RAM-only desktop. / 离线启动，仅使用内存会话。
set -euo pipefail
[[ $# == 2 ]] || { echo 'usage: image.sh ABS_EMPTY_DIRECTORY ABS_CLI' >&2; exit 2; }
exec bash distribution/pc/build.sh "$1" "$2" --standalone
