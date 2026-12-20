#!/usr/bin/env bash
# Extract pinned Debian static libraries into a new private prefix.
# 将固定摘要的 Debian 静态库解包到新目录。
set -euo pipefail
umask 077
[[ $# == 1 && $EUID != 0 ]] || exit 2
mkdir -m 700 -- "$1"
cd -- "$1"
get() {
    local file="libsodium-dev_1.0.18-1+deb13u1_$1.deb"
    curl --proto '=https' --proto-redir '=https' -fsSL --retry 3 \
        "https://deb.debian.org/debian/pool/main/libs/libsodium/$file" -o "$file"
    printf '%s  %s\n' "$2" "$file" | sha256sum --check --strict
    dpkg-deb -x "$file" .
}
get amd64 eb6425199b9ecd4a997a834be40dbef6ccf3974da9fe6b2c07cfed5d56423c40
get arm64 15ebade6ea8b253542a7a0c849d34043b9d143c524e2ed3ffc397c84f67a32fc
