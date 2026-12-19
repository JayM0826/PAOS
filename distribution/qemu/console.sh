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

# Check fixed fields of the local CLI's pretty JSON before continuing.
field() {
    printf '%s\n' "$1" | busybox grep -Eq "^[ ]*\"$2\": $3,?$"
}

check_progress() {
    field "$1" source "\"$3\""
    field "$1" plan_id '"plan:console"'
    field "$1" canceled false
    field "$1" not_before_utc null
    field "$1" confirmed_steps "$2"
    field "$1" step_count 2
    printf '%s' "$1" | busybox tr -d ' \n' | busybox grep -Fq "\"steps\":$steps"
}

check_totals() {
    field "$1" grants "$3"
    field "$1" revoked_grants 0
    field "$1" consumed_calls "$2"
    field "$1" completed_invocations "$2"
    field "$1" runs "$2"
    # Grant and staging, then the stopped and completed plan attempts.
    case "$2" in
        0) field "$1" audit_records 2 ;;
        1) field "$1" audit_records 5 ;;
        2) field "$1" audit_records 9 ;;
        *) exit 1 ;;
    esac
}

run_plan() {
    plan_db=/state/paos/plan.db
    steps='[{"grant_id":"grant:first","invocation_id":"inv:first"},{"grant_id":"grant:second","invocation_id":"inv:second"}]'
    test ! -L "$plan_db"
    case "$1" in
        console-first)
            test ! -e "$plan_db"
            paos "$plan_db" init >/dev/null
            paos "$plan_db" grant grant:first 600 1 >/dev/null
            manifest=/state/paos/console-plan.json
            (set -C; printf '{"format":"paos-local-plan-1","plan_id":"plan:console","steps":%s}\n' "$steps" > "$manifest")
            paos "$plan_db" stage-plan "$manifest" >/dev/null
            busybox rm "$manifest"
            count=0
            ;;
        console-resume)
            test -s "$plan_db"
            count=1
            ;;
        *) exit 1 ;;
    esac
    before=$(paos "$plan_db" plan-status plan:console)
    check_progress "$before" "$count" active
    totals=$(paos "$plan_db" status)
    check_totals "$totals" "$count" 1
    if [ "$1" = console-resume ]; then
        paos "$plan_db" grant grant:second 600 1 >/dev/null
    fi
    rc=0
    report=$(paos "$plan_db" resume-plan plan:console) || rc=$?
    if [ "$1" = console-first ]; then
        test "$rc" -eq 1
        field "$report" status '"stopped"'
        field "$report" code '"PERMISSION_DENIED"'
        field "$report" step 2
    else
        test "$rc" -eq 0
        field "$report" status '"succeeded"'
        field "$report" failed null
        field "$report" replayed true
    fi
    field "$report" replayed false
    after=$(paos "$plan_db" plan-status plan:console)
    check_progress "$after" "$((count + 1))" active
    totals=$(paos "$plan_db" status)
    check_totals "$totals" "$((count + 1))" "$((count + 1))"
    reply plan "{\"before\":$before,\"result\":$report,\"after\":$after,\"totals\":$totals}"
}

check_compare() {
    field "$1" format '"pilot-snapshot-2"'
    field "$1" baseline_audit_watermark "$2"
    field "$1" candidate_audit_watermark "$3"
    field "$1" continuous "$4"
    field "$1" audit_prefix "$4"
}

run_snap() {
    partial_db=/state/paos/partial.sqlite
    digest_file=/state/paos/partial.sqlite.sha256
    complete_db=/state/paos/complete.sqlite
    live=$(paos "$plan_db" status)
    test "$live" = "$totals"
    test ! -L "$partial_db"
    test ! -L "$digest_file"
    test ! -L "$complete_db"
    test ! -e "$complete_db"
    if [ "$1" = console-first ]; then
        test ! -e "$partial_db"
        test ! -e "$digest_file"
        paos "$plan_db" snapshot "$partial_db" >/dev/null
    fi
    test -f "$partial_db"
    test -s "$partial_db"
    # Counts alone cannot detect a changed audit outcome.
    checksum=$(busybox sha256sum < "$partial_db")
    digest=${checksum%% *}
    test "${#digest}" -eq 64
    if [ "$1" = console-first ]; then
        (umask 077; set -C; printf '%s\n' "$digest" > "$digest_file")
    else
        test -f "$digest_file"
        printf '%s\n' "$digest" | busybox cmp -s - "$digest_file"
    fi
    partial=$(paos "$partial_db" plan-status plan:console)
    check_progress "$partial" 1 snapshot
    # Plan progress alone cannot detect missing audit rows before publication.
    info=$(paos "$partial_db" snapshot-info)
    field "$info" format '"pilot-snapshot-2"'
    field "$info" source_format '"pilot-3"'
    field "$info" integrity '"ok"'
    field "$info" audit_watermark 5
    check_totals "$info" 1 1
    extra=
    if [ "$1" = console-resume ]; then
        paos "$plan_db" snapshot "$complete_db" >/dev/null
        test -f "$complete_db"
        test -s "$complete_db"
        complete=$(paos "$complete_db" plan-status plan:console)
        check_progress "$complete" 2 snapshot
        forward=$(paos "$partial_db" snapshot-compare "$complete_db")
        check_compare "$forward" 5 9 true
        rc=0
        reverse=$(paos "$complete_db" snapshot-compare "$partial_db") || rc=$?
        test "$rc" -eq 1
        check_compare "$reverse" 9 5 false
        extra=",\"complete\":$complete,\"forward\":$forward,\"reverse\":$reverse"
    fi
    final=$(paos "$plan_db" status)
    test "$live" = "$final"
    reply snap "{\"before\":$live,\"after\":$final,\"partial\":$partial$extra}"
}

# Preserve stdout on fd 3. Every stderr byte (even NUL or LF) adds a
# character before the exit code, so only a silent, expected exit matches.
due_cli() {
    expected=$1
    shift
    result=$(
        {
            rc=0
            paos "$db" "$@" 2>&1 >&3 || rc=$?
            printf '%s' "$rc"
        } | busybox tr -c '0-9' x
    ) || return 1
    test "$result" = "$expected"
} 3>&1

stage_due() {
    due_cli 0 grant "grant:$1" 600 1 >/dev/null
    (set -C; printf '{"format":"paos-local-plan-1","plan_id":"plan:%s","not_before_utc":%s,"steps":[{"grant_id":"grant:%s","invocation_id":"inv:%s"}]}\n' \
        "$1" "$2" "$1" "$1" > "$3")
    due_cli 0 stage-plan "$3" >/dev/null
    busybox rm "$3"
}

check_due_plan() {
    field "$1" mode '"LOCAL_SIMULATION_ONLY"'
    field "$1" format '"paos-local-plan-1"'
    field "$1" source '"active"'
    field "$1" plan_id "\"plan:$2\""
    field "$1" not_before_utc "$3"
    field "$1" definition_sha256 "\"$4\""
    field "$1" canceled false
    field "$1" step_count 1
    field "$1" confirmed_steps "$5"
    field "$1" next_step "$6"
    field "$1" grant_id "\"grant:$2\""
    field "$1" invocation_id "\"inv:$2\""
    printf '%s' "$1" | busybox tr -d ' \n' | busybox grep -Fq \
        "\"steps\":[{\"grant_id\":\"grant:$2\",\"invocation_id\":\"inv:$2\"}]"
}

read_due() {
    due=$(due_cli 0 plan-status plan:due)
    future=$(due_cli 0 plan-status plan:future)
    totals=$(due_cli 0 status)
    check_due_plan "$due" due 1 a484cf315212054cc3554b3d4e53aa686835aec0c3de2fa9705e03bed0dc0e91 "$1" "$2"
    check_due_plan "$future" future 4102444800 3be8b277b428e6f40fe72d98f8c02ed9d9edb8168e2a97170ad036abc2583dd6 0 1
    field "$totals" mode '"LOCAL_SIMULATION_ONLY"'
    field "$totals" grants 2
    field "$totals" revoked_grants 0
    field "$totals" consumed_calls "$1"
    field "$totals" completed_invocations "$1"
    field "$totals" runs "$1"
    field "$totals" audit_records "$3"
    triple="{\"due\":$due,\"future\":$future,\"totals\":$totals}"
}

check_dispatch() {
    field "$1" mode '"LOCAL_SIMULATION_ONLY"'
    field "$1" status '"succeeded"'
    field "$1" next_cursor null
    field "$1" evaluated_at_utc '[1-9][0-9]*'
}

# Keep the pilot and snapshot variables isolated.
run_due() (
    db=/state/paos/due.db
    for path in "$db" "$db-journal" "$db-wal" "$db-shm"; do
        test ! -L "$path"
    done
    case "$1" in
        console-first)
            for path in "$db" "$db-journal" "$db-wal" "$db-shm" /state/paos/due.json /state/paos/future.json; do
                test ! -L "$path"
                test ! -e "$path"
            done
            due_cli 0 init >/dev/null
            stage_due due 1 /state/paos/due.json
            stage_due future 4102444800 /state/paos/future.json
            ;;
        console-resume)
            test -f "$db"
            test -s "$db"
            ;;
        *) exit 1 ;;
    esac
    read_due 0 1 4
    if [ "$1" = console-first ]; then
        reply due "$triple"
        exit 0
    fi
    before=$triple
    initial_future=$future
    run=$(due_cli 0 run-due 2)
    check_dispatch "$run"
    field "$run" plan_id '"plan:due"'
    field "$run" failed null
    field "$run" invocation_id '"inv:due"'
    field "$run" run_id '"run:inv:due"'
    field "$run" replayed false
    test "$(printf '%s\n' "$run" | busybox grep -c '"plan_id":')" = 1
    test "$(printf '%s\n' "$run" | busybox grep -c '"replayed":')" = 1
    retry=$(due_cli 0 run-due 2)
    check_dispatch "$retry"
    field "$retry" plans '\[\]'
    denied=$(due_cli 1 resume-plan plan:future)
    field "$denied" mode '"LOCAL_SIMULATION_ONLY"'
    field "$denied" plan_id '"plan:future"'
    field "$denied" status '"stopped"'
    field "$denied" completed '\[\]'
    field "$denied" step 1
    field "$denied" code '"UNAVAILABLE"'
    field "$denied" invocation_id '"inv:future"'
    field "$denied" grant_id '"grant:future"'
    read_due 1 null 6
    test "$initial_future" = "$future"
    reply due "{\"before\":$before,\"run\":$run,\"retry\":$retry,\"denied\":$denied,\"after\":$triple}"
)

# Match the fixed CLI's sorted pretty output, including both step bindings.
check_cancel_progress() {
    test "$1" = '{
  "canceled": '"$2"',
  "confirmed_steps": 1,
  "definition_sha256": "7f6fec09c38149097ea3ae372344fd275c86633d3b3f58328f93c78d83289fae",
  "format": "paos-local-plan-1",
  "mode": "LOCAL_SIMULATION_ONLY",
  "next_step": '"$3"',
  "not_before_utc": 1,
  "plan_id": "plan:cancel",
  "source": "active",
  "step_count": 2,
  "steps": '"$cancel_steps"'
}'
}

check_cancel_totals() {
    test "$1" = '{
  "audit_records": '"$3"',
  "completed_invocations": 1,
  "consumed_calls": 1,
  "grants": '"$2"',
  "mode": "LOCAL_SIMULATION_ONLY",
  "revoked_grants": 0,
  "runs": 1
}'
}

check_cancel_stop() {
    field "$1" mode '"LOCAL_SIMULATION_ONLY"'
    field "$1" format '"paos-local-plan-1"'
    field "$1" plan_id '"plan:cancel"'
    field "$1" status '"stopped"'
    field "$1" code "\"$2\""
    field "$1" step "$3"
    field "$1" grant_id "\"grant:$4\""
    field "$1" invocation_id "\"inv:$4\""
}

run_cancel() (
    db=/state/paos/cancel.db
    manifest=/state/paos/cancel.json
    cancel_steps='[
    {
      "grant_id": "grant:one",
      "invocation_id": "inv:one"
    },
    {
      "grant_id": "grant:two",
      "invocation_id": "inv:two"
    }
  ]'
    test ! -L "$manifest"
    test ! -e "$manifest"
    test ! -L "$db-journal"
    test ! -e "$db-journal"
    # Even a status query can modify SQLite sidecars. Reject aliases before opening.
    for path in "$db" "$db-wal" "$db-shm"; do
        test ! -L "$path"
        if [ -e "$path" ]; then
            test "$1" = console-resume
            test -f "$path"
            links=$(busybox stat -c '%h' "$path")
            test "$links" = 1
        fi
    done
    case "$1" in
        console-first)
            test ! -e "$db"
            due_cli 0 init >/dev/null
            due_cli 0 grant grant:one 600 1 >/dev/null
            (set -C; printf '{"format":"paos-local-plan-1","plan_id":"plan:cancel","not_before_utc":1,"steps":%s}\n' \
                "$cancel_steps" > "$manifest")
            due_cli 0 stage-plan "$manifest" >/dev/null
            busybox rm "$manifest"
            stop=$(due_cli 1 resume-plan plan:cancel)
            check_cancel_stop "$stop" PERMISSION_DENIED 2 two
            field "$stop" invocation_id '"inv:one"'
            field "$stop" run_id '"run:inv:one"'
            field "$stop" replayed false
            test "$(printf '%s\n' "$stop" | busybox grep -c '"replayed":')" = 1
            partial=$(due_cli 0 plan-status plan:cancel)
            check_cancel_progress "$partial" false 2
            cancel=$(due_cli 0 cancel-plan plan:cancel)
            field "$cancel" mode '"LOCAL_SIMULATION_ONLY"'
            field "$cancel" plan_id '"plan:cancel"'
            field "$cancel" status '"canceled"'
            twice=$(due_cli 0 cancel-plan plan:cancel)
            test "$twice" = "$cancel"
            frozen=$(due_cli 0 plan-status plan:cancel)
            totals=$(due_cli 0 status)
            check_cancel_progress "$frozen" true null
            check_cancel_totals "$totals" 1 6
            reply cancel "{\"stop\":$stop,\"partial\":$partial,\"cancel\":$cancel,\"twice\":$twice,\"frozen\":$frozen,\"totals\":$totals}"
            ;;
        console-resume)
            test -f "$db"
            test -s "$db"
            before=$(due_cli 0 plan-status plan:cancel)
            initial=$(due_cli 0 status)
            check_cancel_progress "$before" true null
            check_cancel_totals "$initial" 1 6
            due_cli 0 grant grant:two 600 1 >/dev/null
            run=$(due_cli 0 run-due 2)
            check_dispatch "$run"
            field "$run" plans '\[\]'
            denied=$(due_cli 1 resume-plan plan:cancel)
            check_cancel_stop "$denied" CONFLICT 1 one
            field "$denied" completed '\[\]'
            after=$(due_cli 0 plan-status plan:cancel)
            totals=$(due_cli 0 status)
            test "$after" = "$before"
            check_cancel_totals "$totals" 2 7
            reply cancel "{\"before\":$before,\"initial\":$initial,\"run\":$run,\"denied\":$denied,\"after\":$after,\"totals\":$totals}"
            ;;
        *) exit 1 ;;
    esac
)

# Query the mounted guest filesystem directly, without relying on /etc/mtab.
run_system() (
    arch=$(busybox uname -m)
    case "$arch" in x86_64|aarch64) ;; *) exit 1 ;; esac
    uid=$(busybox id -u)
    test "$uid" = 65534
    blocks=$(busybox stat -f -c '%b %a %S' /state)
    resources=$(printf '%s\n' "$blocks" | busybox awk '
        function uint(v) {
            return v ~ /^(0|[1-9][0-9]*)$/ && length(v) <= 15
        }
        FILENAME == "/proc/cpuinfo" && $1 == "processor" {
            if (NF != 3 || $2 != ":" || !uint($3)) bad = 1
            cpus++
        }
        FILENAME == "/proc/meminfo" && ($1 == "MemTotal:" || $1 == "MemAvailable:") {
            if (NF != 3 || !uint($2) || $3 != "kB" || seen[$1]++) bad = 1
            mem[$1] = $2
        }
        FILENAME == "-" {
            if (++rows != 1 || NF != 3 || !uint($1) || !uint($2) || !uint($3) ||
                $2 + 0 > $1 + 0 || $3 < 1024 || $3 % 1024) bad = 1
            total = $1 * ($3 / 1024)
            avail = $2 * ($3 / 1024)
        }
        END {
            # Keep integer conversions within the exact range of double precision.
            if (bad || !cpus || !seen["MemAvailable:"] || !mem["MemTotal:"] ||
                mem["MemAvailable:"] + 0 > mem["MemTotal:"] + 0 ||
                !total || total > 9007199254740991) exit 1
            printf "\"cpu_count\":%d,\"mem_total_kib\":%s,\"mem_available_kib\":%s,", \
                cpus, mem["MemTotal:"], mem["MemAvailable:"]
            printf "\"state_total_kib\":%.0f,\"state_available_kib\":%.0f", total, avail
        }
    ' /proc/cpuinfo /proc/meminfo -)
    reply system "{\"arch\":\"$arch\",\"uid\":$uid,$resources}"
)

cancel_used=0
due_used=0
plan_used=0
snap_ready=0
case "$1" in
    lf) delimiter=0a ;;
    cr) delimiter=0d ;;
    *) exit 1 ;;
esac

# Compare raw bytes. Shell read can silently discard NUL or interpret escapes.
# Drain oversized frames through the selected delimiter without accepting a valid suffix.
# CLI validates UTF-8, controls and blank input / 由 CLI 校验文本。
payload_hex=$((2 * 96))
frame_hex=$((payload_hex + 2 * 8))  # Longest prefix is "precise " / 最长前缀含空格。
text_request() {
    if [ "${#3}" -le "$payload_hex" ] &&
        result=$(printf '%s' "$3" | paos "$1" 2>/dev/null) && [ -n "$result" ]; then
        reply "$2" "$result"
    else
        reply rejected null
    fi
}

printf 'Commands (no echo): task status system service call receipt revoke due cancel plan snap ask <text> route <text> precise <text> limit <text> quit\n'
while :; do
    printf 'PAOS_READY 65534\n'
    frame=
    while :; do
        byte=$(busybox dd bs=1 count=1 2>/dev/null | busybox hexdump -v -e '1/1 "%02x"')
        test -n "$byte"
        [ "$byte" != "$delimiter" ] || break
        # Retain one overflow byte for every prefix / 多保留一字节标记溢出。
        if [ "${#frame}" -le "$frame_hex" ]; then frame=$frame$byte; fi
    done
    case "$frame" in
        61736b20??*) text_request intent-hex intent "${frame#61736b20}" ;;
        726f75746520??*) text_request route-standard route "${frame#726f75746520}" ;;
        7072656369736520??*) text_request route-precise route "${frame#7072656369736520}" ;;
        6c696d697420??*) text_request route-limited route "${frame#6c696d697420}" ;;
        63616e63656c)
            if [ "$cancel_used" -eq 1 ]; then
                reply rejected null
                continue
            fi
            cancel_used=1
            run_cancel "$2" 2>/dev/null
            ;;
        647565)
            if [ "$due_used" -eq 1 ]; then
                reply rejected null
                continue
            fi
            due_used=1
            run_due "$2" 2>/dev/null
            ;;
        706c616e)
            if [ "$plan_used" -eq 1 ]; then
                reply rejected null
                continue
            fi
            plan_used=1
            run_plan "$2" 2>/dev/null
            snap_ready=1
            ;;
        736e6170)
            if [ "$snap_ready" -ne 1 ]; then
                reply rejected null
                continue
            fi
            snap_ready=0
            run_snap "$2" 2>/dev/null
            ;;
        7461736b) result=$(paos "$db" run-status run:boot); reply task "$result" ;;
        737461747573) result=$(paos "$db" status); reply status "$result" ;;
        73797374656d) run_system 2>/dev/null ;;
        73657276696365) result=$(paos "$db" discover); reply service "$result" ;;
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
