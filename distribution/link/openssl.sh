#!/usr/bin/env bash
# Verified Debian static archives for both targets / 两种架构的静态库
set -euo pipefail
umask 077
[[ $# == 1 && $EUID != 0 ]] || exit 2
mkdir -m 700 -- "$1"
cd -- "$1"
extract() {
  local name="libssl-dev_3.5.10-1~deb13u1_$1.deb"
  if [[ -n ${PAOS_SSL_CACHE:-} ]]; then
    cp -- "$PAOS_SSL_CACHE/$name" "$name"
  else
    curl -fsSL --proto '=https' --proto-redir '=https' --retry 3 \
      "https://security.debian.org/debian-security/pool/updates/main/o/openssl/$name" -o "$name"
  fi
  printf '%s  %s\n' "$2" "$name" | sha256sum --check --strict
  dpkg-deb -x "$name" .
}
extract amd64 52ffcd5422192b8b351012cda12825e64eac316041cae498a3f7ece5687ef557
extract arm64 78094590274cd032ec94fd46946ef69d4945bc43b7a001f5e22ae9ee67f3c4fc
