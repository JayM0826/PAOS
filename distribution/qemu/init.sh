#!/bin/sh
set -eu
umask 077
PATH=/bin
export PATH

# PID 1 mounts guest filesystems. PAOS runs under ordinary guest UIDs.
mount_system() {
    busybox mount -t proc proc /proc
    busybox mount -t sysfs sysfs /sys
    busybox mount -t devtmpfs devtmpfs /dev
    exec </dev/console >/dev/console 2>&1
}

load_storage_modules() {
    while IFS= read -r module; do
        busybox insmod "$module"
    done < /modules/order
}

mount_state() {
    tries=0
    while [ ! -b /dev/vda ] && [ "$tries" -lt 50 ]; do
        busybox sleep 0.1
        tries=$((tries + 1))
    done
    busybox mount -t ext4 /dev/vda /state
}

as_user() {
    # The absolute path selects util-linux over BusyBox ash's built-in applet.
    /bin/setpriv --reuid=65534 --regid=65534 --clear-groups --no-new-privs "$@"
}

emit() {
    printf 'PAOS_JSON %s %s\n' "$1" "$(printf '%s' "$2" | busybox tr -d '\n')"
}

call() {
    as_user paos-locald call "$socket" grant:boot run:boot inv:boot key:boot
}

start_daemon() {
    /bin/setpriv --reuid=65534 --regid=65534 --clear-groups --no-new-privs \
        /bin/busybox env SQLITE_TMPDIR=/state/paos \
        /bin/paos-locald serve "$db" "$socket" &
    daemon=$!
    tries=0
    while [ ! -S "$socket" ] && [ "$tries" -lt 50 ]; do
        kill -0 "$daemon"
        busybox sleep 0.1
        tries=$((tries + 1))
    done
    test -S "$socket"
}

stop_daemon() {
    kill -TERM "$daemon"
    wait "$daemon"
    test ! -e "$socket"
}

free_state_kib() {
    busybox df -k /state | busybox awk 'END { print $4 }'
}

emit_command() (
    label=$1
    shift
    payload=$("$@")
    emit "$label" "$payload"
)

call_capacity() {
    as_user paos-locald call "$socket" grant:capacity run:capacity inv:capacity key:capacity
}

storage_cli() {
    as_user busybox env SQLITE_TMPDIR=/state/paos /bin/paos "$@"
}

exercise_full_storage() {
    filler=/state/paos/lab-owned-filler
    if [ "$phase" = full-disk-cut ]; then
        busybox mkdir /state/paos
        busybox chown 65534:65534 /state/paos
        as_user paos "$db" init
        as_user paos-locald prepare "$db" run:capacity
        as_user paos "$db" grant grant:boot 600 1
        as_user paos "$db" grant grant:capacity 600 1
        # The short-lived CLI closes its SQLite connection and checkpoints the
        # seed receipt before the daemon opens a new WAL for the fixture.
        emit_command prior_receipt as_user paos "$db" invoke grant:boot inv:boot
        start_daemon
        if [ -s "$db-wal" ]; then
            printf 'Capacity fixture expected an empty WAL before the fill\n'
            busybox ls -l "$db-wal"
            exit 1
        fi
        emit_command before as_user paos "$db" status
        emit_command audit as_user paos "$db" audit 0 20
        test ! -e "$filler"
        # The small ext4 volume uses 1 KiB blocks. Using the same write size
        # avoids stopping with a few allocatable blocks under a 4 KiB write.
        if fill=$(as_user busybox dd if=/dev/zero of="$filler" bs=1024 2>&1); then
            exit 1
        fi
        printf '%s\n' "$fill"
        printf '%s\n' "$fill" | busybox grep -Fq 'No space left on device'
        busybox sync
        available=$(free_state_kib)
        emit available_kib "$available"
        test "$available" -le 3
        result=0
        denial=$(call_capacity 2>&1) || result=$?
        test "$result" -eq 1
        emit denial "$denial"
        emit_command after as_user paos "$db" status
        emit_command queued as_user paos "$db" run-status run:capacity
        printf 'PAOS_FULL_DISK_CUT_READY\n'
        busybox sleep 130
        exit 1
    fi

    test -s "$filler"
    emit_command reboot_kib free_state_kib
    # Reclaim only the file created by this fixture.
    as_user busybox rm "$filler"
    emit_command available_kib free_state_kib
    socket=/state/paos/paos-full-disk-recovery.sock
    start_daemon
    emit_command before as_user paos "$db" status
    emit_command audit as_user paos "$db" audit 0 20
    emit_command queued as_user paos "$db" run-status run:capacity
    emit_command prior_receipt as_user paos "$db" invoke grant:boot inv:boot
    emit_command receipt call_capacity
    emit_command replay call_capacity
    emit_command after as_user paos "$db" status
    emit_command final_audit as_user paos "$db" audit 0 20
    stop_daemon
}

exercise_reserved_full_storage() {
    filler=/state/paos/lab-owned-filler
    if [ "$phase" = reserve-full-disk-cut ]; then
        busybox mkdir /state/paos
        busybox chown 65534:65534 /state/paos
        busybox chmod 0700 /state/paos
        storage_cli "$db" init
        as_user paos-locald prepare "$db" run:capacity
        storage_cli "$db" grant grant:boot 600 1
        storage_cli "$db" grant grant:capacity 600 1
        emit_command prior_receipt storage_cli "$db" invoke grant:boot inv:boot
        # Make the normal daemon call hit deterministic ENOSPC after admission
        # intent is durable, while keeping enough space for that intent itself.
        ext4_transaction_probe install-trigger
        emit_command enabled_storage storage_cli "$db" storage-init 65536
        emit_command initial_storage storage_cli "$db" storage-status
        start_daemon
        if [ -s "$db-wal" ]; then
            printf 'Reserve fixture expected an empty WAL before the fill\n'
            busybox ls -l "$db-wal"
            exit 1
        fi
        emit_command before storage_cli "$db" status
        emit_command audit storage_cli "$db" audit 0 20
        test ! -e "$filler"
        # Leave enough free ext4 blocks for the FULL-synced admission intent.
        # The protected application transaction must then reach real ENOSPC,
        # release the reserve, and persist the degraded state.
        available=$(free_state_kib)
        fill_kib=$((available - 128))
        test "$fill_kib" -gt 0
        if fill=$(as_user busybox dd if=/dev/zero of="$filler" bs=1024 count="$fill_kib" 2>&1); then
            :
        else
            printf '%s\n' "$fill"
            exit 1
        fi
        busybox sync
        available=$(free_state_kib)
        emit available_kib "$available"
        test "$available" -ge 64
        test "$available" -le 160
        result=0
        denial=$(call_capacity 2>&1) || result=$?
        test "$result" -eq 1
        emit denial "$denial"
        emit_command after storage_cli "$db" status
        emit_command degraded_storage storage_cli "$db" storage-status
        emit_command degraded_audit storage_cli "$db" audit 0 20
        emit_command queued storage_cli "$db" run-status run:capacity
        busybox sync
        printf 'PAOS_EXT4_RESERVE_CUT_READY\n'
        busybox sleep 130
        exit 1
    fi

    test -s "$filler"
    emit_command reboot_kib free_state_kib
    as_user busybox rm "$filler"
    emit_command available_kib free_state_kib
    emit_command before storage_cli "$db" status
    emit_command storage_before storage_cli "$db" storage-status
    emit_command audit storage_cli "$db" audit 0 20
    emit_command queued storage_cli "$db" run-status run:capacity
    emit_command recovery_receipt storage_cli "$db" storage-recover recovery:qemu-ext4-full 65536
    emit_command after_recovery storage_cli "$db" status
    emit_command storage_ready storage_cli "$db" storage-status
    emit_command recovered_audit storage_cli "$db" audit 0 20
    ext4_transaction_probe remove-trigger
    socket=/state/paos/paos-ext4-reserve-recovery.sock
    start_daemon
    emit_command prior_receipt storage_cli "$db" invoke grant:boot inv:boot
    emit_command receipt call_capacity
    emit_command replay call_capacity
    emit_command after storage_cli "$db" status
    emit_command final_audit storage_cli "$db" audit 0 20
    stop_daemon
}

ext4_transaction_probe() {
    mode=$1
    shift
    as_user busybox env SQLITE_TMPDIR=/state/paos PAOS_QEMU_EXT4_TRANSACTION_DB="$db" \
        PAOS_QEMU_EXT4_TRANSACTION_MODE="$mode" "$@" \
        /bin/paos-migration-probe --ignored --exact \
        capacity_tests::qemu_ext4_reserve_transaction_cut --nocapture
}

exercise_ext4_transaction_cut() {
    filler=/state/paos/lab-owned-filler
    if [ "$phase" = reserve-transaction-cut ]; then
        busybox mkdir /state/paos
        busybox chown 65534:65534 /state/paos
        busybox chmod 0700 /state/paos
        ext4_transaction_probe seed
        emit_command initial_storage storage_cli "$db" storage-status
        emit_command before storage_cli "$db" status
        emit_command audit storage_cli "$db" audit 0 20
        emit_command queued storage_cli "$db" run-status run:capacity

        available=$(free_state_kib)
        fill_kib=$((available - 4096))
        test "$fill_kib" -gt 0
        if fill=$(as_user busybox dd if=/dev/zero of="$filler" bs=1024 count="$fill_kib" 2>&1); then
            printf '%s\n' "$fill"
        else
            printf '%s\n' "$fill"
            exit 1
        fi
        busybox sync
        available=$(free_state_kib)
        emit available_kib "$available"
        test "$available" -gt 1024
        test "$available" -le 8192

        as_user busybox env SQLITE_TMPDIR=/state/paos PAOS_QEMU_EXT4_TRANSACTION_DB="$db" \
            PAOS_QEMU_EXT4_TRANSACTION_MODE=invoke \
            PAOS_STORAGE_CRASH_AT=after-reserve-release PAOS_STORAGE_CRASH_HOLD=1 \
            /bin/paos-migration-probe --ignored --exact \
            capacity_tests::qemu_ext4_reserve_transaction_cut --nocapture
        printf 'reserve-transaction probe returned without the requested power cut\n'
        exit 1
    fi

    test -s "$filler"
    emit_command reboot_kib free_state_kib
    as_user busybox rm "$filler"
    busybox sync
    emit_command available_kib free_state_kib
    ext4_transaction_probe recover
}

ext4_commit_probe() {
    mode=$1
    if [ "$mode" = invoke ]; then
        as_user busybox env SQLITE_TMPDIR=/state/paos PAOS_QEMU_EXT4_COMMIT_DB="$db" \
            PAOS_QEMU_EXT4_COMMIT_MODE="$mode" PAOS_QEMU_EXT4_COMMIT_CUT=1 \
            /bin/paos-migration-probe --ignored --exact \
            capacity_tests::qemu_ext4_reserve_commit_cut --nocapture
    else
        as_user busybox env SQLITE_TMPDIR=/state/paos PAOS_QEMU_EXT4_COMMIT_DB="$db" \
            PAOS_QEMU_EXT4_COMMIT_MODE="$mode" /bin/paos-migration-probe --ignored --exact \
            capacity_tests::qemu_ext4_reserve_commit_cut --nocapture
    fi
}

exercise_ext4_commit_cut() {
    filler=/state/paos/lab-owned-filler
    protected=/state/paos/lab-protected-sentinel
    if [ "$phase" = reserve-commit-cut ]; then
        busybox mkdir /state/paos
        busybox chown 65534:65534 /state/paos
        busybox chmod 0700 /state/paos
        ext4_commit_probe seed

        printf 'paos-fixture-protected-v1\n' > "$protected"
        busybox chown 65534:65534 "$protected"
        busybox chmod 0600 "$protected"
        busybox sync

        available=$(free_state_kib)
        fill_kib=$((available - 4096))
        test "$fill_kib" -gt 0
        as_user busybox dd if=/dev/zero of="$filler" bs=1024 count="$fill_kib"
        busybox sync
        available=$(free_state_kib)
        emit available_kib "$available"
        test "$available" -gt 1024
        test "$available" -le 8192

        ext4_commit_probe invoke
        printf 'near-full ext4 invocation returned without the requested power cut\n'
        exit 1
    fi

    test -s "$filler"
    test -f "$protected"
    test "$(busybox cat "$protected")" = paos-fixture-protected-v1
    test "$(busybox stat -c %a "$protected")" = 600
    reboot=$(free_state_kib)
    emit reboot_kib "$reboot"
    # ext4 journal replay may free a small amount of pending metadata after boot.
    test "$reboot" -le 256
    as_user busybox rm "$filler"
    busybox sync
    reclaimed=$(free_state_kib)
    emit reclaimed_kib "$reclaimed"
    test "$reclaimed" -gt 8192
    fill_kib=$((reclaimed - 4096))
    test "$fill_kib" -gt 0
    as_user busybox dd if=/dev/zero of="$filler" bs=1024 count="$fill_kib"
    busybox sync
    available=$(free_state_kib)
    emit available_kib "$available"
    test "$available" -gt 1024
    test "$available" -le 8192
    ext4_commit_probe recover
    test -f "$protected"
    test "$(busybox cat "$protected")" = paos-fixture-protected-v1
    test "$(busybox stat -c %a "$protected")" = 600
    printf 'PAOS_PROTECTED_FIXTURE_FILE_PRESERVED\n'
}

ext4_precommit_probe() {
    mode=$1
    as_user busybox env SQLITE_TMPDIR=/state/paos PAOS_QEMU_EXT4_PRECOMMIT_DB="$db" \
        PAOS_QEMU_EXT4_PRECOMMIT_MODE="$mode" /bin/paos-migration-probe --ignored --exact \
        capacity_tests::qemu_ext4_reserve_precommit_cut --nocapture
}

exercise_ext4_precommit_cut() {
    filler=/state/paos/lab-owned-filler
    protected=/state/paos/lab-protected-sentinel
    if [ "$phase" = reserve-precommit-cut ]; then
        busybox mkdir /state/paos
        busybox chown 65534:65534 /state/paos
        busybox chmod 0700 /state/paos
        ext4_precommit_probe seed

        printf 'paos-fixture-protected-v1\n' > "$protected"
        busybox chown 65534:65534 "$protected"
        busybox chmod 0600 "$protected"
        busybox sync

        available=$(free_state_kib)
        fill_kib=$((available - 4096))
        test "$fill_kib" -gt 0
        as_user busybox dd if=/dev/zero of="$filler" bs=1024 count="$fill_kib"
        busybox sync
        available=$(free_state_kib)
        emit available_kib "$available"
        test "$available" -gt 1024
        test "$available" -le 8192

        ext4_precommit_probe invoke
        printf 'near-full ext4 pre-commit invocation returned without the requested power cut\n'
        exit 1
    fi

    test -s "$filler"
    test -f "$protected"
    test "$(busybox cat "$protected")" = paos-fixture-protected-v1
    test "$(busybox stat -c %a "$protected")" = 600
    reboot=$(free_state_kib)
    emit reboot_kib "$reboot"
    test "$reboot" -le 256
    as_user busybox rm "$filler"
    busybox sync
    reclaimed=$(free_state_kib)
    emit reclaimed_kib "$reclaimed"
    test "$reclaimed" -gt 8192
    fill_kib=$((reclaimed - 4096))
    test "$fill_kib" -gt 0
    as_user busybox dd if=/dev/zero of="$filler" bs=1024 count="$fill_kib"
    busybox sync
    available=$(free_state_kib)
    emit available_kib "$available"
    test "$available" -gt 1024
    test "$available" -le 8192
    ext4_precommit_probe recover
    test -f "$protected"
    test "$(busybox cat "$protected")" = paos-fixture-protected-v1
    test "$(busybox stat -c %a "$protected")" = 600
    printf 'PAOS_PROTECTED_FIXTURE_FILE_PRESERVED\n'
}

invocation_probe() {
    as_user busybox env PAOS_QEMU_INVOCATION_DB="$db" PAOS_QEMU_INVOCATION_MODE="$1" \
        /bin/paos-migration-probe --ignored --exact capacity_tests::qemu_invocation_commit --nocapture
}

call_interrupted() {
    as_user paos-locald call "$socket" grant:cut run:cut req:cut key:cut
}

exercise_invocation_cut() {
    if [ "$phase" = invocation-cut ]; then
        busybox mkdir /state/paos
        busybox chown 65534:65534 /state/paos
        as_user paos "$db" init
        as_user paos "$db" grant grant:boot 600 1
        as_user paos "$db" grant grant:cut 600 1
        as_user paos-locald prepare "$db" run:cut
        emit_command prior_receipt as_user paos "$db" invoke grant:boot inv:boot
        invocation_probe hold-commit &
        writer=$!
        tries=0
        while [ ! -f /state/paos/pilot.commit-ready ] && [ "$tries" -lt 100 ]; do
            kill -0 "$writer"
            busybox sleep 0.1
            tries=$((tries + 1))
        done
        test -f /state/paos/pilot.commit-ready
        kill -0 "$writer"
        wal_bytes=$(busybox stat -c %s "$db-wal")
        test "$wal_bytes" -gt 32
        # The Rust test harness leaves its test-name prompt on an open line.
        printf '\n'
        emit wal_bytes "$wal_bytes"
        emit_command before as_user paos "$db" status
        emit_command audit as_user paos "$db" audit 0 20
        emit_command queued as_user paos "$db" run-status run:cut
        busybox sync
        printf 'PAOS_INVOCATION_COMMIT_PENDING\n'
        busybox sleep 130
        exit 1
    fi

    test -f /state/paos/pilot.commit-ready
    emit_command before as_user paos "$db" status
    emit_command audit as_user paos "$db" audit 0 20
    emit_command queued as_user paos "$db" run-status run:cut
    invocation_probe verify-rollback
    emit_command prior_receipt as_user paos "$db" invoke grant:boot inv:boot
    start_daemon
    emit_command receipt call_interrupted
    emit_command replay call_interrupted
    emit_command after as_user paos "$db" status
    emit_command final_audit as_user paos "$db" audit 0 20
    stop_daemon
}

mount_boot_control() {
    tries=0
    while [ ! -b /dev/sda ] && [ "$tries" -lt 50 ]; do
        busybox sleep 0.1
        tries=$((tries + 1))
    done
    busybox mkdir /boot-control
    busybox mount -t ext4 /dev/sda /boot-control
}

confirm_slot() {
    # Only the disposable fixture uses this control disk. Flush a temporary
    # marker before making it visible under the name GRUB reads.
    mount_boot_control
    test -f /boot-control/exercise-success
    test ! -e /boot-control/paos-b-active
    printf 'B\n' > /boot-control/.paos-b-active.tmp
    busybox sync
    busybox mv /boot-control/.paos-b-active.tmp /boot-control/paos-b-active
    busybox sync
    busybox umount /boot-control
    printf 'PAOS_SLOT_CONFIRMED B\n'
}

on_exit() {
    rc=$?
    if [ "$rc" -ne 0 ]; then
        printf 'PAOS_FAIL %s exit=%s\n' "${phase:-setup}" "$rc"
    fi
    busybox poweroff -f
}
trap on_exit EXIT

mount_system
read -r boot_id < /proc/sys/kernel/random/boot_id
printf 'PAOS_BOOT_ID %s\n' "$boot_id"
arch=$(busybox uname -m)
printf 'PAOS_ARCH %s\n' "$arch"
printf 'PAOS_KERNEL %s\n' "$(busybox uname -r)"
target_hash=$(busybox sha256sum /paos-target.json)
printf 'PAOS_TARGET_SHA256 %s\n' "${target_hash%% *}"
if [ -d /sys/firmware/efi ]; then
    printf 'PAOS_FIRMWARE efi\n'
elif [ "$arch" = x86_64 ]; then
    printf 'PAOS_FIRMWARE pc\n'
else
    printf 'PAOS_FIRMWARE none\n'
fi
read -r cmdline < /proc/cmdline
phase=${cmdline##* paos.phase=}
if [ "$phase" = slot-b ]; then
    # Inject the failure before the slot mounts or writes any PAOS state.
    test -f /paos-slot-b
    printf 'PAOS_SLOT_B_FAILED\n'
    busybox sleep 130
    exit 1
fi
load_storage_modules
if [ "$phase" = slot-write-cut ]; then
    test ! -e /paos-slot-b
    mount_boot_control
    test -b /dev/vdb
    test ! -e /boot-control/slot-b.cpio.gz
    test ! -e /boot-control/slot-b.cpio.gz.partial
    busybox rm /boot-control/exercise-write-cut
    busybox dd if=/dev/vdb of=/boot-control/slot-b.cpio.gz.partial bs=65536 count=16
    busybox sync
    printf 'PAOS_SLOT_WRITE_CUT_READY\n'
    # Stop the VM before publication and while the boot-control disk is mounted.
    busybox sleep 130
    exit 1
fi
mount_state
if [ "$phase" = accounts ]; then
    . /accounts.sh
    busybox sync
    busybox umount /state
    printf 'PAOS_PASS accounts\n'
    exit 0
fi
db=/state/paos/pilot.db
socket=/state/paos/paos.sock

case $phase in
    full-disk-cut|full-disk-recovery)
        exercise_full_storage
        busybox sync
        busybox umount /state
        printf 'PAOS_PASS %s\n' "$phase"
        exit 0
        ;;
    reserve-full-disk-cut|reserve-full-disk-recovery)
        exercise_reserved_full_storage
        busybox sync
        busybox umount /state
        printf 'PAOS_PASS %s\n' "$phase"
        exit 0
        ;;
    reserve-transaction-cut|reserve-transaction-recovery)
        exercise_ext4_transaction_cut
        busybox sync
        busybox umount /state
        printf 'PAOS_PASS %s\n' "$phase"
        exit 0
        ;;
    reserve-commit-cut|reserve-commit-recovery)
        exercise_ext4_commit_cut
        busybox sync
        busybox umount /state
        printf 'PAOS_PASS %s\n' "$phase"
        exit 0
        ;;
    reserve-precommit-cut|reserve-precommit-recovery)
        exercise_ext4_precommit_cut
        busybox sync
        busybox umount /state
        printf 'PAOS_PASS %s\n' "$phase"
        exit 0
        ;;
    invocation-cut|invocation-recovery)
        exercise_invocation_cut
        busybox sync
        busybox umount /state
        printf 'PAOS_PASS %s\n' "$phase"
        exit 0
        ;;
    migration-*)
        . /database-upgrade.sh
        run_database_upgrade
        busybox sync
        busybox umount /state
        printf 'PAOS_PASS %s\n' "$phase"
        exit 0
        ;;
esac

if [ "$phase" = auto ]; then
    if [ -f "$db" ]; then
        phase=recovery
    else
        phase=first
    fi
fi
if [ "$phase" = slot-a ]; then
    test ! -e /paos-slot-b
    if [ -f "$db" ]; then
        phase=slot-recovered
    else
        phase=slot-seed
    fi
fi

case $phase in
    first|cut-after-commit|slot-seed|console-first)
        busybox mkdir /state/paos
        busybox chown 65534:65534 /state/paos
        as_user paos "$db" init
        as_user paos-locald prepare "$db" run:boot
        as_user paos "$db" grant grant:boot 600 1
        ;;
    console-resume) test -s "$db" ;;
    recovery|recover-after-cut|slot-write-recovered|slot-recovered|slot-confirm|slot-default)
        status=$(as_user paos "$db" status)
        emit before "$status"
        ;;
    *) exit 1 ;;
esac
if [ "$phase" = recover-after-cut ]; then
    # The abrupt stop can leave the original socket pathname on disk. The
    # daemon deliberately refuses to unlink it; use a new socket for this boot.
    socket=/state/paos/paos-recovery.sock
fi

start_daemon

case $phase in
    console-first|console-resume)
        busybox stty raw -echo -icrnl -inlcr -igncr opost onlcr
        case " $cmdline " in
            *" paos.framing=cr "*) as_user /bin/sh /console.sh cr "$phase" ;;
            *) as_user /bin/sh /console.sh lf "$phase" ;;
        esac
        ;;
    first|recovery|cut-after-commit|recover-after-cut|slot-seed)
        receipt=$(call)
        emit receipt "$receipt"
        ;;
esac
case $phase in
    recovery|recover-after-cut|slot-seed)
        as_user paos "$db" revoke grant:boot
        ;;
esac
case $phase in
    recovery|recover-after-cut|slot-seed|slot-write-recovered|slot-recovered|slot-confirm|slot-default)
        denial_status=0
        denial=$(call 2>&1) || denial_status=$?
        test "$denial_status" -eq 1
        emit denial "$denial"
        audit=$(as_user paos "$db" audit 0 20)
        emit audit "$audit"
        ;;
esac
case $phase in
    slot-seed|slot-write-recovered|slot-recovered|slot-confirm|slot-default)
        run=$(as_user paos "$db" run-status run:boot)
        emit run "$run"
        ;;
esac
status=$(as_user paos "$db" status)
emit after "$status"

if [ "$phase" = cut-after-commit ]; then
    kill -0 "$daemon"
    test -s "$db-wal"
    printf 'PAOS_CUT_READY\n'
    # No daemon stop, sync or unmount before the host kills this guest.
    busybox sleep 130
    exit 1
fi

stop_daemon
busybox sync
busybox umount /state
if [ "$phase" = slot-confirm ]; then
    test -f /paos-slot-b
    printf '%s\n' "$denial" | busybox grep -Eq '"code"[[:space:]]*:[[:space:]]*"REVOKED"'
    printf '%s\n' "$run" | busybox grep -Eq '"invocation_status"[[:space:]]*:[[:space:]]*"succeeded"'
    printf '%s\n' "$status" | busybox grep -Eq '"consumed_calls"[[:space:]]*:[[:space:]]*1[[:space:]]*[,}]'
    confirm_slot
fi
if [ "$phase" = slot-default ]; then
    test -f /paos-slot-b
fi
printf 'PAOS_PASS %s\n' "$phase"
