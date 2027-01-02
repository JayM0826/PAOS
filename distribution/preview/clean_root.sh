#!/bin/bash
# Fresh Debian 13 userspace, shared kernel. / 全新 Debian 13 用户空间，共享内核。
set -euo pipefail
umask 077
[[ $EUID != 0 && $# == 5 ]] || { echo 'clean_root.sh EMPTY_PRIVATE_DIR VERIFIED_DEBS ARCHIVE SHA256 BOOT_SHA256' >&2; exit 2; }
src=$(cd "$(dirname "$0")/../.." && pwd)
root=$(realpath -e "$1")
[[ -d $root && -O $root && $(stat -c %a "$root") == 700 && -z $(ls -A "$root") ]]
[[ $4 =~ ^[0-9a-f]{64}$ && $5 =~ ^[0-9a-f]{64}$ ]]
# Only use a dedicated directory of trusted, APT-verified Debian packages.
# 仅使用专用目录中经 APT 核验的受信软件包。
for pkg in "$2"/*.deb; do
    dpkg-deb -x "$pkg" "$root"
done
mkdir -p "$root"/{tmp,dev,proc,home/test,check/distribution/{pc,preview}}
cp "$src"/distribution/preview/{release_check,first_run}.py "$root/check/distribution/preview/"
cp "$src/distribution/pc/disk.py" "$root/check/distribution/pc/"
cp "$3" "$root/check/full.tar.gz"
# No package scripts, inherited network or host home mount. / 不执行安装脚本，不继承网络或挂载宿主用户目录。
env -i PATH=/usr/bin:/bin LC_ALL=C.UTF-8 HOME=/home/test \
    unshare --user --map-root-user --mount --net --pid --fork bash -eu -c '
    cd "$1"
    mount --make-rprivate /
    mount -t proc proc proc
    for node in null zero random urandom; do
        touch "dev/$node"
        mount --bind "/dev/$node" "dev/$node"
    done
    exec /usr/bin/unshare --map-user=1000 --map-group=1000 --root=. --wd=/ \
        /usr/bin/python3 -IB /check/distribution/preview/first_run.py /check/full.tar.gz \
        --sha256 "$2" --boot-sha256 "$3"
' clean-root "$root" "$4" "$5"
