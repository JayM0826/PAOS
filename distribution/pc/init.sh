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
    # A failed prerequisite cannot authorize poweroff or an interactive shell.
    # 前置检查失败不代表关机授权，也不启动交互式命令行。
    while :; do /busybox sleep 60; done
}

/busybox mount -t devtmpfs -o nosuid,noexec devtmpfs /dev || failed dev
# An unopened UART can abort PID 1 on an exec redirection. Open it on a
# function call instead, then duplicate the working descriptor without reopening.
# 串口打开失败时 exec 重定向会中止 PID 1。先在函数调用时打开，成功后才复制描述符。
exec </dev/null >/dev/null 2>&1
serial_log() {
    exec 1>&3 2>&1
}
if [ -c /dev/ttyS0 ] && [ ! -L /dev/ttyS0 ]; then
    serial_log 3>/dev/ttyS0 || :
fi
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

# Check the namespace seen by the guest before and after its session.
# 会话前后均核验访客实际挂载和交换状态。
storage_guard() {
    /busybox awk '$3 !~ /^0:/ {bad=1}
                  $5=="/state" && $0 ~ / - tmpfs tmpfs / {live++}
                  $5=="/sys/firmware/efi/efivars" {bad=1}
                  END {exit (NR==0 || bad || live!=1)}' /proc/self/mountinfo || failed mounts
    /busybox awk 'NR==1 && $1=="Filename" {header=1}
                  END {exit (!header || NR!=1)}' /proc/swaps || failed swap
    echo "PC STORAGE $1 mounts=0 swap=0 state=tmpfs"
}
contents=$(/busybox ls -A /state) || failed state
[ -z "$contents" ] || failed inherited
storage_guard BEGIN

# Report only presence. Never open a block device or expose its identity.
# 仅报告可见性，不打开块设备或输出设备身份。
for node in /sys/block/sd*/device; do
    [ -e "$node" ] || continue
    device=$(/busybox readlink -f "$node") || failed topology
    case "$device" in
        */ata[0-9]*/*) echo PAOS_SATA_VISIBLE=1; break ;;
    esac
done

# Only a verified Q request can power off. Never reset the launch budget on
# controller failure. Restart in manual mode with routing permanently disabled.
# 仅接受已核验的 Q 关机请求。控制器故障后保留手动界面，禁止重置派发额度。
/bin/sessiond
while [ "$?" -ne 64 ]; do
    echo 'PC SESSION unavailable'
    /busybox sleep 1
    PAOS_UI_RECOVERY=1 /bin/sessiond
done
storage_guard END
shutdown
