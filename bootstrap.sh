#!/usr/bin/env bash
# Run from any directory. / 可从任意目录运行。
set -eu
umask 077
cd -- "$(dirname -- "$0")"
command -v python3 >/dev/null || { echo 'Install Python 3.11+ / 请安装 Python 3.11+' >&2; exit 2; }
exec python3 -I -B -S tools/takeover.py "$@"
