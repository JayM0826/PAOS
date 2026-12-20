#!/usr/bin/env bash
# Read from trusted probe kernel build only. No devices or mounts required.
# 仅使用来自可信探测内核构建的产物。无需访问设备或挂载。
set -euo pipefail
export LC_ALL=C TZ=UTC SOURCE_DATE_EPOCH=1704067200
umask 077
[[ $# == 2 && $EUID != 0 && $(uname -sm) == 'Linux x86_64' ]] || {
    echo 'usage: bash hardware/probe/image.sh KERNEL-DIR NEW-OUTPUT' >&2; exit 1; }
kernel=$(realpath -e -- "$1")
for name in bzImage x86.config; do
    [[ -f $kernel/$name && -s $kernel/$name && ! -L $kernel/$name ]] || exit 1
done
mkdir -- "$2"
out=$(realpath -e -- "$2")
cd "$(dirname "$0")/../.."
while IFS= read -r line; do
    grep -Fqx "$line" "$kernel/x86.config" || exit 1
done < hardware/probe/probe.config
if grep -Eq '^CONFIG_(BLOCK|NET)=' "$kernel/x86.config"; then exit 1; fi

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
root=$work/root
esp=$work/esp
efi=$esp/EFI/BOOT
mkdir -p "$root"/{dev,sys} "$efi" "$esp/boot"
gcc -std=gnu11 -Wall -Wextra -Werror -static -s -O2 -fstack-protector-strong \
    -D_FORTIFY_SOURCE=2 hardware/probe/probe.c -o "$root/init"
chmod 755 "$root" "$root/dev" "$root/sys" "$root/init"
(
    cd "$root"
    find . -exec touch -d "@$SOURCE_DATE_EPOCH" {} +
    find . -print0 | sort -z | cpio --null --quiet --reproducible --owner=0:0 -o -H newc
) | gzip -n > "$esp/boot/initrd.gz"
install -m 0644 "$kernel/bzImage" "$esp/boot/vmlinuz"
cat > "$efi/grub.cfg" <<'CFG'
set paos_mode=PAOS_LAB
set gfxpayload=keep
linux /boot/vmlinuz console=tty0 quiet loglevel=0 efi=noruntime rdinit=/init panic=0
initrd /boot/initrd.gz
boot
halt
CFG
grub-mkimage -O x86_64-efi -p /EFI/BOOT -c "$efi/grub.cfg" -o "$efi/BOOTX64.EFI" \
    part_gpt fat normal linux boot halt all_video efi_gop video video_fb gzio
find "$esp" -exec touch -d "@$SOURCE_DATE_EPOCH" {} +
python3 -B distribution/pc/disk.py "$esp" "$out/probe.img"
cp "$kernel/x86.config" "$out/probe.config"
(cd "$out" && sha256sum probe.img probe.config)
