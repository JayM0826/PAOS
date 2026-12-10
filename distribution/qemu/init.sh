#!/bin/sh
set -eu
umask 077
PATH=/bin
export PATH

# PID 1 mounts guest filesystems. Every PAOS command runs as the same ordinary
# guest account used for the existing local mock.
mount_guest() {
    busybox mount -t proc proc /proc
    busybox mount -t devtmpfs devtmpfs /dev
    exec </dev/console >/dev/console 2>&1
    while IFS= read -r module; do
        busybox insmod "$module"
    done < /modules/order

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

on_exit() {
    rc=$?
    if [ "$rc" -ne 0 ]; then
        printf 'PAOS_FAIL %s exit=%s\n' "${phase:-setup}" "$rc"
    fi
    busybox poweroff -f
}
trap on_exit EXIT

mount_guest
read -r boot_id < /proc/sys/kernel/random/boot_id
printf 'PAOS_BOOT_ID %s\n' "$boot_id"
read -r cmdline < /proc/cmdline
phase=${cmdline##* paos.phase=}
db=/state/paos/pilot.db
socket=/state/paos/paos.sock

case $phase in
    first)
        busybox mkdir /state/paos
        busybox chown 65534:65534 /state/paos
        as_user paos "$db" init
        as_user paos-locald prepare "$db" run:boot
        as_user paos "$db" grant grant:boot 600 1
        ;;
    recovery)
        status=$(as_user paos "$db" status)
        emit before "$status"
        ;;
    *) exit 1 ;;
esac

/bin/setpriv --reuid=65534 --regid=65534 --clear-groups --no-new-privs \
    /bin/paos-locald serve "$db" "$socket" &
daemon=$!
tries=0
while [ ! -S "$socket" ] && [ "$tries" -lt 50 ]; do
    kill -0 "$daemon"
    busybox sleep 0.1
    tries=$((tries + 1))
done
test -S "$socket"

receipt=$(call)
emit receipt "$receipt"
if [ "$phase" = recovery ]; then
    as_user paos "$db" revoke grant:boot
    denial_status=0
    denial=$(call 2>&1) || denial_status=$?
    test "$denial_status" -eq 1
    emit denial "$denial"
    audit=$(as_user paos "$db" audit 0 20)
    emit audit "$audit"
fi
status=$(as_user paos "$db" status)
emit after "$status"

kill -TERM "$daemon"
wait "$daemon"
test ! -e "$socket"
busybox sync
busybox umount /state
printf 'PAOS_PASS %s\n' "$phase"
