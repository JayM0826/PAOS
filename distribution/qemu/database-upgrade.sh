# Sourced by the disposable initramfs only for the migration boot cases.

legacy_receipt() {
    as_user paos "$db" invoke grant:legacy inv:legacy
}

daemon_receipt() {
    as_user paos-locald call "$socket" grant:new run:new inv:new key:new
}

emit_command() {
    key=$1
    shift
    payload=$("$@")
    emit "$key" "$payload"
}

emit_revoked() {
    rc=0
    denied=$(as_user paos "$db" invoke "$1" "$2" 2>&1) || rc=$?
    test "$rc" -eq 1
    emit denial "$denied"
}

reject_legacy_command() {
    rc=0
    output=$(as_user paos "$db" "$@" 2>&1) || rc=$?
    test "$rc" -eq 1
    printf '%s\n' "$output" | busybox grep -Fq '"error":"VERSION_MISMATCH"'
}

verify_legacy_rejections() {
    reject_legacy_command status
    reject_legacy_command invoke grant:legacy inv:legacy
    reject_legacy_command invoke grant:revoked inv:revoked
    reject_legacy_command revoke grant:new
    emit legacy_guard '["status","active-replay","revoked-invoke","revoke-new"]'
}

migration_probe() {
    as_user busybox env PAOS_QEMU_MIGRATION_DB="$db" PAOS_QEMU_MIGRATION_MODE="$1" \
        /bin/paos-migration-probe --ignored --exact migration_tests::qemu_schema_migration --nocapture
}

run_database_upgrade() {
    case $phase in
        migration-seed|migration-return)
            read -r revision < /paos-legacy-revision
            test ! -e /bin/paos-locald
            emit build "\"$revision\""
            ;;
        migration-cut|migration-unchanged|migration-upgrade|migration-recover)
            test ! -e /paos-legacy-revision
            emit build '"current"'
            ;;
        *) return 1 ;;
    esac
    if [ "$phase" != migration-seed ] && [ "$phase" != migration-return ]; then
        emit_command before as_user paos "$db" status
    fi
    case $phase in
        migration-seed)
            busybox mkdir /state/paos
            busybox chown 65534:65534 /state/paos
            as_user paos "$db" init
            as_user paos "$db" grant grant:legacy 600 1
            emit_command legacy_receipt legacy_receipt
            as_user paos "$db" grant grant:revoked 600 1
            as_user paos "$db" revoke grant:revoked
            ;;
        migration-cut)
            emit_command audit as_user paos "$db" audit 0 30
            migration_probe hold-commit
            return 1
            ;;
        migration-unchanged)
            migration_probe check-legacy
            ;;
        migration-upgrade)
            start_daemon
            emit_command legacy_receipt legacy_receipt
            emit_revoked grant:revoked inv:revoked
            as_user paos "$db" grant grant:new 600 1
            as_user paos-locald prepare "$db" run:new
            emit_command current_receipt daemon_receipt
            stop_daemon
            ;;
        migration-return)
            verify_legacy_rejections
            return 0
            ;;
        migration-recover)
            start_daemon
            as_user paos "$db" revoke grant:legacy
            emit_revoked grant:legacy inv:legacy
            emit_command current_receipt daemon_receipt
            stop_daemon
            ;;
    esac
    emit_command audit as_user paos "$db" audit 0 30
    emit_command after as_user paos "$db" status
}
