#!/usr/bin/env bash
set -euo pipefail

staged=$1
evidence=$2
scratch=$(mktemp -d)
guest_pid=
cleanup() {
    if [[ -n $guest_pid ]]; then
        kill -KILL "$guest_pid" 2>/dev/null || true
        wait "$guest_pid" 2>/dev/null || true
    fi
    rm -rf -- "$scratch"
}
trap cleanup EXIT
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

media=$scratch/media
iso=${3:-$scratch/paos-bios.iso}
install -d "$media/boot/grub"
install -m 0644 "$kernel" "$media/boot/vmlinuz"
install -m 0644 "$initramfs" "$media/boot/initramfs.cpio.gz"
install -m 0644 /usr/local/share/paos/grub.cfg "$media/boot/grub/grub.cfg"
grub-script-check "$media/boot/grub/grub.cfg"
grub-mkrescue -o "$iso" "$media"

disk=$scratch/state.ext4
cut_disk=$scratch/power-cut.ext4
for image in "$disk" "$cut_disk"; do
    truncate -s 64M "$image"
    mkfs.ext4 -q -F "$image"
done
{
    printf 'Guest kernel: %s\n' "$release"
    dpkg-query -W busybox-static grub-pc-bin linux-image-cloud-amd64 "linux-image-$release" qemu-system-x86 xorriso
    qemu-system-x86_64 --version
    sha256sum "$kernel" "$initramfs" "$iso" "$disk" "$cut_disk"
    printf 'Boot ISO bytes: %s\n' "$(stat -c '%s' "$iso")"
} > "$evidence/inputs.txt"
xorriso -indev "$iso" -report_el_torito plain > "$evidence/iso-boot-catalog.txt"

qemu=(qemu-system-x86_64
    -machine q35 -accel tcg -m 384 -display none -serial stdio -monitor none
    -nic none -no-reboot)
direct=(-kernel "$kernel" -initrd "$initramfs")
cmdline='console=ttyS0 quiet loglevel=3 rdinit=/init panic=-1'

record_disk() {
    printf '%s ' "$1" >> "$evidence/disk-sha256.txt"
    sha256sum "$2" >> "$evidence/disk-sha256.txt"
}

clean_boot() {
    local phase=$1 image=$2
    shift 2
    timeout -k 5s 120s "${qemu[@]}" "$@" \
        -drive "file=$image,format=raw,if=virtio,cache=none" 2>&1 | tee "$evidence/$phase.log"
    grep -Fxq "PAOS_PASS $phase" <(tr -d '\r' < "$evidence/$phase.log")
    record_disk "$phase" "$image"
}

power_cut() {
    local phase=cut-after-commit log=$evidence/cut-after-commit.log
    local deadline=$((SECONDS + 120)) exit_status=0
    "${qemu[@]}" "${direct[@]}" -append "$cmdline paos.phase=$phase" \
        -drive "file=$cut_disk,format=raw,if=virtio,cache=none" > "$log" 2>&1 </dev/null &
    guest_pid=$!
    while ! grep -Eq '^PAOS_CUT_READY[[:space:]]*$' "$log"; do
        if ! kill -0 "$guest_pid" || (( SECONDS >= deadline )); then
            cat "$log"
            printf 'Guest did not reach the cut point\n' >&2
            return 1
        fi
        sleep 0.05
    done
    # Kill this QEMU child while the guest still has the writer and filesystem open.
    kill -KILL "$guest_pid"
    wait "$guest_pid" 2>/dev/null || exit_status=$?
    guest_pid=
    test "$exit_status" -eq 137
    printf 'PAOS_HOST_SIGKILL %s\n' "$exit_status" >> "$log"
    cat "$log"
    record_disk "$phase" "$cut_disk"
}

clean_boot first "$disk" -boot order=d -cdrom "$iso"
clean_boot recovery "$disk" -boot order=d -cdrom "$iso"
power_cut
clean_boot recover-after-cut "$cut_disk" "${direct[@]}" -append "$cmdline paos.phase=recover-after-cut"
