#!/usr/bin/env bash
# Read from trusted probe kernel build only. No devices or mounts required.
# 仅使用来自可信探测内核构建的产物。无需访问设备或挂载。
set -euo pipefail
export LC_ALL=C TZ=UTC SOURCE_DATE_EPOCH=1704067200
umask 077
[[ $# == 2 && $EUID != 0 && $(uname -sm) == 'Linux x86_64' ]] || {
    echo 'usage: bash hardware/bench/pc/image.sh KERNEL-DIR NEW-OUTPUT' >&2; exit 1; }
kernel=$(realpath -e -- "$1")
for name in bzImage x86.config; do
    [[ -f $kernel/$name && -s $kernel/$name && ! -L $kernel/$name ]] || exit 1
done
mkdir -- "$2"
out=$(realpath -e -- "$2")
cd "$(dirname "$0")/../../.."
while IFS= read -r line; do
    grep -Fqx "$line" "$kernel/x86.config" || exit 1
done < hardware/probe/probe.config
for option in X86_64 EFI EFI_STUB INPUT_EVDEV USB_HID USB_XHCI_PCI DEVTMPFS; do
    grep -Fqx "CONFIG_$option=y" "$kernel/x86.config" || exit 1
done
if grep -Eq '^CONFIG_(BLOCK|NET)=' "$kernel/x86.config"; then exit 1; fi

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
root=$work/root
esp=$work/esp
efi=$esp/EFI/BOOT
mkdir -p "$root"/{dev,sys} "$efi" "$esp/boot"
gcc -std=gnu11 -Wall -Wextra -Werror -static -s -O2 -fstack-protector-strong \
    -D_FORTIFY_SOURCE=2 -ffunction-sections -fdata-sections -Wl,--gc-sections \
    hardware/bench/pc/bench.c -o "$root/init"
if grep -aqE 'PAOS_(LAB|PROBE_)' "$root/init"; then exit 1; fi
chmod 755 "$root" "$root/dev" "$root/sys" "$root/init"
(
    cd "$root"
    find . -exec touch -d "@$SOURCE_DATE_EPOCH" {} +
    find . -print0 | sort -z | cpio --null --quiet --reproducible --owner=0:0 -o -H newc
) | gzip -n > "$esp/boot/initrd.gz"
install -m 0644 "$kernel/bzImage" "$esp/boot/vmlinuz"
cat > "$efi/grub.cfg" <<'CFG'
set paos_mode=PAOS_BENCH_CANDIDATE
set gfxpayload=keep
linux /boot/vmlinuz console=tty0 consoleblank=0 quiet loglevel=0 efi=noruntime rdinit=/init panic=0
initrd /boot/initrd.gz
boot
halt
CFG
grub-mkimage -O x86_64-efi -p /EFI/BOOT -c "$efi/grub.cfg" -o "$efi/BOOTX64.EFI" \
    part_gpt fat normal linux boot halt all_video efi_gop video video_fb gzio
find "$esp" -exec touch -d "@$SOURCE_DATE_EPOCH" {} +
python3 -B distribution/pc/disk.py "$esp" "$out/bench.img"
cp "$kernel/x86.config" "$out/bench.config"
(cd "$out" && sha256sum bench.img bench.config)
