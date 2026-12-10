#!/usr/bin/env bash
set -euo pipefail

bin_dir=$1
root=$2
fixture=$(cd -- "$(dirname -- "$0")" && pwd)
install -d "$root/bin"
install -m 0755 "$bin_dir/paos" "$bin_dir/paos-locald" "$root/bin/"
install -m 0755 "$fixture/init.sh" "$root/init"

# Copy the ELF interpreter and libraries from the same system that built PAOS.
# ldd is only used on the two trusted binaries built by this workflow.
libs=$(ldd "$root/bin/paos" "$root/bin/paos-locald")
if [[ $libs == *'not found'* ]]; then
    printf '%s\n' "$libs" >&2
    exit 1
fi
mapfile -t paths < <(
    awk '/=> \// {print $3} /^[[:space:]]*\/[^[:space:]]+[[:space:]]+\(/ {print $1}' <<<"$libs" | sort -u
)
test "${#paths[@]}" -gt 0
cp -L --parents -- "${paths[@]}" "$root/"
