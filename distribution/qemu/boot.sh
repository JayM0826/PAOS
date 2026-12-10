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

disk=$scratch/state.ext4
cut_disk=$scratch/power-cut.ext4
for image in "$disk" "$cut_disk"; do
    truncate -s 64M "$image"
    mkfs.ext4 -q -F "$image"
done
{
    printf 'Guest kernel: %s\n' "$release"
    dpkg-query -W busybox-static linux-image-cloud-amd64 "linux-image-$release" qemu-system-x86
    qemu-system-x86_64 --version
    sha256sum "$kernel" "$initramfs" "$disk" "$cut_disk"
} > "$evidence/inputs.txt"

qemu=(qemu-system-x86_64
    -machine q35 -accel tcg -m 384 -display none -serial stdio -monitor none
    -nic none -no-reboot -kernel "$kernel" -initrd "$initramfs")
cmdline='console=ttyS0 quiet loglevel=3 rdinit=/init panic=-1'

record_disk() {
    printf '%s ' "$1" >> "$evidence/disk-sha256.txt"
    sha256sum "$2" >> "$evidence/disk-sha256.txt"
}

clean_boot() {
    local phase=$1 image=$2
    timeout -k 5s 120s "${qemu[@]}" -append "$cmdline paos.phase=$phase" \
        -drive "file=$image,format=raw,if=virtio,cache=none" 2>&1 | tee "$evidence/$phase.log"
    grep -Fxq "PAOS_PASS $phase" <(tr -d '\r' < "$evidence/$phase.log")
    record_disk "$phase" "$image"
}

power_cut() {
    local phase=cut-after-commit log=$evidence/cut-after-commit.log
    local deadline=$((SECONDS + 120)) exit_status=0
    "${qemu[@]}" -append "$cmdline paos.phase=$phase" \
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

clean_boot first "$disk"
clean_boot recovery "$disk"
power_cut
clean_boot recover-after-cut "$cut_disk"
