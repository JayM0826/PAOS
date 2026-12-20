#!/usr/bin/env bash
# Isolated probe kernel. Keep the ordinary Full profile intact.
# 独立探测内核，保留 Full 原配置。
set -euo pipefail
[[ $# == 1 && $EUID != 0 && -n ${PAOS_PROBE_WORK:-} ]] || {
    echo 'expected PAOS_PROBE_WORK and a new output directory' >&2; exit 1; }
umask 077
mkdir -- "$1"
out=$(realpath -e -- "$1")
cd "$(dirname "$0")/../.."
base=distribution/triad/kernel
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
# The bootloader reads the kernel and initramfs, then Linux runs in RAM.
# 引导器装载内核和初始文件系统，之后仅在内存中运行。
cp "$base/build.sh" "$temp/"
grep -Ev '^CONFIG_(BLOCK|BLK_DEV|VIRTIO_BLK|NET|INET|UNIX|SECCOMP_FILTER)=' "$base/common.config" > "$temp/common.config"
grep -Ev '^CONFIG_(SCSI|BLK_DEV_SD|USB_STORAGE)=' "$base/x86.config" > "$temp/x86.config"
cat hardware/probe/probe.config >> "$temp/x86.config"
export PAOS_KERNEL_ARCH=x86 PAOS_KERNEL_WORK="$PAOS_PROBE_WORK"
bash "$temp/build.sh" "$out"
