# Fixed PID 1 fixture on a fresh ext4 disk. No console input.
data=/state/private
db=$data/pilot.db
socket=/state/access/local.sock
busybox chmod 0711 /state
busybox mkdir "$data" /state/access
busybox chown 1101:1101 "$data"
busybox chown 1101:1200 /state/access
busybox chmod 2710 /state/access

service() {
    /bin/setpriv --reuid=1101 --regid=1101 --clear-groups --no-new-privs "$@"
}

request() {
    /bin/setpriv --reuid="$1" --regid=1200 --clear-groups --no-new-privs \
        paos-locald call "$socket" grant:boot run:boot inv:boot key:boot \
        --server-uid "$2" --socket-gid 1200
}

deny() {
    if result=$(request "$2" "$3" 2>&1); then exit 1; else test "$?" = 1; fi
    emit "$1" "$result"
}

snapshot() {
    test "$(service busybox id -u)" = 1101
    for uid in 1102 1103; do
        test "$(/bin/setpriv --reuid="$uid" --regid=1200 --clear-groups --no-new-privs busybox id -u)" = "$uid"
        test "$(/bin/setpriv --reuid="$uid" --regid=1200 --clear-groups --no-new-privs busybox id -g)" = 1200
    done
    test -S "$socket"
    test -f "$db"
    test "$(busybox stat -c '%u:%g:%a' /state)" = 0:0:711
    test "$(busybox stat -c '%u:%g:%a' /state/access)" = 1101:1200:2710
    test "$(busybox stat -c '%u:%g:%a' "$socket")" = 1101:1200:620
    test "$(busybox stat -c '%u:%a' "$data")" = 1101:700
    test "$(busybox stat -c '%h' "$db")" = 1
    for file in "$db" "$db-wal" "$db-shm"; do
        if [ -e "$file" ]; then
            test "$(busybox stat -c '%u:%a' "$file")" = 1101:600
        fi
    done
    if err=$(/bin/setpriv --reuid=1102 --regid=1200 --clear-groups --no-new-privs \
        busybox cat "$db" 2>&1 >/dev/null); then exit 1; fi
    case "$err" in
        *"$db"*"Permission denied") ;;
        *) exit 1 ;;
    esac
    emit "$1" '{"service":1101,"client":1102,"other":1103,"group":1200,"read":"EACCES"}'
}

state() {
    result=$(service paos "$db" status)
    emit "$1" "$result"
}

service paos "$db" init >/dev/null
service paos-locald prepare "$db" run:boot >/dev/null
service paos "$db" grant grant:boot 600 1 >/dev/null
/bin/setpriv --reuid=1101 --regid=1101 --clear-groups --no-new-privs \
    paos-locald serve "$db" "$socket" --client-uid 1102 --socket-gid 1200 &
daemon=$!
tries=0
while [ "$(busybox stat -c '%a' "$socket" 2>/dev/null || :)" != 620 ]; do
    kill -0 "$daemon"
    tries=$((tries + 1))
    test "$tries" -lt 100
    busybox sleep 0.1
done
snapshot start
state initial
result=$(request 1102 1101)
emit first "$result"
state charged
deny server 1102 1104
deny other 1103 1101
state unchanged
# A failed handshake alone cannot distinguish silence from pre-handshake EOF.
probe=$(/bin/setpriv --reuid=1103 --regid=1200 --clear-groups --no-new-privs /account-probe)
emit probe "$probe"
result=$(request 1102 1101)
emit retry "$result"
state replayed
service paos "$db" revoke grant:boot >/dev/null
deny revoked 1102 1101
snapshot finish
state final
stop_daemon
