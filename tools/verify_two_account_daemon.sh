#!/usr/bin/env bash
set -euo pipefail
umask 077

if [[ $(id -u) -ne 0 ]]; then
  echo "Run this disposable-account check as root (CI uses sudo)." >&2
  exit 2
fi

bin_dir=${1:-target/debug}
paos=$(realpath "$bin_dir/paos")
locald=$(realpath "$bin_dir/paos-locald")
[[ -x $paos && -x $locald ]]

suffix=$$
service="paoss${suffix}"
client="paosc${suffix}"
third="paost${suffix}"
access_group="paosg${suffix}"
for account in "$service" "$client" "$third"; do
  if getent passwd "$account" >/dev/null; then
    echo "Refusing to reuse existing account: $account" >&2
    exit 2
  fi
done
if getent group "$access_group" >/dev/null; then
  echo "Refusing to reuse existing group: $access_group" >&2
  exit 2
fi

root_dir=$(mktemp -d /tmp/paos-two-account.XXXXXX)
case "$root_dir" in
  /tmp/paos-two-account.*) ;;
  *) echo "Unexpected temporary directory: $root_dir" >&2; exit 2 ;;
esac
chmod 0711 "$root_dir"
service_created=false
client_created=false
third_created=false
group_created=false
launcher_pid=
service_uid=

cleanup() {
  set +e
  if [[ -n $service_uid ]]; then
    for pid in $(pgrep -u "$service_uid" 2>/dev/null); do
      kill -TERM "$pid" 2>/dev/null
    done
    for _ in $(seq 1 100); do
      pgrep -u "$service_uid" >/dev/null 2>&1 || break
      sleep 0.02
    done
    for pid in $(pgrep -u "$service_uid" 2>/dev/null); do
      kill -KILL "$pid" 2>/dev/null
    done
  fi
  if [[ -n $launcher_pid ]]; then
    wait "$launcher_pid" 2>/dev/null
  fi
  if [[ $client_created == true ]]; then userdel "$client" 2>/dev/null; fi
  if [[ $third_created == true ]]; then userdel "$third" 2>/dev/null; fi
  if [[ $service_created == true ]]; then userdel "$service" 2>/dev/null; fi
  if [[ $group_created == true ]]; then groupdel "$access_group" 2>/dev/null; fi
  if [[ -d $root_dir && $root_dir == /tmp/paos-two-account.* ]]; then
    rm -rf -- "$root_dir"
  fi
}
trap cleanup EXIT

groupadd --system "$access_group"
group_created=true
useradd --system --no-create-home --no-user-group --shell /usr/sbin/nologin "$service"
service_created=true
useradd --system --no-create-home --no-user-group --shell /usr/sbin/nologin "$client"
client_created=true
useradd --system --no-create-home --no-user-group --shell /usr/sbin/nologin "$third"
third_created=true
usermod --append --groups "$access_group" "$client"
usermod --append --groups "$access_group" "$third"
service_uid=$(id -u "$service")
client_uid=$(id -u "$client")
socket_gid=$(getent group "$access_group" | cut -d: -f3)
third_uid=$(id -u "$third")
[[ $service_uid != 0 && $client_uid != 0 && $third_uid != 0 ]]
[[ $service_uid != "$client_uid" && $service_uid != "$third_uid" && $client_uid != "$third_uid" ]]

check_service_file() {
  local path=$1 mode
  [[ ! -L $path && -f $path ]]
  [[ $(stat -c '%u' "$path") == "$service_uid" ]]
  mode=$(stat -c '%a' "$path")
  [[ $mode == 600 ]]
}

check_service_storage() {
  [[ $(stat -c '%u:%a' "$data_dir") == "$service_uid:700" ]]
  check_service_file "$db"
  [[ $(stat -c '%h' "$db") == 1 ]]
  for sidecar in "$db-wal" "$db-shm"; do
    if [[ -e $sidecar || -L $sidecar ]]; then
      check_service_file "$sidecar"
    fi
  done
}

data_dir="$root_dir/data"
socket_dir="$root_dir/run"
db="$data_dir/pilot.db"
socket="$socket_dir/paos.sock"
pid_file="$data_dir/daemon.pid"
log_file="$root_dir/daemon.log"
install -d -o "$service" -g root -m 0700 "$data_dir"
install -d -o "$service" -g "$access_group" -m 02710 "$socket_dir"

runuser -u "$service" -- "$paos" "$db" init >/dev/null
runuser -u "$service" -- "$paos" "$db" grant grant:two-account 300 1 >/dev/null
runuser -u "$service" -- "$locald" prepare "$db" run:two-account

# A wrong GID must fail before binding or opening the writable daemon Core.
wrong_gid=4294967294
if [[ $wrong_gid == "$socket_gid" ]]; then wrong_gid=4294967293; fi
wrong_gid_socket="$socket_dir/wrong-gid.sock"
db_before=$(sha256sum "$db" | cut -d' ' -f1)
if runuser -u "$service" -- "$locald" serve "$db" "$wrong_gid_socket" \
  --client-uid "$client_uid" --socket-gid "$wrong_gid" \
  >/dev/null 2>"$root_dir/wrong-gid-server.err"; then
  echo "Daemon unexpectedly accepted a socket directory with the wrong GID." >&2
  exit 1
fi
[[ ! -e $wrong_gid_socket && ! -L $wrong_gid_socket ]]
[[ $(sha256sum "$db" | cut -d' ' -f1) == "$db_before" ]]

partial_socket="$socket_dir/partial-config.sock"
if runuser -u "$service" -- "$locald" serve "$db" "$partial_socket" \
  --client-uid "$client_uid" >/dev/null 2>"$root_dir/partial-config.err"; then
  echo "Daemon unexpectedly accepted incomplete account configuration." >&2
  exit 1
fi
[[ ! -e $partial_socket && ! -L $partial_socket ]]

# A symlink or stale socket pathname is never removed or followed at startup.
sentinel="$root_dir/socket-sentinel"
printf 'keep-this-state\n' >"$sentinel"
symlink_socket="$socket_dir/symlink.sock"
ln -s "$sentinel" "$symlink_socket"
if runuser -u "$service" -- "$locald" serve "$db" "$symlink_socket" \
  --client-uid "$client_uid" --socket-gid "$socket_gid" \
  >/dev/null 2>"$root_dir/symlink-server.err"; then
  echo "Daemon unexpectedly replaced a symlink socket path." >&2
  exit 1
fi
[[ -L $symlink_socket && $(cat "$sentinel") == keep-this-state ]]
rm -- "$symlink_socket"

stale_socket="$socket_dir/stale.sock"
runuser -u "$service" -- python3 - "$stale_socket" <<'PY'
import socket
import sys

stale = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
stale.bind(sys.argv[1])
stale.close()
PY
stale_identity=$(stat -c '%d:%i:%u:%g' "$stale_socket")
if runuser -u "$service" -- "$locald" serve "$db" "$stale_socket" \
  --client-uid "$client_uid" --socket-gid "$socket_gid" \
  >/dev/null 2>"$root_dir/stale-server.err"; then
  echo "Daemon unexpectedly replaced a stale socket path." >&2
  exit 1
fi
[[ -S $stale_socket && $(stat -c '%d:%i:%u:%g' "$stale_socket") == "$stale_identity" ]]
rm -- "$stale_socket"

runuser -u "$service" -- sh -c \
  'printf "%s\n" "$$" > "$1"; exec "$2" serve "$3" "$4" --client-uid "$5" --socket-gid "$6"' \
  sh "$pid_file" "$locald" "$db" "$socket" "$client_uid" "$socket_gid" \
  >"$log_file" 2>&1 &
launcher_pid=$!

ready=false
for _ in $(seq 1 200); do
  if [[ -S $socket ]]; then
    mode=$(stat -c '%a' "$socket")
    gid=$(stat -c '%g' "$socket")
    if [[ $mode == 620 && $gid == "$socket_gid" ]]; then
      ready=true
      break
    fi
  fi
  if ! kill -0 "$launcher_pid" 2>/dev/null; then
    cat "$log_file" >&2
    echo "Separate-account daemon exited before publishing its socket." >&2
    exit 1
  fi
  sleep 0.025
done
if [[ $ready != true ]]; then
  cat "$log_file" >&2
  echo "Separate-account daemon did not publish mode 0620 with the configured group." >&2
  exit 1
fi
[[ $(stat -c '%u:%g:%a' "$root_dir") == "0:0:711" ]]
[[ $(stat -c '%u:%g:%a' "$socket_dir") == "$service_uid:$socket_gid:2710" ]]
[[ $(stat -c '%u:%g:%a' "$socket") == "$service_uid:$socket_gid:620" ]]
check_service_storage

first="$root_dir/first.json"
second="$root_dir/second.json"
runuser -u "$client" -- "$locald" call "$socket" grant:two-account run:two-account inv:two-account key:two-account --server-uid "$service_uid" --socket-gid "$socket_gid" >"$first"
runuser -u "$client" -- "$locald" call "$socket" grant:two-account run:two-account inv:two-account key:two-account --server-uid "$service_uid" --socket-gid "$socket_gid" >"$second"
check_service_storage
python3 - "$first" "$second" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as stream:
    first = json.load(stream)
with open(sys.argv[2], encoding="utf-8") as stream:
    replay = json.load(stream)
assert first["replayed"] is False
assert replay["replayed"] is True
expected_replay = dict(first)
expected_replay["replayed"] = True
assert replay == expected_replay
PY

wrong_server_uid=4294967294
if [[ $wrong_server_uid == "$service_uid" || $wrong_server_uid == "$client_uid" ]]; then
  wrong_server_uid=4294967293
fi
if runuser -u "$client" -- "$locald" call "$socket" grant:two-account run:two-account inv:wrong-server key:wrong-server --server-uid "$wrong_server_uid" --socket-gid "$socket_gid" >"$root_dir/wrong-server.out" 2>"$root_dir/wrong-server.err"; then
  echo "Client unexpectedly accepted the wrong server UID." >&2
  exit 1
fi
grep -q 'PERMISSION_DENIED' "$root_dir/wrong-server.err"
if runuser -u "$client" -- "$locald" call "$socket" grant:two-account run:two-account inv:wrong-group key:wrong-group --server-uid "$service_uid" --socket-gid "$wrong_gid" >"$root_dir/wrong-group.out" 2>"$root_dir/wrong-group.err"; then
  echo "Client unexpectedly accepted the wrong socket GID." >&2
  exit 1
fi
grep -q 'PERMISSION_DENIED' "$root_dir/wrong-group.err"

runuser -u "$third" -- python3 - "$socket" <<'PY'
import socket
import sys

client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
client.settimeout(3)
client.connect(sys.argv[1])
assert client.recv(1) == b"", "third UID received data before peer-UID rejection"
PY

if runuser -u "$client" -- test -r "$db"; then
  echo "Client unexpectedly read the service database." >&2
  exit 1
fi
if runuser -u "$client" -- sh -c 'printf x >> "$1"' sh "$db"; then
  echo "Client unexpectedly wrote the service database." >&2
  exit 1
fi
for sidecar in "$db-wal" "$db-shm"; do
  if [[ -e $sidecar || -L $sidecar ]]; then
    if runuser -u "$client" -- test -r "$sidecar"; then
      echo "Client unexpectedly read a SQLite sidecar." >&2
      exit 1
    fi
    if runuser -u "$client" -- sh -c 'printf x >> "$1"' sh "$sidecar"; then
      echo "Client unexpectedly wrote a SQLite sidecar." >&2
      exit 1
    fi
  fi
done
if runuser -u "$client" -- sh -c 'printf x > "$1/client-state"' sh "$data_dir"; then
  echo "Client unexpectedly created state beside the database." >&2
  exit 1
fi
if runuser -u "$client" -- rm -- "$socket"; then
  echo "Client unexpectedly replaced or removed the service socket." >&2
  exit 1
fi
runuser -u "$service" -- "$paos" "$db" revoke grant:two-account >/dev/null
if runuser -u "$client" -- "$locald" call "$socket" grant:two-account run:two-account inv:after-revoke key:after-revoke --server-uid "$service_uid" --socket-gid "$socket_gid" >"$root_dir/revoked.out" 2>"$root_dir/revoked.err"; then
  echo "Client invocation unexpectedly succeeded after revocation." >&2
  exit 1
fi
grep -q 'REVOKED' "$root_dir/revoked.err"

echo "PASS: separate service/client UIDs, durable replay, pre-handshake third-UID rejection, private database/socket path, and revocation."
