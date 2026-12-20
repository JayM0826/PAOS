#!/busybox sh
# Disposable UEFI lab, credentials injected after boot / 仅用于 UEFI 仿真，启动时注入临时凭据。
set -u
[ "$$" = 1 ] || exit 1
umask 077
ulimit -c 0
export PATH=/bin:/usr/bin HOME=/state

shutdown() {
    /busybox poweroff -f
    while :; do /busybox sleep 60; done
}

fail() {
    echo "FABRIC FAIL $1" >&2
    shutdown
}

/busybox mount -t devtmpfs -o nosuid,noexec devtmpfs /dev || fail dev
exec </dev/null >/dev/ttyS0 2>&1
/busybox mount -t proc -o nosuid,nodev,noexec proc /proc || fail proc
/busybox mount -t sysfs -o nosuid,nodev,noexec sysfs /sys || fail sys
[ -d /sys/firmware/efi ] || fail firmware
/busybox mount -t tmpfs -o size=64m,nr_inodes=1024,mode=0700,uid=1101,gid=1101,nosuid,nodev,noexec tmpfs /state || fail state
while read -r module; do
    /busybox insmod "$module" || fail driver
done < /load || fail list

# A role selects hardware and a local address only. Peer authentication follows in the service.
# 角色仅选择硬件及本地地址，服务启动后另行认证对端。
fw=/sys/firmware/qemu_fw_cfg/by_name/opt/paos
for role in desktop server edge; do
    printf '%s' "$role" | /busybox cmp -s - "$fw/role/raw" && break
    role=
done
case "$role" in
    desktop) address=10.77.0.11; device=/dev/fb0 ;;
    server)  address=10.77.0.12; device= ;;
    edge)
        address=10.77.0.13
        # Console and Micro must never share a firmware output path.
        # 依照设备名绑定专用端口，固件控制台不能向 Micro 发送字节。
        device=/dev/paos-micro
        tries=0
        while [ ! -c "$device" ]; do
            for port in /sys/class/virtio-ports/vport[0-9]p1; do
                [ -f "$port/name" ] || continue
                [ "$(/busybox cat "$port/name")" = org.paos.micro ] || continue
                source=/dev/${port##*/}
                [ -c "$source" ] || continue
                /busybox ln "$source" "$device" || fail micro
            done
            [ -c "$device" ] && break
            tries=$((tries + 1))
            [ "$tries" -le 5 ] || fail micro
            /busybox sleep 1
        done
        ;;
    *) fail role ;;
esac

cd /state || fail state
for file in ca.crt peer.crt peer.key pins.json; do
    size=$(/busybox cat "$fw/$file/size") || fail enrollment
    [ "$size" -gt 0 ] && [ "$size" -le 16384 ] || fail size
    /busybox cat "$fw/$file/raw" > "$file" || fail enrollment
    [ "$(/busybox stat -c %s "$file")" = "$size" ] || fail enrollment
    /busybox chmod 0600 "$file" && /busybox chown 1101:1101 "$file" || fail permissions
done
/busybox mount -t tmpfs -o ro,mode=000,nosuid,nodev,noexec tmpfs /sys/firmware/qemu_fw_cfg || fail seal

if [ -n "$device" ]; then
    [ -c "$device" ] && /busybox chmod 0600 "$device" &&
        /busybox chown 1101:1101 "$device" || fail device
fi
/busybox ip link set lo up || fail loopback
/busybox ip addr add "$address/24" brd 10.77.0.255 dev eth0 || fail address
/busybox ip link set eth0 up || fail link
echo "PAOS INIT $role $address"

# PID 1 never reads request data. No shell fallback or retries.
# 初始进程不读取业务数据。失败即关机，不打开命令行或重新派发。
/usr/bin/setpriv --reuid=1101 --regid=1101 --clear-groups --bounding-set=-all \
    --no-new-privs /usr/bin/python3 -EsBu /fabric/runtime.py "$role"
status=$?
echo "PAOS EXIT $role $status"
[ "$status" = 0 ] || fail runtime
shutdown
