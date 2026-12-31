# Full developer boot only, never format the supplied disk.
# 仅限开发者虚拟机启动，不格式化传入磁盘。
wait_device -b /dev/vda
set -- /sys/block/vd*
[ "$#" = 1 ] && [ "$1" = /sys/block/vda ] &&
    [ "$(/busybox cat /sys/block/vda/serial)" = paos-dp420 ] &&
    [ "$(/busybox cat /sys/block/vda/size)" = 524288 ] &&
    [ "$(/busybox cat /sys/block/vda/ro)" = 0 ] &&
    [ "$(/usr/sbin/blkid -p -s TYPE -o value /dev/vda)" = ext4 ] &&
    [ "$(/usr/sbin/blkid -p -s LABEL -o value /dev/vda)" = PAOS420 ] || fail app-volume
set -- /sys/class/virtio-ports/vport*
[ "$#" = 1 ] && [ "$(/busybox cat "$1/name")" = org.paos.preview ] || fail app-port
port=/dev/${1##*/}
wait_device -c "$port"
private_file 0600 "$port"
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
cd / || fail root
echo 'PAOS Full Developer Preview'
/usr/bin/setpriv --reuid=1101 --regid=1101 --clear-groups --bounding-set=-all \
    --no-new-privs /usr/bin/python3 -EsBu -m distribution.preview.service "$port"
status=$?
/busybox sync
/busybox umount /persist || fail unmount
echo "PAOS EXIT preview $status"
shutdown
