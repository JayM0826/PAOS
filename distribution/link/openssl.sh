#!/usr/bin/env bash
# Extract static dependencies after digest checks. / 校验后解包静态依赖。
set -euo pipefail
umask 077
[[ $# == 1 && $EUID != 0 ]] || exit 2
mkdir -m 700 -- "$1"
cd -- "$1"
extract() {
  local name=${1##*/} origin=https://security.debian.org/debian-security
  if [[ $1 == pool/main/* ]]; then origin=https://deb.debian.org/debian; fi
  if [[ -n ${PAOS_SSL_CACHE:-} ]]; then
    cp -- "$PAOS_SSL_CACHE/$name" "$name"
  else
    curl -fsSL --proto '=https' --proto-redir '=https' --retry 3 "$origin/$1" -o "$name"
  fi
  printf '%s  %s\n' "$2" "$name" | sha256sum --check --strict
  dpkg-deb -x "$name" .
}
extract pool/updates/main/o/openssl/libssl-dev_3.5.10-1~deb13u1_amd64.deb 52ffcd5422192b8b351012cda12825e64eac316041cae498a3f7ece5687ef557
extract pool/updates/main/o/openssl/libssl-dev_3.5.10-1~deb13u1_arm64.deb 78094590274cd032ec94fd46946ef69d4945bc43b7a001f5e22ae9ee67f3c4fc
extract pool/updates/main/libz/libzstd/libzstd-dev_1.5.7+dfsg-1+deb13u1_amd64.deb b3830d44bc032361dd116f119f44bdfb22db138f444b775c85ae365563b5b87e
extract pool/updates/main/libz/libzstd/libzstd-dev_1.5.7+dfsg-1+deb13u1_arm64.deb f24bbb15be4fe7092d4c872c3b2d157c06afe8428ef15db8169a5dcd625dcdff
extract pool/main/z/zlib/zlib1g-dev_1.3.dfsg+really1.3.1-1+deb13u1_amd64.deb 88ebb839a7a54c97dceb647e2a2bfa2451d6f440801ceef3d56f654022637eb9
extract pool/main/z/zlib/zlib1g-dev_1.3.dfsg+really1.3.1-1+deb13u1_arm64.deb b8f6740af90accda9a571ae7f3e5b0a40a83c2e9d095f4cab56b92b8ae744757
