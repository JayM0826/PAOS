#!/usr/bin/env bash
# Generate private test identities in a trusted lab workspace.
# 仅在受信实验工作区内生成非公开的测试身份。
set -euo pipefail
umask 077
ulimit -c 0
[[ $# -eq 1 && $EUID -ne 0 && -d $1 && ! -L $1 ]] || exit 1
: "${PAOS_SODIUM:?set the local libsodium prefix}"
dir=$(mktemp -d)
trap 'rm -f -- "$dir/provision"; rmdir -- "$dir"' EXIT
gcc -std=c11 -O2 -Wall -Wextra -Werror -D_FORTIFY_SOURCE=2 \
    -I"$PAOS_SODIUM/include" "$(dirname "$0")/provision.c" \
    "$PAOS_SODIUM/lib/x86_64-linux-gnu/libsodium.a" -o "$dir/provision"
"$dir/provision" "$1"
