#!/usr/bin/env bash
set -euo pipefail

bin_dir=$1
root=$2
fixture=$(cd -- "$(dirname -- "$0")" && pwd)
install -d "$root/bin"
install -m 0755 "$bin_dir/paos" "$bin_dir/paos-locald" "$root/bin/"
install -m 0755 "$(command -v setpriv)" "$root/bin/setpriv"
install -m 0755 "$fixture/init.sh" "$root/init"

# Copy the ELF interpreter and libraries from the same system that built PAOS.
# These are the locked build outputs and the host's packaged util-linux tool.
libs=$(ldd "$root/bin/"{paos,paos-locald,setpriv})
if [[ $libs == *'not found'* ]]; then
    printf '%s\n' "$libs" >&2
    exit 1
fi
mapfile -t paths < <(
    awk '/=> \// {print $3} /^[[:space:]]*\/[^[:space:]]+[[:space:]]+\(/ {print $1}' <<<"$libs" | sort -u
)
test "${#paths[@]}" -gt 0
cp -L --parents -- "${paths[@]}" "$root/"
