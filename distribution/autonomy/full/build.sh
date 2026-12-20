#!/usr/bin/env bash
# Ephemeral guest image for a private lab only. / 仅限私有实验环境的临时镜像。
set -euo pipefail
export LC_ALL=C TZ=UTC SOURCE_DATE_EPOCH=1704067200
umask 077

fail() { printf 'Full: %s\n' "$1" >&2; exit 1; }
[[ $# == 1 && $EUID != 0 && $(uname -sm) == 'Linux x86_64' ]] || fail 'expected nonroot Linux build and output directory'
out=$1
[[ -d $out && ! -L $out && -O $out && $(stat -c %a -- "$out") == 700 ]] || fail 'expected private directory'
[[ ! -e $out/full.img && ! -L $out/full.img ]] || fail 'expected fresh output'
[[ -s $out/bzImage && -f $out/bzImage && ! -L $out/bzImage ]] || fail 'missing kernel'
key=$out/full.key
[[ -f $key && -O $key && ! -L $key && $(stat -c %h:%a:%s -- "$key") =~ ^1:[46]00:129$ ]] || fail 'invalid key file'
cli=${PAOS_CLI:-$PWD/target/release/paos}
[[ $cli == /* && -f $cli && -x $cli && ! -L $cli ]] || fail 'missing trusted PAOS_CLI'
: "${PAOS_SODIUM:?set PAOS_SODIUM to the trusted libsodium prefix}"
work=$(mktemp -d /tmp/paos-full-signed.XXXXXXXX)
trap 'rm -rf -- "$work"' EXIT
root=$work/root
esp=$work/esp
efi=$esp/EFI/BOOT
mkdir -p "$root"/{bin,dev,proc,state} "$efi" "$esp/boot"
# The guest drops privileges before launching Core. / 启动 Core 前降权。
chmod 0755 "$root" "$root/bin"
gcc -O2 -static -s -Wall -Wextra -Werror -std=gnu11 -fstack-protector-strong -D_FORTIFY_SOURCE=2 \
    -I"$PAOS_SODIUM/include" distribution/autonomy/{full/init.c,trust/trust.c} \
    "$PAOS_SODIUM/lib/x86_64-linux-gnu/libsodium.a" -o "$root/init"
install -m 0400 "$key" "$root/full.key"
install -m 0755 "$cli" "$root/bin/paos"
# Resolve only a trusted, locally built CLI. / 只解析本机可信 CLI。
ldd "$cli" > "$work/ldd"
if grep -q 'not found' "$work/ldd"; then fail 'unresolved CLI library'; fi
awk '$2 == "=>" {print $3} $1 ~ /^\// {print $1}' "$work/ldd" > "$work/libs"
[[ -s $work/libs ]] || fail 'missing runtime loader'
while read -r lib; do
    [[ $lib =~ ^(/usr)?/lib(64)?/[a-zA-Z0-9_+./-]+$ && $lib != *..* ]] || fail 'unexpected library'
    install -D -m 0755 "$lib" "$root$lib"
done < "$work/libs"
(
    cd "$root"
    find . -type d -exec chmod 0755 {} +
    find . -exec touch -d "@$SOURCE_DATE_EPOCH" {} +
    find . -print0 | sort -z | cpio --null --quiet --reproducible --owner=0:0 -o -H newc
) | gzip -n > "$esp/boot/initrd.gz"
install -m 0644 "$out/bzImage" "$esp/boot/vmlinuz"
cat > "$efi/grub.cfg" <<'CFG'
linux /boot/vmlinuz console=ttyS0,115200n8 quiet loglevel=3 rdinit=/init panic=-1
initrd /boot/initrd.gz
boot
halt
CFG
grub-mkimage -O x86_64-efi -p /EFI/BOOT -c "$efi/grub.cfg" -o "$efi/BOOTX64.EFI" \
    part_gpt fat normal linux boot halt all_video efi_gop video video_fb gzio
find "$esp" -exec touch -d "@$SOURCE_DATE_EPOCH" {} +
python3 -B distribution/pc/disk.py "$esp" "$out/full.img"
