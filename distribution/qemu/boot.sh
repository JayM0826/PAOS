#!/usr/bin/env bash
set -euo pipefail

staged=$1
evidence=$2
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
root=$scratch/root
mkdir -p "$root" "$evidence"
cp -a "$staged/." "$root/"
install -d "$root/"{dev,etc,modules,proc,state}
install -m 0755 /bin/busybox "$root/bin/busybox"
printf 'nobody:x:65534:65534:PAOS lab user:/:/bin/sh\n' > "$root/etc/passwd"
printf 'nogroup:x:65534:\n' > "$root/etc/group"
ln -s busybox "$root/bin/sh"

# The container installs one guest kernel. Resolve modules against that kernel,
# never the container host's uname, and preserve dependency order for init.
kernels=(/boot/vmlinuz-*)
test "${#kernels[@]}" -eq 1
kernel=${kernels[0]}
release=${kernel#/boot/vmlinuz-}
for module in virtio_pci virtio_blk ext4; do
    modprobe --set-version "$release" --show-depends "$module"
done > "$scratch/modules"
awk '$1 == "insmod" && !seen[$2]++ {print $2}' "$scratch/modules" > "$scratch/module-paths"
while IFS= read -r module; do
    name=${module##*/}
    case $name in
        *.ko.zst) zstd -q -d -c "$module" > "$root/modules/${name%.zst}"; name=${name%.zst} ;;
        *.ko.xz) xz -d -c "$module" > "$root/modules/${name%.xz}"; name=${name%.xz} ;;
        *.ko) cp -- "$module" "$root/modules/$name" ;;
        *) printf 'Unsupported kernel module format: %s\n' "$name" >&2; exit 1 ;;
    esac
    printf '/modules/%s\n' "$name"
done < "$scratch/module-paths" > "$root/modules/order"

initramfs=$scratch/initramfs.cpio.gz
(
    cd "$root"
    find . -print0 | sort -z | cpio --null --create --format=newc --owner=0:0 --quiet
) | gzip -n > "$initramfs"

disk=$scratch/state.ext4
truncate -s 64M "$disk"
mkfs.ext4 -q -F "$disk"
{
    printf 'Guest kernel: %s\n' "$release"
    dpkg-query -W busybox-static linux-image-cloud-amd64 "linux-image-$release" qemu-system-x86
    qemu-system-x86_64 --version
    sha256sum "$kernel" "$initramfs" "$disk"
} > "$evidence/inputs.txt"

for phase in first recovery; do
    timeout -k 5s 120s qemu-system-x86_64 \
        -machine q35 -accel tcg -m 384 -display none -serial stdio -monitor none \
        -nic none -no-reboot -kernel "$kernel" -initrd "$initramfs" \
        -append "console=ttyS0 quiet loglevel=3 rdinit=/init panic=-1 paos.phase=$phase" \
        -drive "file=$disk,format=raw,if=virtio,cache=none" 2>&1 | tee "$evidence/$phase.log"
    grep -Fxq "PAOS_PASS $phase" <(tr -d '\r' < "$evidence/$phase.log")
    printf '%s ' "$phase" >> "$evidence/disk-sha256.txt"
    sha256sum "$disk" >> "$evidence/disk-sha256.txt"
done
