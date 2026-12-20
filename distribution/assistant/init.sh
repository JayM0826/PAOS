#!/busybox sh
# Only the private QEMU lab. Never format a device. / 仅供隔离仿真，绝不格式化设备。
set -u
[ "$$" = 1 ] || exit 1
umask 077
ulimit -c 0
export PATH=/bin:/usr/bin HOME=/state TMPDIR=/dev/shm

shutdown() {
    /busybox poweroff -f
    while :; do /busybox sleep 60; done
}

fail() {
    echo "ASSIST FAIL $1" >&2
    shutdown
}

private_file() {
    /busybox chmod "$1" "$2" && /busybox chown 1101:1101 "$2" || fail permissions
}

wait_device() {
    tries=0
    until [ "$1" "$2" ]; do
        tries=$((tries + 1))
        [ "$tries" -le 50 ] || fail device
        /busybox sleep 0.1
    done
}

keyboard() {
    tries=0
    while :; do
        key=
        for event in /sys/class/input/event[0-9]*; do
            [ -f "$event/device/id/bustype" ] || continue
            [ "$(/busybox cat "$event/device/id/bustype")" = 0003 ] || continue
            [ -z "$key" ] || fail ambiguous-keyboard
            key=/dev/input/${event##*/}
        done
        [ -n "$key" ] && [ -c "$key" ] && break
        tries=$((tries + 1))
        [ "$tries" -le 50 ] || fail keyboard
        /busybox sleep 0.1
    done
    # The reader checks evdev key capabilities before accepting input.
    # 读取端还会检查 evdev 按键能力。
    private_file 0400 "$key"
}

micro() {
    tries=0
    while :; do
        for port in /sys/class/virtio-ports/vport[0-9]p1; do
            [ -f "$port/name" ] || continue
            [ "$(/busybox cat "$port/name")" = org.paos.micro ] || continue
            source=/dev/${port##*/}
            [ -c "$source" ] || continue
            /busybox ln "$source" /dev/paos-micro || fail micro
            private_file 0600 /dev/paos-micro
            return
        done
        tries=$((tries + 1))
        [ "$tries" -le 50 ] || fail micro
        /busybox sleep 0.1
    done
}

check_volume() {
    set -- /sys/block/vd*
    [ "$#" = 1 ] && [ "$1" = /sys/block/vda ] || fail disk-count
    [ "$(/busybox cat /sys/block/vda/serial)" = paos-assist-60 ] &&
        [ "$(/busybox cat /sys/block/vda/size)" = 65536 ] &&
        [ "$(/busybox cat /sys/block/vda/ro)" = 0 ] || fail disk-identity
    fs=$(/usr/sbin/blkid -p -s TYPE -o value /dev/vda) && [ "$fs" = ext4 ] &&
        label=$(/usr/sbin/blkid -p -s LABEL -o value /dev/vda) &&
        [ "$label" = PAOSSTATE ] || fail disk-format
}

check_root() {
    marker=/persist/PAOS-ASSIST-60
    [ "$(/busybox stat -c '%u:%g:%a' /persist)" = 0:0:755 ] &&
        [ -f "$marker" ] && [ ! -L "$marker" ] &&
        [ "$(/busybox stat -c '%h:%s' "$marker")" = 1:15 ] &&
        printf 'PAOS-ASSIST-60\n' | /busybox cmp -s - "$marker" || fail disk-marker
    for item in /persist/* /persist/.[!.]* /persist/..?*; do
        [ -e "$item" ] || [ -L "$item" ] || continue
        case "$item" in
            "$marker") ;;
            /persist/lost+found) [ -d "$item" ] && [ ! -L "$item" ] || fail reused-disk ;;
            /persist/session) [ "$role" = resume ] || fail reused-disk ;;
            *) fail reused-disk ;;
        esac
    done
}

seal_session() {
    # Journal recovery is complete. Do not start the reader without kernel-enforced read-only access.
    # 日志回放结束后，内核必须强制只读才能启动恢复程序。
    /busybox mount -t ext4 -o remount,ro,nosuid,nodev,noexec,noatime /dev/vda /persist || fail remount
    /busybox awk '
        $2 == "/persist" {
            count++
            opts = "," $4 ","
            valid = ($1 == "/dev/vda" && $3 == "ext4" && opts ~ /,ro,/ &&
                     opts !~ /,rw,/ && opts ~ /,nosuid,/ && opts ~ /,nodev,/ && opts ~ /,noexec,/)
        }
        END { exit !(count == 1 && valid) }
    ' /proc/mounts || fail mount-flags
}

persist() {
    wait_device -b /dev/vda
    check_volume
    # Check the marker before allowing journal replay or any writes.
    # 核对标记后才允许日志恢复或写盘。
    /busybox mount -t ext4 -o ro,noload,nosuid,nodev,noexec /dev/vda /persist || fail probe
    check_root
    /busybox umount /persist || fail probe
    check_volume
    /busybox mount -t ext4 -o rw,nosuid,nodev,noexec,noatime /dev/vda /persist || fail mount
    check_root
    if [ "$role" = desktop ]; then
        /busybox mkdir -m 0700 /persist/session &&
            /busybox chown 1101:1101 /persist/session || fail create
    else
        seal_session
    fi
    [ -d /persist/session ] && [ ! -L /persist/session ] &&
        [ "$(/busybox stat -c '%u:%g:%a' /persist/session)" = 1101:1101:700 ] || fail session
}

# PID 1 entry / 初始进程入口
/busybox mount -t devtmpfs -o nosuid,noexec devtmpfs /dev || fail dev
exec </dev/null >/dev/ttyS0 2>&1
/busybox mount -t proc -o nosuid,nodev,noexec proc /proc || fail proc
/busybox mount -t sysfs -o nosuid,nodev,noexec sysfs /sys || fail sys
[ -d /sys/firmware/efi ] || fail firmware
/busybox mount -t cgroup2 -o ro,nosuid,nodev,noexec cgroup2 /sys/fs/cgroup || fail cgroup
/busybox mkdir -p /dev/shm || fail shm
private=mode=0700,uid=1101,gid=1101,nosuid,nodev,noexec
/busybox mount -t tmpfs -o size=8m,nr_inodes=128,"$private" tmpfs /dev/shm || fail shm
/busybox mount -t tmpfs -o size=64m,nr_inodes=1024,"$private" tmpfs /state || fail state
while read -r module; do
    /busybox insmod "$module" || fail driver
done < /load || fail list

fw=/sys/firmware/qemu_fw_cfg/by_name/opt/paos
for role in desktop server edge resume; do
    printf '%s' "$role" | /busybox cmp -s - "$fw/role/raw" && break
    role=
done
case "$role" in
    desktop) address=10.77.0.11 ;;
    server)  address=10.77.0.12 ;;
    edge)    address=10.77.0.13 ;;
    resume)  address=offline ;;
    *) fail role ;;
esac
if [ -e "$fw/cut" ]; then
    [ "$role" = desktop ] && printf 1 | /busybox cmp -s - "$fw/cut/raw" || fail cut
    : > /state/cut
    private_file 0600 /state/cut
fi
for file in ca.crt peer.crt peer.key pins.json; do
    if [ "$role" = resume ] && [ "$file" != ca.crt ]; then
        [ ! -e "$fw/$file" ] || fail resume-enrollment
        continue
    fi
    size=$(/busybox cat "$fw/$file/size") || fail enrollment
    [ "$size" -gt 0 ] && [ "$size" -le 16384 ] || fail size
    /busybox cat "$fw/$file/raw" > "/state/$file" || fail enrollment
    [ "$(/busybox stat -c %s "/state/$file")" = "$size" ] || fail enrollment
    private_file 0600 "/state/$file"
done
/busybox mount -t tmpfs -o ro,mode=000,nosuid,nodev,noexec tmpfs /sys/firmware/qemu_fw_cfg || fail seal

if [ "$role" = resume ]; then
    set -- /sys/class/net/*
    [ "$#" = 1 ] && [ "$1" = /sys/class/net/lo ] || fail resume-network
else
    /busybox ip link set lo up || fail loopback
    /busybox ip addr add "$address/24" brd 10.77.0.255 dev eth0 || fail address
    /busybox ip link set eth0 up || fail link
fi
case "$role" in
    desktop|resume)
        wait_device -c /dev/fb0
        private_file 0600 /dev/fb0
        if [ "$role" = desktop ]; then keyboard; fi
        persist
        ;;
    edge) micro ;;
esac

cd / || fail directory
echo "PAOS INIT $role $address"
/usr/bin/setpriv --reuid=1101 --regid=1101 --clear-groups --bounding-set=-all \
    --no-new-privs /usr/bin/python3 -EsBu -m distribution.assistant.guest "$role"
status=$?
case "$role" in
    desktop|resume) /busybox umount /persist || fail unmount ;;
esac
echo "PAOS EXIT $role $status"
[ "$status" = 0 ] || fail runtime
shutdown
