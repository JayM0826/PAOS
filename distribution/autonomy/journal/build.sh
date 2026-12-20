#!/usr/bin/env bash
# Initialize new regular files for one private test. / 为一次隔离实验创建全新文件。
set -euo pipefail
umask 077
ulimit -c 0
[[ $# == 1 && $EUID -ne 0 && -d $1 && ! -L $1 ]] || exit 2
: "${PAOS_SODIUM:?expected libsodium prefix}"
here=distribution/autonomy
out=$(realpath -e -- "$1")
tmp=$(mktemp -d /tmp/paos-journal.XXXXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
gcc -std=c11 -O2 -Wall -Wextra -Werror -fstack-protector-strong -D_FORTIFY_SOURCE=2 \
    -DJOURNAL_PROVISION -DJOURNAL_HOST -I"$PAOS_SODIUM/include" \
    "$here/journal/journal.c" "$here/trust/trust.c" \
    "$PAOS_SODIUM/lib/x86_64-linux-gnu/libsodium.a" -o "$tmp/provision"
cd -- "$out"
"$tmp/provision"
