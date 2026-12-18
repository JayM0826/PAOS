#!/usr/bin/env bash
set -euo pipefail
umask 022
export LC_ALL=C TZ=UTC
: "${SOURCE_DATE_EPOCH:?Set SOURCE_DATE_EPOCH to the source commit timestamp}"

if [[ $# != 1 || ( $1 != --build-only && $1 != --boot-existing && $1 != --console ) ]]; then
    printf 'Expected --build-only, --console or --boot-existing inside the disposable builder\n' >&2
    exit 2
fi
phase=$1
arch=$(dpkg --print-architecture)
case $arch in
    amd64)
        efi_target=x86_64-efi
        efi_binary=BOOTX64.EFI
        firmware=/usr/share/OVMF/OVMF_CODE_4M.fd
        firmware_vars=/usr/share/OVMF/OVMF_VARS_4M.fd
        console=ttyS0
        emulator=qemu-system-x86_64
        machine=q35
        cpu=()
        ;;
    arm64)
        efi_target=arm64-efi
        efi_binary=BOOTAA64.EFI
        firmware=/usr/share/AAVMF/AAVMF_CODE.fd
        firmware_vars=/usr/share/AAVMF/AAVMF_VARS.fd
        console=ttyAMA0
        emulator=qemu-system-aarch64
        machine=virt
        cpu=(-cpu cortex-a57)
        ;;
    *) printf 'Unsupported lab architecture: %s\n' "$arch" >&2; exit 1 ;;
esac

staged=/staged
evidence=/evidence
iso=/images/paos-${emulator#qemu-system-}.iso
rebuilt_stage=/rebuilt
legacy_stage=/legacy
probe_stage=/probe
# A new container owns each phase. Keep the paths in the two sets of
# SHA-256 records identical without sharing the writable scratch trees.
scratch=/tmp/paos-qemu
mkdir -m 0700 "$scratch"
guest_pid=
cleanup() {
    if [[ -n $guest_pid ]]; then
        kill -KILL "$guest_pid" 2>/dev/null || true
        wait "$guest_pid" 2>/dev/null || true
    fi
    rm -rf -- "$scratch"
}
trap cleanup EXIT
if [[ ! -f $evidence/target.json || ! -s $evidence/target.json ]]; then
    printf 'Expected a nonempty host-prepared target.json in the evidence directory\n' >&2
    exit 1
fi

# The container installs one guest kernel. Resolve modules against that kernel,
# never the container host's uname, and preserve dependency order for init.
kernels=(/boot/vmlinuz-*)
test "${#kernels[@]}" -eq 1
kernel=${kernels[0]}
release=${kernel#/boot/vmlinuz-}
if [[ $arch == arm64 ]] && gzip -t "$kernel" 2>/dev/null; then
    gzip -dc "$kernel" > "$scratch/Image"
    kernel=$scratch/Image
fi
for module in virtio_pci virtio_blk ext4; do
    modprobe --set-version "$release" --show-depends "$module"
done > "$scratch/modules"
awk '$1 == "insmod" && !seen[$2]++ {print $2}' "$scratch/modules" > "$scratch/module-paths"
build_image() {
    local input=$1 work=$2 output=$3
    local grub_config=${4:-/usr/local/share/paos/grub.cfg}
    local root=$work/root media=$work/media initramfs=$work/initramfs.cpio.gz
    local module name volume_date
    local module_paths=$scratch/module-paths
    local -a bios_entry=() slot_modules=()
    mkdir -p "$root"
    if [[ $# == 4 ]]; then
        # Only the slot fixture mounts the auxiliary Q35 SATA disk in Linux.
        module_paths=$work/module-paths
        {
            cat "$scratch/modules"
            modprobe --set-version "$release" --show-depends ahci
            modprobe --set-version "$release" --show-depends sd_mod
        } | awk '$1 == "insmod" && !seen[$2]++ {print $2}' > "$module_paths"
    fi
    cp -a "$input/." "$root/"
    # Bind the host-validated manifest to both rebuilds, the slots and the legacy lab.
    install -m 0644 "$evidence/target.json" "$root/paos-target.json"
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
    done < "$module_paths" > "$root/modules/order"

    find "$root" -exec touch --no-dereference --date="@$SOURCE_DATE_EPOCH" {} +
    (
        cd "$root"
        find . -print0 | sort -z |
            cpio --null --create --format=newc --owner=0:0 --reproducible --quiet
    ) | gzip -n > "$initramfs"

    install -d "$media/boot/grub"
    install -m 0644 "$kernel" "$media/boot/vmlinuz"
    install -m 0644 "$initramfs" "$media/boot/initramfs.cpio.gz"
    sed "s/@CONSOLE@/$console/g" "$grub_config" > "$media/boot/grub/grub.cfg"
    grub-script-check "$media/boot/grub/grub.cfg"
    # Generate El Torito entries explicitly. grub-mkrescue in GRUB 2.12
    # derives its volume identifier from wall-clock time.
    if [[ $arch == amd64 ]]; then
        if [[ $# == 4 ]]; then
            slot_modules=(ext2 search search_label loadenv test)
            # Give B a distinct payload while sharing the same locked pilot build.
            mkdir "$work/trial"
            touch --date="@$SOURCE_DATE_EPOCH" "$work/trial/paos-slot-b"
            cp "$initramfs" "$media/boot/slot-b.cpio.gz"
            (
                cd "$work/trial"
                printf 'paos-slot-b\0' |
                    cpio --null --create --format=newc --owner=0:0 --reproducible --quiet
            ) | gzip -n >> "$media/boot/slot-b.cpio.gz"
        fi
        grub-mkimage -O i386-pc-eltorito -p /boot/grub -o "$media/boot/grub/eltorito.img" \
            biosdisk iso9660 normal linux terminal serial echo "${slot_modules[@]}"
        bios_entry=(-b boot/grub/eltorito.img -no-emul-boot -boot-load-size 4 \
                    -boot-info-table --grub2-boot-info -eltorito-alt-boot)
    fi
    grub-script-check /usr/local/share/paos/grub-efi.cfg
    grub-mkimage -O "$efi_target" -p /boot/grub -c /usr/local/share/paos/grub-efi.cfg \
        -o "$work/$efi_binary" fat iso9660 normal linux terminal serial echo search search_label
    touch --date="@$SOURCE_DATE_EPOCH" "$work/$efi_binary"
    local esp=$media/boot/grub/efi.img
    truncate -s 4M "$esp"
    mformat -i "$esp" -T 8192 -h 16 -s 32 -v PAOS_EFI -N 0x50414f53 ::
    mmd -i "$esp" ::/EFI ::/EFI/BOOT
    mcopy -m -i "$esp" "$work/$efi_binary" "::/EFI/BOOT/$efi_binary"
    volume_date=$(date --date="@$SOURCE_DATE_EPOCH" '+%Y%m%d%H%M%S00')
    xorriso -as mkisofs -r -V PAOS_LAB --modification-date="$volume_date" \
        --set_all_file_dates "$volume_date" -c boot/boot.catalog "${bios_entry[@]}" \
        -e boot/grub/efi.img -no-emul-boot -o "$output" "$media"
}

initramfs=$scratch/first/initramfs.cpio.gz
memory_mib=512
write_inputs() {
    printf 'Boot payloads: paos-lab-image-2\n'
    printf 'Guest kernel: %s\n' "$release"
    "$emulator" --version
    sha256sum "$kernel" "$initramfs" "$iso" "$firmware" "$firmware_vars"
    printf 'Boot ISO bytes: %s\n' "$(stat -c '%s' "$iso")"
}

if [[ $phase == --build-only ]]; then
    rebuilt_iso=$scratch/rebuilt.iso
    build_image "$staged" "$scratch/first" "$iso"
    build_image "$rebuilt_stage" "$scratch/rebuild" "$rebuilt_iso"
    {
        printf 'SOURCE_DATE_EPOCH=%s\n' "$SOURCE_DATE_EPOCH"
        sha256sum "$staged/bin/"{paos,paos-locald} "$rebuilt_stage/bin/"{paos,paos-locald}
        sha256sum "$initramfs" "$scratch/rebuild/initramfs.cpio.gz" "$iso" "$rebuilt_iso"
        sha256sum "$scratch/"{first,rebuild}/media/boot/grub/efi.img
    } > "$evidence/reproducibility.txt"
    cmp "$initramfs" "$scratch/rebuild/initramfs.cpio.gz"
    cmp "$scratch/"{first,rebuild}/media/boot/grub/efi.img
    cmp "$iso" "$rebuilt_iso"
    printf 'PASS: independent builds produced byte-identical initramfs, EFI image and ISO\n' |
        tee -a "$evidence/reproducibility.txt"
    write_inputs > "$evidence/inputs.txt"
    dpkg-query -W > "$evidence/container-packages.txt"
    cp /usr/local/share/paos/container-build-lock.txt "$evidence/container-build-lock.txt"
    xorriso -indev "$iso" -report_el_torito plain > "$evidence/iso-boot-catalog.txt"
    # Resolve the actual GRUB paths in the finished ISO. Extract into this
    # container's private scratch tree only. Keep only addresses in evidence.
    locations=(-find /boot/vmlinuz -exec report_lba --
               -find /boot/initramfs.cpio.gz -exec report_lba --)
    if [[ $arch == amd64 ]]; then
        # El Torito describes just the initial BIOS load, not its entire file.
        locations+=(-find /boot/grub/eltorito.img -exec report_lba --)
    fi
    xorriso -osirrox on -indev "$iso" \
        -extract_single /boot/vmlinuz "$scratch/iso-kernel" \
        -extract_single /boot/initramfs.cpio.gz "$scratch/iso-initramfs" \
        "${locations[@]}" | grep '^File data lba:' > "$evidence/iso-payloads.txt"
    cmp "$kernel" "$scratch/iso-kernel"
    cmp "$initramfs" "$scratch/iso-initramfs"
    printf 'machine=%s\nconsole=%s\nmemory_mib=%s\n' "$machine" "$console" "$memory_mib" \
        > "$evidence/target-runtime.txt"
    cp "$initramfs" /images/initramfs.cpio.gz
    exit 0
fi

if [[ $phase == --console ]]; then
    test -s "$evidence/build-image.json"
    mkdir "$scratch/first"
    cp /images/initramfs.cpio.gz "$initramfs"
    write_inputs > "$scratch/console-inputs.txt"
    cmp "$evidence/inputs.txt" "$scratch/console-inputs.txt"
    disk=$scratch/console.ext4
    truncate -s 64M "$disk"
    mkfs.ext4 -q -F "$disk"
    framing=lf
    if [[ -t 0 ]]; then framing=cr; fi
    for session in console-first console-resume; do
        timeout --foreground -k 5s 180s "$emulator" -machine "$machine" "${cpu[@]}" \
            -accel tcg -m "$memory_mib" -display none -serial stdio -monitor none \
            -nic none -no-reboot -kernel "$kernel" -initrd "$initramfs" \
            -append "console=$console quiet loglevel=3 rdinit=/init panic=-1 paos.framing=$framing paos.phase=$session" \
            -drive "file=$disk,format=raw,if=virtio,cache=none"
    done
    exit 0
fi

# The second container receives the verified primary ISO and initramfs read-only.
if [[ ! -s $evidence/build-image.json || ! -x $probe_stage/paos-migration-probe || ! -x $legacy_stage/bin/paos ]]; then
    printf 'Expected the standalone build summary, probe and historical CLI\n' >&2
    exit 1
fi
mkdir "$scratch/first"
cp /images/initramfs.cpio.gz "$initramfs"
write_inputs > "$scratch/boot-inputs.txt"
cmp "$evidence/inputs.txt" "$scratch/boot-inputs.txt"

uefi_disk=$scratch/uefi-state.ext4
cut_disk=$scratch/power-cut.ext4
full_disk=$scratch/full-storage.ext4
reserve_disk=$scratch/ext4-reserve-storage.ext4
accounts_disk=$scratch/accounts.ext4
state_disks=("$accounts_disk" "$uefi_disk" "$cut_disk" "$full_disk" "$reserve_disk")
if [[ -n $probe_stage ]]; then
    reserve_transaction_disk=$scratch/ext4-reserve-transaction.ext4
    reserve_commit_disk=$scratch/ext4-reserve-commit.ext4
    reserve_precommit_disk=$scratch/ext4-reserve-precommit.ext4
    state_disks+=("$reserve_transaction_disk" "$reserve_commit_disk" "$reserve_precommit_disk")
fi
if [[ $arch == amd64 ]]; then
    bios_disk=$scratch/bios-state.ext4
    state_disks+=("$bios_disk")
fi
for image in "${state_disks[@]}"; do
    truncate -s 64M "$image"
    mkfs.ext4 -q -F "$image"
done
sha256sum "${state_disks[@]}" >> "$evidence/inputs.txt"

qemu=("$emulator" -machine "$machine" "${cpu[@]}"
    -accel tcg -m "$memory_mib" -display none -serial stdio -monitor none
    -nic none -no-reboot)
direct=(-kernel "$kernel" -initrd "$initramfs")
cmdline="console=$console quiet loglevel=3 rdinit=/init panic=-1"
reserve_direct=("${direct[@]}")
if [[ -n $probe_stage ]]; then
    mkdir -p "$scratch/probe-fixture/bin"
    cp "$probe_stage/paos-migration-probe" "$scratch/probe-fixture/bin/"
    probe_initramfs=$scratch/probe.cpio.gz
    cp "$initramfs" "$probe_initramfs"
    (
        cd "$scratch/probe-fixture"
        printf 'bin/paos-migration-probe\0' |
            cpio --null --create --format=newc --owner=0:0 --reproducible --quiet
    ) | gzip -n >> "$probe_initramfs"
    probe_direct=(-kernel "$kernel" -initrd "$probe_initramfs")
    reserve_direct=("${probe_direct[@]}")
fi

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

# Append only to a private copy. No probe in normal or recovery boots.
accounts_initramfs=$scratch/accounts.cpio.gz
cp "$initramfs" "$accounts_initramfs"
(
    cd "$probe_stage"
    test -x account-probe && test -s accounts.sh || exit 1
    printf 'account-probe\0accounts.sh\0' |
        cpio --null --create --format=newc --owner=0:0 --reproducible --quiet
) | gzip -n >> "$accounts_initramfs"
clean_boot accounts "$accounts_disk" -kernel "$kernel" -initrd "$accounts_initramfs" -append "$cmdline paos.phase=accounts"

hard_stop() {
    local phase=$1 image=$2 marker=$3
    shift 3
    local log=$evidence/$phase.log
    local deadline=$((SECONDS + 120)) exit_status=0
    "${qemu[@]}" -drive "file=$image,format=raw,if=virtio,index=0,cache=none" "$@" > "$log" 2>&1 </dev/null &
    guest_pid=$!
    while ! grep -Eq "^${marker}[[:space:]]*$" "$log"; do
        if ! kill -0 "$guest_pid" || (( SECONDS >= deadline )); then
            cat "$log"
            printf 'Guest did not reach the cut point\n' >&2
            return 1
        fi
        sleep 0.05
    done
    # Only this disposable QEMU child is stopped at the test's cut point.
    kill -KILL "$guest_pid"
    wait "$guest_pid" 2>/dev/null || exit_status=$?
    guest_pid=
    test "$exit_status" -eq 137
    printf 'PAOS_HOST_SIGKILL %s\n' "$exit_status" >> "$log"
    cat "$log"
    record_disk "$phase" "$image"
}

exercise_slots() {
    local slot_iso=$scratch/paos-slots.iso slot_disk=$scratch/slot-state.ext4
    local control=$scratch/slot-control.ext2 control_files=$scratch/control
    local candidate=$scratch/slots/media/boot/slot-b.cpio.gz source=$scratch/slot-source.raw
    local candidate_size partial_size
    build_image "$staged" "$scratch/slots" "$slot_iso" /usr/local/share/paos/grub-slots.cfg
    sha256sum "$scratch/slots/media/boot/"{initramfs,slot-b}.cpio.gz > "$evidence/slot-payloads.txt"
    truncate -s 64M "$slot_disk"
    mkfs.ext4 -q -F "$slot_disk"
    mkdir "$control_files"
    grub-editenv "$control_files/grubenv" create
    truncate -s 64M "$control"
    mkfs.ext2 -q -F -L PAOS_BOOTCTRL -d "$control_files" "$control"
    # The IDE control disk is distinct from the guest's /dev/vda data disk.
    local -a slot_boot=(-boot order=d -cdrom "$slot_iso"
                        -drive "if=ide,index=0,format=raw,cache=none,file=$control")
    clean_boot slot-seed "$slot_disk" "${slot_boot[@]}"

    # Present the known test candidate as a read-only block device for the
    # guest to begin staging. Neither the partial filename nor the write-cut
    # marker is a boot selection request.
    candidate_size=$(stat -c '%s' "$candidate")
    cp "$candidate" "$source"
    truncate -s "$(( (candidate_size + 511) / 512 * 512 ))" "$source"
    touch "$control_files/exercise-write-cut"
    mkfs.ext2 -q -F -L PAOS_BOOTCTRL -d "$control_files" "$control"
    rm "$control_files/exercise-write-cut"
    sha256sum "$slot_disk" > "$evidence/slot-write-data-before-after.txt"
    hard_stop slot-write-cut "$slot_disk" PAOS_SLOT_WRITE_CUT_READY "${slot_boot[@]}" \
        -drive "file=$source,format=raw,if=virtio,index=1,readonly=on"
    sha256sum "$slot_disk" >> "$evidence/slot-write-data-before-after.txt"
    debugfs -R 'ls -p /' "$control" > "$evidence/slot-write-directory.txt"
    debugfs -R "dump /slot-b.cpio.gz.partial $scratch/partial" "$control"
    debugfs -R "dump /grubenv $scratch/write-cut-grubenv" "$control"
    grub-editenv "$scratch/write-cut-grubenv" list > "$evidence/slot-write-request.txt"
    partial_size=$(stat -c '%s' "$scratch/partial")
    printf '%s %s\n' "$partial_size" "$candidate_size" > "$evidence/slot-write-payload.txt"
    sha256sum "$scratch/partial" >> "$evidence/slot-write-payload.txt"
    head -c "$partial_size" "$candidate" | sha256sum >> "$evidence/slot-write-payload.txt"
    clean_boot slot-write-recovered "$slot_disk" "${slot_boot[@]}"

    # Seed a complete candidate from the host for the existing trial fixtures.
    cp "$candidate" "$control_files/slot-b.cpio.gz"
    grub-editenv "$control_files/grubenv" set paos_trial=B
    mkfs.ext2 -q -F -L PAOS_BOOTCTRL -d "$control_files" "$control"
    grub-editenv "$control_files/grubenv" list > "$evidence/slot-request.txt"
    sha256sum "$slot_disk" > "$evidence/slot-data-before-after.txt"
    hard_stop slot-b "$slot_disk" PAOS_SLOT_B_FAILED "${slot_boot[@]}"
    sha256sum "$slot_disk" >> "$evidence/slot-data-before-after.txt"
    debugfs -R "dump /grubenv $scratch/after-grubenv" "$control"
    grub-editenv "$scratch/after-grubenv" list > "$evidence/slot-request-after.txt"
    clean_boot slot-recovered "$slot_disk" "${slot_boot[@]}"

    # Retry B without the injected failure, on the same PAOS data disk.
    touch "$control_files/exercise-success"
    mkfs.ext2 -q -F -L PAOS_BOOTCTRL -d "$control_files" "$control"
    clean_boot slot-confirm "$slot_disk" "${slot_boot[@]}"
    debugfs -R "dump /paos-b-active $evidence/slot-active.txt" "$control"
    debugfs -R "dump /grubenv $scratch/confirmed-grubenv" "$control"
    grub-editenv "$scratch/confirmed-grubenv" list > "$evidence/slot-confirmed-request.txt"
    sha256sum "$control" > "$evidence/slot-control-before-after.txt"
    clean_boot slot-default "$slot_disk" "${slot_boot[@]}"
    sha256sum "$control" >> "$evidence/slot-control-before-after.txt"
}

vars=$scratch/firmware-vars.fd
cp "$firmware_vars" "$vars"
uefi=(-drive "if=pflash,unit=0,format=raw,readonly=on,file=$firmware"
      -drive "if=pflash,unit=1,format=raw,file=$vars")
if [[ $arch == amd64 ]]; then
    optical=(-boot order=d -cdrom "$iso")
    clean_boot first "$bios_disk" "${optical[@]}"
    clean_boot recovery "$bios_disk" "${optical[@]}"
else
    optical=(-device virtio-scsi-pci,id=cdcontroller
             -drive "if=none,media=cdrom,format=raw,readonly=on,id=optical,file=$iso"
             -device scsi-cd,bus=cdcontroller.0,drive=optical,bootindex=0)
fi
clean_boot uefi-first "$uefi_disk" "${uefi[@]}" "${optical[@]}"
clean_boot uefi-recovery "$uefi_disk" "${uefi[@]}" "${optical[@]}"
hard_stop cut-after-commit "$cut_disk" PAOS_CUT_READY "${direct[@]}" \
    -append "$cmdline paos.phase=cut-after-commit"
clean_boot recover-after-cut "$cut_disk" "${direct[@]}" -append "$cmdline paos.phase=recover-after-cut"
hard_stop full-disk-cut "$full_disk" PAOS_FULL_DISK_CUT_READY "${direct[@]}" \
    -append "$cmdline paos.phase=full-disk-cut"
clean_boot full-disk-recovery "$full_disk" "${direct[@]}" -append "$cmdline paos.phase=full-disk-recovery"
hard_stop reserve-full-disk-cut "$reserve_disk" PAOS_EXT4_RESERVE_CUT_READY "${reserve_direct[@]}" -append "$cmdline paos.phase=reserve-full-disk-cut"
clean_boot reserve-full-disk-recovery "$reserve_disk" "${reserve_direct[@]}" -append "$cmdline paos.phase=reserve-full-disk-recovery"
if [[ $arch == amd64 ]]; then
    exercise_slots
fi
if [[ -n $probe_stage ]]; then
    hard_stop reserve-transaction-cut "$reserve_transaction_disk" \
        "PAOS_STORAGE_CRASH_CUT_READY after-reserve-release" "${probe_direct[@]}" \
        -append "$cmdline paos.phase=reserve-transaction-cut"
    clean_boot reserve-transaction-recovery "$reserve_transaction_disk" "${probe_direct[@]}" \
        -append "$cmdline paos.phase=reserve-transaction-recovery"
    hard_stop reserve-commit-cut "$reserve_commit_disk" PAOS_INVOCATION_COMMIT_DURABLE_BEFORE_REPLY \
        "${probe_direct[@]}" -append "$cmdline paos.phase=reserve-commit-cut"
    clean_boot reserve-commit-recovery "$reserve_commit_disk" "${probe_direct[@]}" \
        -append "$cmdline paos.phase=reserve-commit-recovery"
    hard_stop reserve-precommit-cut "$reserve_precommit_disk" PAOS_EXT4_PRECOMMIT_CUT_READY \
        "${probe_direct[@]}" -append "$cmdline paos.phase=reserve-precommit-cut"
    clean_boot reserve-precommit-recovery "$reserve_precommit_disk" "${probe_direct[@]}" \
        -append "$cmdline paos.phase=reserve-precommit-recovery"
    invocation_disk=$scratch/invocation-cut.ext4
    truncate -s 64M "$invocation_disk"
    mkfs.ext4 -q -F "$invocation_disk"
    hard_stop invocation-cut "$invocation_disk" PAOS_INVOCATION_COMMIT_PENDING \
        "${probe_direct[@]}" -append "$cmdline paos.phase=invocation-cut"
    clean_boot invocation-recovery "$invocation_disk" "${probe_direct[@]}" \
        -append "$cmdline paos.phase=invocation-recovery"
fi
if [[ -n $legacy_stage ]]; then
    build_image "$legacy_stage" "$scratch/legacy" "$scratch/legacy.iso"
    legacy_initramfs=$scratch/legacy/initramfs.cpio.gz
    migration_disk=$scratch/migration.ext4
    truncate -s 64M "$migration_disk"
    mkfs.ext4 -q -F "$migration_disk"
    sha256sum "$legacy_stage/bin/paos" "$staged/bin/paos" "$legacy_initramfs" "$initramfs" \
        > "$evidence/migration-builds.txt"
    legacy_direct=(-kernel "$kernel" -initrd "$legacy_initramfs")
    clean_boot migration-seed "$migration_disk" "${legacy_direct[@]}" -append "$cmdline paos.phase=migration-seed"
    if [[ -n $probe_stage ]]; then
        hard_stop migration-cut "$migration_disk" PAOS_MIGRATION_COMMIT_PENDING \
            "${probe_direct[@]}" -append "$cmdline paos.phase=migration-cut"
        clean_boot migration-unchanged "$migration_disk" "${probe_direct[@]}" \
            -append "$cmdline paos.phase=migration-unchanged"
    fi
    clean_boot migration-upgrade "$migration_disk" "${direct[@]}" -append "$cmdline paos.phase=migration-upgrade"
    clean_boot migration-return "$migration_disk" "${legacy_direct[@]}" -append "$cmdline paos.phase=migration-return"
    clean_boot migration-recover "$migration_disk" "${direct[@]}" -append "$cmdline paos.phase=migration-recover"
fi
