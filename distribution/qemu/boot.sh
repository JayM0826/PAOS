#!/usr/bin/env bash
set -euo pipefail
umask 022
export LC_ALL=C TZ=UTC
: "${SOURCE_DATE_EPOCH:?Set SOURCE_DATE_EPOCH to the source commit timestamp}"

staged=$1
evidence=$2
iso=$3
rebuilt_stage=$4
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
mkdir -p "$evidence"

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
build_image() {
    local input=$1 work=$2 output=$3
    local root=$work/root media=$work/media initramfs=$work/initramfs.cpio.gz
    local module name volume_date
    mkdir -p "$root"
    cp -a "$input/." "$root/"
    install -d "$root/"{dev,etc,modules,proc,state,sys}
    install -m 0755 /bin/busybox "$root/bin/busybox"
    printf 'nobody:x:65534:65534:PAOS lab user:/:/bin/sh\n' > "$root/etc/passwd"
    printf 'nogroup:x:65534:\n' > "$root/etc/group"
    ln -s busybox "$root/bin/sh"
    while IFS= read -r module; do
        name=${module##*/}
        case $name in
            *.ko.zst) zstd -q -d -c "$module" > "$root/modules/${name%.zst}"; name=${name%.zst} ;;
            *.ko.xz) xz -d -c "$module" > "$root/modules/${name%.xz}"; name=${name%.xz} ;;
            *.ko) cp -- "$module" "$root/modules/$name" ;;
            *) printf 'Unsupported kernel module format: %s\n' "$name" >&2; return 1 ;;
        esac
        printf '/modules/%s\n' "$name"
    done < "$scratch/module-paths" > "$root/modules/order"

    find "$root" -exec touch --no-dereference --date="@$SOURCE_DATE_EPOCH" {} +
    (
        cd "$root"
        find . -print0 | sort -z |
            cpio --null --create --format=newc --owner=0:0 --reproducible --quiet
    ) | gzip -n > "$initramfs"

    install -d "$media/boot/grub"
    install -m 0644 "$kernel" "$media/boot/vmlinuz"
    install -m 0644 "$initramfs" "$media/boot/initramfs.cpio.gz"
    install -m 0644 /usr/local/share/paos/grub.cfg "$media/boot/grub/grub.cfg"
    grub-script-check "$media/boot/grub/grub.cfg"
    # Generate both El Torito entries explicitly. grub-mkrescue in GRUB 2.12
    # derives its volume identifier from wall-clock time.
    grub-mkimage -O i386-pc-eltorito -p /boot/grub -o "$media/boot/grub/eltorito.img" \
        biosdisk iso9660 normal linux terminal serial echo
    grub-script-check /usr/local/share/paos/grub-efi.cfg
    grub-mkimage -O x86_64-efi -p /boot/grub -c /usr/local/share/paos/grub-efi.cfg \
        -o "$work/BOOTX64.EFI" fat iso9660 normal linux terminal serial echo search search_label
    touch --date="@$SOURCE_DATE_EPOCH" "$work/BOOTX64.EFI"
    local esp=$media/boot/grub/efi.img
    truncate -s 4M "$esp"
    mformat -i "$esp" -T 8192 -h 16 -s 32 -v PAOS_EFI -N 0x50414f53 ::
    mmd -i "$esp" ::/EFI ::/EFI/BOOT
    mcopy -m -i "$esp" "$work/BOOTX64.EFI" ::/EFI/BOOT/BOOTX64.EFI
    volume_date=$(date --date="@$SOURCE_DATE_EPOCH" '+%Y%m%d%H%M%S00')
    xorriso -as mkisofs -r -V PAOS_LAB --modification-date="$volume_date" \
        --set_all_file_dates "$volume_date" -b boot/grub/eltorito.img -c boot/boot.catalog \
        -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info \
        -eltorito-alt-boot -e boot/grub/efi.img -no-emul-boot -o "$output" "$media"
}

rebuilt_iso=$scratch/rebuilt.iso
build_image "$staged" "$scratch/first" "$iso"
build_image "$rebuilt_stage" "$scratch/rebuild" "$rebuilt_iso"
initramfs=$scratch/first/initramfs.cpio.gz
{
    printf 'SOURCE_DATE_EPOCH=%s\n' "$SOURCE_DATE_EPOCH"
    sha256sum "$staged/bin/"{paos,paos-locald} "$rebuilt_stage/bin/"{paos,paos-locald}
    sha256sum "$initramfs" "$scratch/rebuild/initramfs.cpio.gz" "$iso" "$rebuilt_iso"
    sha256sum "$scratch/"{first,rebuild}/media/boot/grub/efi.img
} > "$evidence/reproducibility.txt"
cmp "$initramfs" "$scratch/rebuild/initramfs.cpio.gz"
cmp "$scratch/"{first,rebuild}/media/boot/grub/efi.img
cmp "$iso" "$rebuilt_iso"
printf 'PASS: independent builds produced byte-identical initramfs and BIOS/UEFI ISO\n' |
    tee -a "$evidence/reproducibility.txt"

disk=$scratch/state.ext4
uefi_disk=$scratch/uefi-state.ext4
cut_disk=$scratch/power-cut.ext4
for image in "$disk" "$uefi_disk" "$cut_disk"; do
    truncate -s 64M "$image"
    mkfs.ext4 -q -F "$image"
done
{
    printf 'Guest kernel: %s\n' "$release"
    dpkg-query -W busybox-static grub-pc-bin grub-efi-amd64-bin "linux-image-$release" mtools ovmf qemu-system-x86 xorriso
    qemu-system-x86_64 --version
    sha256sum "$kernel" "$initramfs" "$iso" "$disk" "$uefi_disk" "$cut_disk"
    printf 'Boot ISO bytes: %s\n' "$(stat -c '%s' "$iso")"
} > "$evidence/inputs.txt"
dpkg-query -W > "$evidence/container-packages.txt"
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
    grep -Fxq "PAOS_PASS ${phase#uefi-}" <(tr -d '\r' < "$evidence/$phase.log")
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

optical=(-boot order=d -cdrom "$iso")
ovmf=/usr/share/OVMF
vars=$scratch/OVMF_VARS.fd
cp "$ovmf/OVMF_VARS_4M.fd" "$vars"
uefi=(-drive "if=pflash,unit=0,format=raw,readonly=on,file=$ovmf/OVMF_CODE_4M.fd"
      -drive "if=pflash,unit=1,format=raw,file=$vars")
clean_boot first "$disk" "${optical[@]}"
clean_boot recovery "$disk" "${optical[@]}"
clean_boot uefi-first "$uefi_disk" "${uefi[@]}" "${optical[@]}"
clean_boot uefi-recovery "$uefi_disk" "${uefi[@]}" "${optical[@]}"
power_cut
clean_boot recover-after-cut "$cut_disk" "${direct[@]}" -append "$cmdline paos.phase=recover-after-cut"
