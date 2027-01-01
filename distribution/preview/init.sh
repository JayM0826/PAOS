# RAM boots never load storage drivers. / 内存启动不加载存储驱动。
eligible() {
    # The last bitmap word is bits 0–63 on x86-64. Check letters, Space,
    # Enter and number keys 1–8. The app verifies the evdev node again.
    # x86-64 末字为低 64 位，检查字母、空格、回车及 1–8，再由应用复核设备。
    [ -r "$1/device/id/bustype" ] && [ -r "$1/device/capabilities/key" ] || return 1
    read -r bus < "$1/device/id/bustype" && [ "$bus" = 0003 ] || return 1
    read -r mask < "$1/device/capabilities/key" || return 1
    mask=${mask##* }
    case "$mask" in ''|*[!0-9a-f]*) return 1 ;; esac
    [ "${#mask}" -le 16 ] || return 1
    keys=$((0x207f07fd3ff03fc))
    [ "$((0x$mask & keys))" = "$keys" ]
}

keyboard() {
    export PAOS_KEYBOARD=0
    for delay in 1 1 1 1 1; do
        /busybox sleep "$delay"
        key=
        count=0
        for event in /sys/class/input/event[0-9]*; do
            [ -d "$event" ] || continue
            count=$((count + 1))
            [ "$count" -le 64 ] || return 0
            eligible "$event" || continue
            [ -z "$key" ] || return 0
            key=/dev/input/${event##*/}
        done
        if [ -n "$key" ] && [ -c "$key" ]; then
            private_file 0400 "$key"
            export PAOS_KEY_DEVICE="$key"
            export PAOS_KEYBOARD=1
            return 0
        fi
    done
    return 0
}

if [ "$preview" = port ]; then
    set -- /sys/class/virtio-ports/vport*
    [ "$#" = 1 ] && [ "$(/busybox cat "$1/name")" = org.paos.preview ] || fail app-port
    port=/dev/${1##*/}
    wait_device -c "$port"
    private_file 0600 "$port"
else
    [ "$preview" = ram ] || [ "$preview" = disk ] || fail preview
    wait_device -c /dev/fb0
    private_file 0600 /dev/fb0
    keyboard
    [ "$PAOS_KEYBOARD" = 1 ] || fail keyboard
fi

if [ "$preview" = ram ]; then
    /busybox mount -t tmpfs -o size=256m,nr_inodes=8192,mode=0755,nodev,nosuid,noexec tmpfs /persist || fail ram
    /busybox mkdir -m 0700 /persist/apps &&
        /busybox chown 1101:1101 /persist/apps || fail app-root
else
    wait_device -b /dev/vda
    set -- /sys/block/vd*
    [ "$#" = 1 ] && [ "$1" = /sys/block/vda ] &&
        [ "$(/busybox cat /sys/block/vda/serial)" = paos-dp420 ] &&
        [ "$(/busybox cat /sys/block/vda/size)" = 524288 ] &&
        [ "$(/busybox cat /sys/block/vda/ro)" = 0 ] &&
        [ "$(/usr/sbin/blkid -p -s TYPE -o value /dev/vda)" = ext4 ] &&
        [ "$(/usr/sbin/blkid -p -s LABEL -o value /dev/vda)" = PAOS420 ] || fail app-volume
    check_apps() {
        [ ! -L /persist/.paos420 ] && [ -f /persist/.paos420 ] &&
            [ "$(/busybox stat -c '%u:%g:%a:%s' /persist/.paos420)" = 0:0:600:8 ] &&
            [ "$(/busybox cat /persist/.paos420)" = PAOS420 ] &&
            [ ! -L /persist/apps ] && [ -d /persist/apps ] &&
            [ "$(/busybox stat -c '%u:%g:%a' /persist/apps)" = 1101:1101:700 ] || fail app-root
    }
    /busybox mount -t ext4 -o ro,noload,nodev,nosuid,noexec /dev/vda /persist || fail probe
    check_apps
    /busybox umount /persist || fail probe
    /busybox mount -t ext4 -o rw,nodev,nosuid,noexec,noatime /dev/vda /persist || fail mount
    check_apps
fi
cd / || fail root
if [ "$preview" = port ]; then
    echo 'PAOS Full Developer Preview'
    set -- distribution.preview.service "$port"
    label=preview
else
    export PAOS_STORAGE="$preview"
    echo "PAOS INIT native $preview"
    set -- distribution.preview.native "$preview"
    label=native
fi
/usr/bin/setpriv --reuid=1101 --regid=1101 --clear-groups --bounding-set=-all \
    --no-new-privs /usr/bin/python3 -EsBu -m "$@"
status=$?
if [ "$preview" != ram ]; then /busybox sync; fi
/busybox umount /persist || fail unmount
echo "PAOS EXIT $label $status"
shutdown
