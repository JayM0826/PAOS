#!/busybox sh
# Virtual state volume or Full RAM session. / 虚拟状态卷或 Full 内存会话。
set -u
[ "$$" = 1 ] || exit 1
durable=no
umask 077
ulimit -c 0
export PATH=/bin:/usr/bin HOME=/state TMPDIR=/dev/shm

shutdown() {
    /busybox poweroff -f
    while :; do /busybox sleep 60; done
}

fail() {
    echo "UNIFIED FAIL $1" >&2
    case "$durable" in yes|probe) shutdown ;; esac
    while :; do /busybox sleep 60; done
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

select_mode() {
    # virtio-pci is built in. No durable drivers run on the RAM path.
    # virtio-pci 编入内核，仅状态卷路径加载持久化驱动。
    blocks=0
    networks=0
    for device in /sys/bus/virtio/devices/virtio*; do
        [ -d "$device" ] || continue
        read -r id < "$device/device" || fail controller
        case "$id" in
            0x0002) blocks=$((blocks + 1)) ;;
            0x0001) networks=$((networks + 1)) ;;
        esac
    done
    if [ -f /preview.sh ]; then
        # Do not fall back to legacy disk or network profiles.
        # 开发镜像不回退至旧版磁盘或网络路径。
        [ "$role" = desktop ] && [ "$networks" = 0 ] || fail preview
        serial=
        if [ -r /sys/class/dmi/id/product_serial ]; then
            serial=$(/busybox cat /sys/class/dmi/id/product_serial) || fail serial
        fi
        case "$serial" in
            PAOS-DP420|PAOS-DP450)
                [ "$blocks" = 1 ] &&
                    [ "$(/busybox cat /sys/class/dmi/id/sys_vendor)" = QEMU ] || fail preview
                durable=yes
                preview=disk
                [ "$serial" != PAOS-DP420 ] || preview=port
                ;;
            PAOS-DP*) fail preview ;;
            *)
                [ "$blocks" = 0 ] || fail disk-count
                preview=ram
                ;;
        esac
        return 0
    fi
    # Only the resident document lab combines a local journal with the relay NIC.
    # 仅常驻文档台架允许本地日志盘与中继网卡并存。
    if [ -r /sys/class/dmi/id/product_serial ] &&
        { [ "$(/busybox cat /sys/class/dmi/id/product_serial)" = PAOS-AI-270 ] ||
          [ "$(/busybox cat /sys/class/dmi/id/product_serial)" = PAOS-AI-280 ] ||
          [ "$(/busybox cat /sys/class/dmi/id/product_serial)" = PAOS-AI-290 ]; }; then
        [ "$role" = desktop ] && [ "$blocks" = 1 ] && [ "$networks" = 1 ] &&
            [ "$(/busybox cat /sys/class/dmi/id/sys_vendor)" = QEMU ] || fail ai-profile
        durable=local
        return 0
    fi
    if [ "$blocks" = 0 ] && [ "$role" = desktop ]; then
        set -- /sys/block/vd*
        [ "$#" = 1 ] && [ ! -e "$1" ] && [ ! -L "$1" ] || fail disk-count
        # The MAC becomes visible only after loading the network driver.
        # 加载网卡驱动后才能核对 MAC 地址。
        if [ "$networks" = 1 ] && [ -r /sys/class/dmi/id/sys_vendor ] &&
            [ "$(/busybox cat /sys/class/dmi/id/sys_vendor)" = QEMU ]; then
            durable=probe
        fi
        return 0
    fi
    [ "$blocks" = 1 ] || fail disk-count
    if [ "$role" = desktop ] && [ "$networks" = 0 ]; then
        [ "$(/busybox cat /sys/class/dmi/id/sys_vendor)" = QEMU ] || fail virtual-machine
        durable=local
        return 0
    fi
    durable=yes
}

alpha_session() {
    # This isolated path never opens a state volume or configures a gateway.
    # 隔离实验路径不打开状态卷，不配置网关。
    set -- /sys/block/vd*
    [ "$#" = 1 ] && [ ! -e "$1" ] && [ ! -L "$1" ] || fail disk-count
    set -- /sys/class/net/*
    [ "$#" = 2 ] && [ -d /sys/class/net/lo ] && [ -d /sys/class/net/eth0 ] &&
        [ "$(/busybox cat /sys/class/net/eth0/device/device)" = 0x0001 ] &&
        [ "$(/busybox cat /sys/class/net/eth0/address)" = 52:54:00:08:01:71 ] || fail alpha-interface
    if [ -d /proc/sys/net/ipv6 ]; then
        echo 1 > /proc/sys/net/ipv6/conf/all/disable_ipv6 || fail alpha-ipv6
    fi
    /busybox ip link set dev lo up || fail loopback
    /busybox ip addr add 10.0.2.15/24 brd 10.0.2.255 dev eth0 || fail address
    /busybox ip link set eth0 up || fail link
    /busybox awk '
        NR == 1 { next }
        $1 == "eth0" && $2 == "0002000A" && $3 == "00000000" && $8 == "00FFFFFF" { count++; next }
        { bad = 1 }
        END { exit (bad || count != 1) }
    ' /proc/net/route || fail alpha-route

    cd / || fail directory
    echo "PAOS INIT alpha 10.0.2.15"
    /usr/bin/setpriv --reuid=1101 --regid=1101 --clear-groups --bounding-set=-all \
        --no-new-privs /usr/bin/python3 -EsBu -m distribution.unified.alpha_guest
    status=$?
    echo "PAOS EXIT alpha $status"
    [ "$status" = 0 ] || fail runtime
    shutdown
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

check_session() {
    [ -d /persist/session ] && [ ! -L /persist/session ] &&
        [ "$(/busybox stat -c '%u:%g:%a' /persist/session)" = 1101:1101:700 ] || fail session
}

check_enroll() {
    [ -d /persist/enroll ] && [ ! -L /persist/enroll ] &&
        [ "$(/busybox stat -c '%u:%g:%a' /persist/enroll)" = 0:0:700 ] || fail enrollment
    [ -d /persist/users ] && [ ! -L /persist/users ] &&
        [ "$(/busybox stat -c '%u:%g:%a' /persist/users)" = 1101:1101:700 ] || fail users
    for entry in /persist/enroll/* /persist/enroll/.[!.]* /persist/enroll/..?*; do
        [ -e "$entry" ] || [ -L "$entry" ] || continue
        case "${entry##*/}" in
            role|ca.crt|peer.crt|peer.key|pins.json|anchor.json) ;;
            *) fail enrollment-field ;;
        esac
    done
    for file in role ca.crt peer.crt peer.key pins.json anchor.json; do
        source=/persist/enroll/$file
        if [ "$file" = anchor.json ]; then
            if [ ! -e "$source" ] && [ ! -L "$source" ]; then
                [ ! -e /state/anchor.json ] || fail changed-anchor
                continue
            fi
            [ -f /persist/PAOS-RESIDENT-90 ] || fail unbound-anchor
        fi
        [ -f "$source" ] && [ ! -L "$source" ] &&
            [ "$(/busybox stat -c '%u:%g:%a:%h' "$source")" = 0:0:600:1 ] || fail enrollment
        size=$(/busybox stat -c %s "$source") || fail enrollment
        [ "$size" -gt 0 ] && [ "$size" -le 8192 ] || fail size
        if [ "$file" = role ]; then
            printf '%s\n' "$role" | /busybox cmp -s - "$source" || fail role-binding
        elif [ "$phase" = probe ]; then
            /busybox cat "$source" > "/state/$file" || fail enrollment
            private_file 0600 "/state/$file"
        else
            /busybox cmp -s "$source" "/state/$file" || fail changed-enrollment
        fi
    done
}

check_root() {
    check_enroll
    marker=/persist/PAOS-ASSIST-60
    consumed=0
    if [ -e /persist/PAOS-RESIDENT-90 ] || [ -L /persist/PAOS-RESIDENT-90 ]; then
        [ ! -e "$marker" ] && [ ! -L "$marker" ] || fail disk-marker
        marker=/persist/PAOS-RESIDENT-90
        consumed=1
        [ "$(/busybox stat -c '%u:%g:%a' "$marker")" = 0:0:644 ] || fail disk-marker
    fi
    [ "$(/busybox stat -c '%u:%g:%a' /persist)" = 0:0:755 ] &&
        [ -f "$marker" ] && [ ! -L "$marker" ] &&
        [ "$(/busybox stat -c '%u:%g:%h:%s:%a' "$marker")" = 0:0:1:15:644 ] &&
        printf 'PAOS-ASSIST-60\n' | /busybox cmp -s - "$marker" || fail disk-marker
    session=0
    binding=0
    for item in /persist/* /persist/.[!.]* /persist/..?*; do
        [ -e "$item" ] || [ -L "$item" ] || continue
        case "$item" in
            "$marker"|/persist/enroll|/persist/users) ;;
            /persist/lost+found) [ -d "$item" ] && [ ! -L "$item" ] || fail reused-disk ;;
            /persist/session) check_session; session=1 ;;
            /persist/.resident-role)
                [ -f "$item" ] && [ ! -L "$item" ] &&
                    [ "$(/busybox stat -c '%u:%g:%a:%h' "$item")" = 0:0:600:1 ] &&
                    printf '%s\n' "$role" | /busybox cmp -s - "$item" || fail role-binding
                binding=1
                ;;
            *) fail reused-disk ;;
        esac
    done
    if [ "$consumed" = 0 ] || [ "$role" = edge ]; then
        for entry in /persist/users/* /persist/users/.[!.]* /persist/users/..?*; do
            [ ! -e "$entry" ] && [ ! -L "$entry" ] || fail users
        done
    fi
    [ "$session" = "$binding" ] && [ "$session" = "$consumed" ] || fail incomplete-session
}

mount_flags() {
    /busybox awk -v mode="$1" '
        $2 == "/persist" {
            count++
            opts = "," $4 ","
            valid = ($1 == "/dev/vda" && $3 == "ext4" && opts ~ ("," mode ",") &&
                     !(opts ~ /,ro,/ && opts ~ /,rw,/) && opts ~ /,nosuid,/ && opts ~ /,nodev,/ && opts ~ /,noexec,/)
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
    mount_flags ro
    phase=probe
    check_root
    before_replay=$session
    /busybox umount /persist || fail probe
    check_volume
    /busybox mount -t ext4 -o rw,nosuid,nodev,noexec,noatime /dev/vda /persist || fail mount
    mount_flags rw
    phase=replay
    check_root
    [ "$session" = "$before_replay" ] || fail changed-session
    export RESIDENT_FRESH=0
    if [ "$session" = 0 ]; then
        export RESIDENT_FRESH=1
        # Keep the role binding outside the unprivileged session directory.
        # 角色标记由初始进程保管，放在低权限会话目录之外。
        /busybox mkdir -m 0700 /persist/session &&
            /busybox chown 1101:1101 /persist/session &&
            printf '%s\n' "$role" > /persist/.resident-role &&
            /busybox chown 0:0 /persist/PAOS-ASSIST-60 &&
            /busybox mv /persist/PAOS-ASSIST-60 /persist/PAOS-RESIDENT-90 &&
            /busybox sync || fail create
        check_root
    fi
}

# PID 1 entry / 初始进程入口
read -r role < /role || fail role
case "$role" in
    desktop) address=10.77.0.11 ;;
    edge)    address=10.77.0.13 ;;
    *) fail role ;;
esac
/busybox mount -t sysfs -o ro,nosuid,nodev,noexec sysfs /sys || fail sys
[ -d /sys/firmware/efi ] || fail firmware
select_mode
/busybox umount /sys || fail sys
if [ "$durable" = no ] && [ "${preview:-no}" != ram ]; then
    exec /standalone-init
elif [ "$durable" = local ]; then
    exec /standalone-init local-disk
fi
/busybox mount -t devtmpfs -o nosuid,noexec devtmpfs /dev || fail dev
exec </dev/null >/dev/null 2>&1
/busybox mount -t sysfs -o nosuid,nodev,noexec sysfs /sys || fail sys
# COM1 is optional. A local display must work without a serial console.
# 串口为可选输出，本机显示不依赖串口控制台。
if [ -c /dev/ttyS0 ] && [ -r /sys/class/tty/ttyS0/type ] &&
    read -r uart < /sys/class/tty/ttyS0/type && [ "$uart" != 0 ] &&
    ( : >/dev/ttyS0 ); then
    exec >/dev/ttyS0 2>&1
fi
/busybox mount -t proc -o nosuid,nodev,noexec proc /proc || fail proc
[ -d /sys/firmware/efi ] || fail firmware
/busybox mount -t cgroup2 -o ro,nosuid,nodev,noexec cgroup2 /sys/fs/cgroup || fail cgroup
/busybox mkdir -p /dev/shm || fail shm
private=mode=0700,uid=1101,gid=1101,nosuid,nodev,noexec
/busybox mount -t tmpfs -o size=8m,nr_inodes=128,"$private" tmpfs /dev/shm || fail shm
/busybox mount -t tmpfs -o size=64m,nr_inodes=1024,"$private" tmpfs /state || fail state
for list in /durable-load /load; do
    if [ "${preview:-no}" = ram ] && [ "$list" = /durable-load ]; then continue; fi
    while read -r module; do
        [ "$module" != /drivers/qemu_fw_cfg.ko ] || continue
        /busybox insmod "$module" || fail driver
    done < "$list" || fail list
done
if [ "${preview:-no}" != no ]; then
    . /preview.sh
    fail preview-return
fi
if [ "$durable" = probe ]; then
    alpha_session
    fail alpha-return
fi
persist
/busybox ip link set lo up || fail loopback
/busybox ip addr add "$address/24" brd 10.77.0.255 dev eth0 || fail address
/busybox ip link set eth0 up || fail link
case "$role" in
    desktop)
        wait_device -c /dev/fb0
        private_file 0600 /dev/fb0
        keyboard
        ;;
    edge) micro ;;
esac

cd / || fail directory
echo "PAOS INIT $role $address"
/usr/bin/setpriv --reuid=1101 --regid=1101 --clear-groups --bounding-set=-all \
    --no-new-privs /usr/bin/python3 -EsBu -m distribution.unified.guest "$role"
status=$?
/busybox umount /persist || fail unmount
echo "PAOS EXIT $role $status"
[ "$status" = 0 ] || fail runtime
shutdown
