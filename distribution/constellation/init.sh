#!/busybox sh
# PID 1 in each disposable guest. / 每台隔离访客的初始进程。
set -u
[ "$$" = 1 ] || exit 1
umask 077
export PATH=/bin HOME=/state
ulimit -c 0

shutdown() {
    /busybox poweroff -f
    while :; do /busybox sleep 60; done
}

# ttyS0 is exclusively the node protocol. No shell, prompts or kernel console.
# 串口只承载节点协议，不输出启动信息，不提供交互式命令行。
/busybox mount -t devtmpfs -o nosuid,noexec devtmpfs /dev || shutdown
exec </dev/null >/dev/null 2>&1
/busybox mount -t proc -o ro,nosuid,nodev,noexec proc /proc || shutdown
/busybox mount -t sysfs -o ro,nosuid,nodev,noexec sysfs /sys || shutdown
/busybox mount -t tmpfs -o size=64m,nr_inodes=1024,mode=0700,uid=1101,gid=1101,nosuid,nodev,noexec tmpfs /state || shutdown
[ "$(/busybox stat -c '%u:%g:%a' /state)" = 1101:1101:700 ] || shutdown
[ -c /dev/ttyS0 ] || shutdown

if [ -x /bin/panel ]; then
    while read -r module; do
        /busybox insmod "$module" || shutdown
    done < /load || shutdown
    tries=0
    until [ -c /dev/fb0 ] && [ -c /dev/tty1 ] &&
          /busybox grep -q 'Handlers=.*kbd' /proc/bus/input/devices; do
        [ "$tries" -lt 10 ] || shutdown
        /busybox sleep 1
        tries=$((tries + 1))
    done
fi

# The node opens fixed devices then drops privileges. Never restart a request.
# 节点自行打开固定设备后降权。退出后关机，不重试请求。
cd /state || shutdown
# Only an orderly node exit counts as guest shutdown.
# 即使已传完最后一帧，节点收尾失败也必须拒绝验收。
/bin/node && shutdown
/busybox reboot -f
while :; do /busybox sleep 60; done
