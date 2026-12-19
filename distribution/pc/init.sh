#!/busybox sh
# RAM-only PID 1 / 仅在内存中运行的初始进程
set -u
[ "$$" = 1 ] || exit 1
umask 077
export PATH=/bin HOME=/state
ulimit -c 0

shutdown() {
    /busybox poweroff -f
    # Never fall through to an interactive process. / 关机失败时不进入交互环境。
    while :; do /busybox sleep 60; done
}

failed() {
    echo "PC INIT FAILED $1" >&2
    shutdown
}

/busybox mount -t devtmpfs -o nosuid,noexec devtmpfs /dev || failed dev
exec </dev/null >/dev/ttyS0 2>&1
/busybox mount -t proc -o nosuid,nodev,noexec proc /proc || failed proc
/busybox mount -t sysfs -o nosuid,nodev,noexec sysfs /sys || failed sys
[ -d /sys/firmware/efi ] || failed firmware
/busybox mount -t tmpfs -o size=64m,nr_inodes=1024,mode=0700,uid=1101,gid=1101,nosuid,nodev,noexec tmpfs /state || failed state
[ "$(/busybox stat -c '%u:%g:%a' /state)" = 1101:1101:700 ] || failed owner
/busybox awk '$2 == "/state" && $3 == "tmpfs" && $4 ~ /,size=65536k(,|$)/ {ok=1}
              END {exit !ok}' /proc/mounts || failed capacity
echo 'PC EFI RAM 65536 uid=1101'

# No hotplug helper, automount or swap. / 不自动挂载磁盘或启用交换空间。
while read -r module; do
    /busybox insmod "$module" || failed driver
done < /load || failed list

# Allow asynchronous USB enumeration and framebuffer takeover before the first frame.
# 首帧前等待 USB 枚举和帧缓冲接管。
tries=0
while [ "$tries" -lt 10 ]; do
    if [ -c /dev/tty1 ] && [ -c /dev/fb0 ] && /busybox grep -q 'Handlers=.*kbd' /proc/bus/input/devices; then
        break
    fi
    /busybox sleep 1
    tries=$((tries + 1))
done
[ -c /dev/tty1 ] || failed console
cd /state || failed state

# guest opens fixed devices and drops privileges. Retry once without replaying input.
# guest 打开固定设备后降权。异常时仅重启一次，不重放输入。
if ! /bin/guest; then
    echo 'PC GUEST RETRY'
    /busybox sleep 1
    /bin/guest || failed guest
fi
shutdown
