#!/busybox sh
# Local removable boot. No disk mounts or enrollment. Only the 270, 280 and 290 labs enable a link.
# 本地可移动启动。不挂载磁盘、不登记，仅 270、280、290 台架启用网络。
set -u
[ "$$" = 1 ] || exit 1
umask 077
ulimit -c 0
export PATH=/bin:/usr/bin HOME=/state TMPDIR=/dev/shm
unset PAOS_LOCAL_DISK PAOS_HOME PAOS_RECOVERY PAOS_METER PAOS_SHARED PAOS_SHARED_CUT PAOS_AI
local_disk=no
agent_console=no
if [ "$#" = 1 ] && [ "$1" = local-disk ]; then local_disk=yes; fi

idle() {
    while :; do /busybox sleep 60; done
}

fail() {
    echo "STANDALONE FAIL $1" >&2
    if [ -c /dev/tty1 ]; then
        echo "PAOS  /  Start stopped ($1). Use the recovery plan." > /dev/tty1
    fi
    idle
}

grant() {
    [ -c "$2" ] && [ ! -L "$2" ] &&
        /busybox chmod "$1" "$2" && /busybox chown 1101:1101 "$2" || fail permissions
}

# No mount or formatting. Only the premarked QEMU fixture is eligible.
# 不挂载、不格式化，仅接受预置标记的 QEMU 实验盘。
local_volume() {
    [ -f /standalone-init ] && [ "$(/busybox cat /role)" = desktop ] &&
        [ "$(/busybox cat /sys/class/dmi/id/sys_vendor)" = QEMU ] || fail virtual-machine
    /busybox insmod /drivers/virtio_blk.ko || fail local-driver
    tries=0
    until [ -b /dev/vda ]; do
        tries=$((tries + 1))
        [ "$tries" -le 50 ] || fail local-device
        /busybox sleep 0.1
    done
    serial=paos-local-141
    marker=PAOS-LOCAL-141
    if [ -r /sys/class/dmi/id/product_serial ]; then
        tag=$(/busybox cat /sys/class/dmi/id/product_serial) || fail local-identity
        case "$tag" in
            PAOS-METER-245)
                [ "$core_lab" = yes ] || fail local-identity
                serial=paos-meter-245
                marker=PAOS-JOURNAL-V1
                export PAOS_METER=1 ;;
            PAOS-SHARED-250|PAOS-SHARED-250-cut)
                [ "$core_lab" = yes ] || fail local-identity
                serial=paos-shared-250
                marker=PAOS-JOURNAL-V1
                export PAOS_SHARED=1
                if [ "$tag" = PAOS-SHARED-250-cut ]; then export PAOS_SHARED_CUT=1; fi ;;
            PAOS-AI-290)
                [ "$core_lab" = yes ] || fail local-identity
                serial=paos-ai-290
                marker=PAOS-JOURNAL-V1
                export PAOS_AI=290 ;;
            PAOS-AI-280)
                [ "$core_lab" = yes ] || fail local-identity
                serial=paos-ai-280
                marker=PAOS-JOURNAL-V1
                export PAOS_AI=280 ;;
            PAOS-AI-270)
                [ "$core_lab" = yes ] || fail local-identity
                serial=paos-ai-270
                marker=PAOS-JOURNAL-V1
                export PAOS_AI=270 ;;
            PAOS-AI-260)
                [ "$core_lab" = yes ] || fail local-identity
                serial=paos-ai-260
                marker=PAOS-JOURNAL-V1
                export PAOS_AI=1 ;;
            PAOS-METER-*|PAOS-SHARED-*|PAOS-AI-*) fail local-identity ;;
            PAOS-RECOVERY-seed|PAOS-RECOVERY-check|PAOS-RECOVERY-prepare|PAOS-RECOVERY-commit|PAOS-RECOVERY-execute)
                serial=paos-recover-240
                marker=PAOS-JOURNAL-V1
                export PAOS_RECOVERY="${tag#PAOS-RECOVERY-}" ;;
            PAOS-RECOVERY-*) fail local-identity ;;
        esac
    fi
    # A preformatted personal volume uses no DMI batch tag or injected app.
    # 个人卷只接受预置日志，不需要批次标记或宿主注入应用。
    if [ "$serial" = paos-local-141 ] && [ "$core_lab" = no ] &&
        [ "$(/busybox cat /sys/block/vda/serial)" = paos-home ]; then
        serial=paos-home
        marker=PAOS-JOURNAL-V1
        export PAOS_HOME=1
    fi
    if [ "$serial" = paos-local-141 ] && [ "$core_lab" = no ] &&
        [ "$(/busybox cat /sys/block/vda/serial)" = paos-agent ]; then
        serial=paos-agent
        marker=PAOS-AGENT-V1
        agent_console=yes
    fi
    set -- /sys/block/vd*
    [ "$#" = 1 ] && [ "$1" = /sys/block/vda ] && [ ! -L /dev/vda ] &&
        [ "$(/busybox cat /sys/block/vda/device/device)" = 0x0002 ] &&
        [ "$(/busybox cat /sys/block/vda/serial)" = "$serial" ] &&
        [ "$(/busybox cat /sys/block/vda/size)" = 2048 ] &&
        [ "$(/busybox cat /sys/block/vda/ro)" = 0 ] || fail local-identity
    [ "$(/busybox head -c "$((${#marker} + 1))" /dev/vda)" = "$marker" ] || fail local-marker
    mode=0600
    if [ "${PAOS_RECOVERY:-}" = check ]; then mode=0400; fi
    /busybox chmod "$mode" /dev/vda && /busybox chown 1101:1101 /dev/vda || fail local-owner
    if [ "${PAOS_HOME:-}" != 1 ] && [ "${PAOS_METER:-}" != 1 ] && [ "${PAOS_SHARED:-}" != 1 ] && [ -z "${PAOS_AI:-}" ]; then
        export PAOS_LOCAL_DISK=1
    fi
}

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
            grant 0400 "$key"
            export PAOS_KEYBOARD=1
            return 0
        fi
    done
    return 0
}

# Firmware loaded the whole initramfs. Only virtual filesystems follow.
# 固件引导链已装入完整内存文件系统，后续仅挂载虚拟文件系统。
/busybox mount -t devtmpfs -o nosuid,noexec devtmpfs /dev || fail dev
exec </dev/null >/dev/null 2>&1
/busybox mount -t proc -o ro,nosuid,nodev,noexec proc /proc || fail proc
/busybox mount -t sysfs -o ro,nosuid,nodev,noexec sysfs /sys || fail sys
# COM1 is optional. A local display must work without a serial console.
# 串口为可选输出，本机显示不依赖串口控制台。
if [ -c /dev/ttyS0 ] && [ -r /sys/class/tty/ttyS0/type ] &&
    read -r uart < /sys/class/tty/ttyS0/type && [ "$uart" != 0 ] &&
    ( : >/dev/ttyS0 ); then
    exec >/dev/ttyS0 2>&1
fi
[ "$(/busybox cat /sys/firmware/efi/fw_platform_size)" = 64 ] || fail firmware
/busybox mkdir -p /dev/shm || fail shm
private=mode=0700,uid=1101,gid=1101,nosuid,nodev,noexec
/busybox mount -t tmpfs -o size=8m,nr_inodes=128,"$private" tmpfs /dev/shm || fail shm
/busybox mount -t tmpfs -o size=64m,nr_inodes=1024,"$private" tmpfs /state || fail state
/busybox mkdir -m 0700 /state/session &&
    /busybox chown 1101:1101 /state/session || fail session
# Only the marked Full lab admits the declaration transport.
# 仅在明确标记的 Full 台架加载声明传输驱动。
core_lab=no
if [ -f /standalone-init ] &&
    [ -r /sys/class/dmi/id/product_serial ] &&
    [ "$(/busybox cat /sys/class/dmi/id/sys_vendor)" = QEMU ]; then
    case "$local_disk:$(/busybox cat /sys/class/dmi/id/product_serial)" in
        no:PAOS-CORE-220|yes:PAOS-METER-245|yes:PAOS-SHARED-250|yes:PAOS-SHARED-250-cut|yes:PAOS-AI-260|yes:PAOS-AI-270|yes:PAOS-AI-280|yes:PAOS-AI-290) core_lab=yes ;;
        *:PAOS-METER-*|*:PAOS-SHARED-*|*:PAOS-AI-*) fail local-identity ;;
    esac
fi
while read -r module; do
    if [ "$module" = /drivers/qemu_fw_cfg.ko ] && [ "$core_lab" != yes ]; then continue; fi
    /busybox insmod "$module" || fail driver
done < /load || fail list

set -- /sys/class/net/*
[ "$#" = 1 ] && [ "$1" = /sys/class/net/lo ] || fail network
read -r flags < /sys/class/net/lo/flags && [ "$((flags & 1))" = 0 ] || fail network
if [ "$core_lab" = yes ]; then
    cd / || fail directory
    fw=/sys/firmware/qemu_fw_cfg/by_name/opt/paos
    for name in app pin; do
        size=$(/busybox cat "$fw/$name/size") || fail metadata
        case "$name" in
            pin) [ "$size" = 64 ] || fail digest ;;
            app) [ "$size" -gt 0 ] && [ "$size" -le 1024 ] || fail size ;;
        esac
        /busybox cat "$fw/$name/raw" > "/state/$name" || fail transport
        [ "$(/busybox stat -c %s "/state/$name")" = "$size" ] || fail length
        /busybox chmod 0400 "/state/$name" && /busybox chown 1101:1101 "/state/$name" || fail permissions
    done
    /busybox mount -t tmpfs -o ro,mode=000,nosuid,nodev,noexec tmpfs /sys/firmware/qemu_fw_cfg || fail seal
fi
if [ "$core_lab" = yes ] && [ "$local_disk" = no ]; then
    echo "PAOS INIT core"
    /usr/bin/setpriv --reuid=1101 --regid=1101 --clear-groups --bounding-set=-all \
        --no-new-privs /usr/bin/python3 -EsBu -m distribution.unified.core_guest
    status=$?
    echo "PAOS EXIT core $status"
    /busybox poweroff -f
    idle
fi
if [ "$local_disk" = yes ]; then local_volume; fi
# Enable only the reviewed virtio interface after disk admission. QEMU restricts
# the link to the two relay endpoints. Do not configure a gateway or DNS.
# 盘准入后才启用核准的虚拟网卡。QEMU 限定两个中继端点，不设网关和 DNS。
resident_link() {
    while read -r module; do
        case "$module" in
            /drivers/failover.ko|/drivers/net_failover.ko|/drivers/virtio_net.ko)
                /busybox insmod "$module" || fail ai-driver ;;
        esac
    done < /durable-load || fail ai-list
    set -- /sys/class/net/*
    [ "$#" = 2 ] && [ -d /sys/class/net/lo ] && [ -d /sys/class/net/eth0 ] &&
        [ "$(/busybox cat /sys/class/net/eth0/device/device)" = 0x0001 ] &&
        [ "$(/busybox cat /sys/class/net/eth0/address)" = 52:54:00:08:01:71 ] || fail ai-interface
    if [ -d /proc/sys/net/ipv6 ]; then
        /busybox mount -o remount,rw,nosuid,nodev,noexec proc /proc || fail ai-proc
        echo 1 > /proc/sys/net/ipv6/conf/all/disable_ipv6 || fail ai-ipv6
        /busybox mount -o remount,ro,nosuid,nodev,noexec proc /proc || fail ai-proc
    fi
    /busybox ip addr add 10.0.2.15/24 brd 10.0.2.255 dev eth0 || fail ai-address
    /busybox ip link set eth0 up || fail ai-link
    /busybox awk '
        NR == 1 { next }
        $1 == "eth0" && $2 == "0002000A" && $3 == "00000000" && $4 == "0001" && $8 == "00FFFFFF" { count++; next }
        { bad = 1 }
        END { exit (bad || count != 1) }
    ' /proc/net/route || fail ai-route
}
if [ "${PAOS_AI:-}" = 270 ] || [ "${PAOS_AI:-}" = 280 ] || [ "${PAOS_AI:-}" = 290 ]; then resident_link; fi
if [ -n "${PAOS_RECOVERY:-}" ]; then
    cd / || fail directory
    echo "PAOS INIT recovery"
    /usr/bin/setpriv --reuid=1101 --regid=1101 --clear-groups --bounding-set=-all \
        --no-new-privs /usr/bin/python3 -EsBu -m distribution.unified.recovery_guest
    status=$?
    echo "PAOS EXIT recovery $status"
    /busybox poweroff -f
    idle
fi
if [ "$agent_console" = yes ]; then
    # Trusted private serial console only. / 仅限受信的私有串口。
    [ -c /dev/ttyS0 ] && [ ! -L /dev/ttyS0 ] || fail serial
    exec </dev/ttyS0 >/dev/ttyS0 2>&1
    cd / || fail directory
    echo "PAOS INIT agent"
    keyboard
    if [ "$PAOS_KEYBOARD" = 1 ] && [ -c /dev/fb0 ]; then grant 0600 /dev/fb0; fi
    /usr/bin/setpriv --reuid=1101 --regid=1101 --clear-groups --bounding-set=-all \
        --no-new-privs /usr/bin/python3 -EsBu -m distribution.unified.agent_service
    status=$?
    echo "PAOS EXIT agent $status"
    [ "$status" = 0 ] || fail runtime
    /busybox poweroff -f
    idle
fi
keyboard
grant 0600 /dev/fb0
cd / || fail directory
echo "PAOS INIT standalone"
if [ "${PAOS_AI:-}" = 290 ]; then
    # The trusted launcher partitions the network before starting the desktop.
    # 可信启动器在进入桌面前隔离网络。
    /usr/bin/python3 -EsBu -m distribution.unified.service_launch
    status=$?
else
    /usr/bin/setpriv --reuid=1101 --regid=1101 --clear-groups --bounding-set=-all \
        --no-new-privs /usr/bin/python3 -EsBu -m distribution.standalone.guest
    status=$?
fi
echo "PAOS EXIT standalone $status"
[ "$status" = 0 ] || fail runtime
/busybox poweroff -f
idle
