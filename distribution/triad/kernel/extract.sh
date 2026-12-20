#!/usr/bin/env bash
# Offline, pinned source extraction. / 离线提取锁定版本的源码。
set -euo pipefail

[[ $# == 2 ]] || { echo "usage: bash extract.sh SOURCE.deb NEW-DIRECTORY" >&2; exit 1; }
deb=$(realpath -e "$1")
want=3472bf028ae51e39ff3459b7154f1d1cfd0fed40b9f51e5da980cc96c234ccbc
[[ -f $deb && $(sha256sum < "$deb") == "$want  -" ]] || {
    echo "expected Debian linux-source-6.12_6.12.122-1_all.deb" >&2
    exit 1
}
mkdir -m 700 -- "$2"
cd -- "$2"
dpkg-deb -x "$deb" package
tar -xf package/usr/src/linux-source-6.12.tar.xz
realpath linux-source-6.12
