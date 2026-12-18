#!/bin/sh
# Only PID 1 starts this script, after dropping privileges.
set -eu
export PATH=/bin
test "$(busybox id -u)" = 65534
db=/state/paos/pilot.db
socket=/state/paos/paos.sock

reply() {
    printf 'PAOS_REPLY %s %s\n' "$1" "$(printf '%s' "$2" | busybox tr -d '\n')"
}

case "$1" in
    lf) delimiter=0a ;;
    cr) delimiter=0d ;;
    *) exit 1 ;;
esac

# Compare raw bytes. Shell read can silently discard NUL or interpret escapes.
# Drain oversized frames through the selected delimiter without accepting a valid suffix.
printf 'Commands (no echo): task status call receipt revoke quit\n'
while :; do
    printf 'PAOS_READY 65534\n'
    frame=
    while :; do
        byte=$(busybox dd bs=1 count=1 2>/dev/null | busybox hexdump -v -e '1/1 "%02x"')
        test -n "$byte"
        [ "$byte" != "$delimiter" ] || break
        if [ "${#frame}" -le 14 ]; then frame=$frame$byte; fi
    done
    case "$frame" in
        7461736b) result=$(paos "$db" run-status run:boot); reply task "$result" ;;
        737461747573) result=$(paos "$db" status); reply status "$result" ;;
        63616c6c|72656365697074)
            if [ "$frame" = 72656365697074 ]; then
                run=$(paos "$db" run-status run:boot)
                if ! printf '%s\n' "$run" | busybox grep -Eq '"invocation_status"[[:space:]]*:[[:space:]]*"succeeded"'; then
                    reply missing null
                    continue
                fi
            fi
            if result=$(paos-locald call "$socket" grant:boot run:boot inv:boot key:boot 2>&1); then
                reply receipt "$result"
            else
                test "$?" -eq 1
                reply denial "$result"
            fi
            ;;
        7265766f6b65) result=$(paos "$db" revoke grant:boot); reply revoke "$result" ;;
        71756974) reply quit null; exit 0 ;;
        *) reply rejected null ;;
    esac
done
