#!/usr/bin/env bash
set -euo pipefail

bin_dir=$1
root=$2
legacy_revision=${3:-}
fixture=$(cd -- "$(dirname -- "$0")" && pwd)
install -d "$root/bin"
install -m 0755 "$bin_dir/paos" "$root/bin/"
programs=("$root/bin/paos" "$root/bin/setpriv")
if [[ -n $legacy_revision ]]; then
    test ! -e "$root/bin/paos-locald"
    printf '%s\n' "$legacy_revision" > "$root/paos-legacy-revision"
else
    install -m 0755 "$bin_dir/paos-locald" "$root/bin/"
    install -m 0644 "$fixture/console.sh" "$root/console.sh"
    install -m 0644 "$fixture/accounts.sh" "$root/accounts.sh"
    programs+=("$root/bin/paos-locald")
fi
install -m 0755 "$(command -v setpriv)" "$root/bin/setpriv"
install -m 0755 "$fixture/init.sh" "$root/init"
install -m 0644 "$fixture/database-upgrade.sh" "$root/database-upgrade.sh"

# Copy the ELF interpreter and libraries from the same system that built PAOS.
# These are the locked build outputs and the host's packaged util-linux tool.
libs=$(ldd "${programs[@]}")
if [[ $libs == *'not found'* ]]; then
    printf '%s\n' "$libs" >&2
    exit 1
fi
mapfile -t paths < <(
    awk '/=> \// {print $3} /^[[:space:]]*\/[^[:space:]]+[[:space:]]+\(/ {print $1}' <<<"$libs" | sort -u
)
test "${#paths[@]}" -gt 0
cp -L --parents -- "${paths[@]}" "$root/"
