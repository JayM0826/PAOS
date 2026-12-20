#!/usr/bin/env bash
# Run in the disposable Debian job only / 在一次性 Debian 作业中运行
set -euo pipefail
umask 077
[[ $EUID != 0 ]] || exit 2
work=$(mktemp -d)
file=linux-source-6.12_6.12.122-1_all.deb
curl -fsSL --proto '=https' --proto-redir '=https' --retry 3 "https://security.debian.org/debian-security/pool/updates/main/l/linux/$file" -o "$work/linux.deb"
bash distribution/triad/kernel/extract.sh "$work/linux.deb" "$work/src"
export PAOS_LINUX_SRC="$work/src/linux-source-6.12" PAOS_JOBS="$(nproc)"
bash distribution/link/openssl.sh "$work/ssl"
export PAOS_OPENSSL="$work/ssl/usr"
python3 -B -m unittest -v distribution.link.{test_bundle,test_view,test_relay,identity.test_identity,kernel.test_kernel,guest.test_guest,tls.test_tls}
bash distribution/link/kernel/build.sh "$work/kernels"
python3 -B -m distribution.link.kernel.smoke "$work/kernels"
pin=$(python3 -B -m distribution.link build "$work/kernels" "$work/public")
python3 -B -m distribution.link enroll "$work/domain"
for i in 1 2; do
  python3 -B -m distribution.link read "$work/public" --sha256 "$pin" --domain "$work/domain"
done
python3 -B -m distribution.link exercise "$work/public" --sha256 "$pin" | tee "$work/report.json"
python3 -B -m distribution.link.view "$work/report.json" --sha256 "$pin" > "$work/report.html"
