use super::*;
use std::io::{self, Write};
use std::sync::{
    atomic::{AtomicBool, Ordering},
    Arc,
};

fn has_bindings(conn: &Connection) -> bool {
    conn.query_row(
        "SELECT EXISTS(SELECT 1 FROM sqlite_schema
                       WHERE name='local_invocation_bindings' AND type='table')",
        [],
        |row| row.get(0),
    )
    .unwrap()
}

fn has_event_tables(conn: &Connection) -> bool {
    conn.query_row(
        "SELECT count(*)=2 FROM sqlite_schema
         WHERE type='table' AND name IN ('event_streams','lifecycle_events')",
        [],
        |row| row.get(0),
    )
    .unwrap()
}

#[test]
#[ignore = "needs the disposable historical database and QEMU power-cut fixture"]
fn qemu_schema_migration() {
    let path = std::env::var_os("PAOS_QEMU_MIGRATION_DB").expect("missing fixture database");
    let path = Path::new(&path);
    match std::env::var("PAOS_QEMU_MIGRATION_MODE").as_deref() {
        Ok("check-legacy") => {
            let reader = open_pilot_read_only(path).unwrap();
            assert!(
                !has_bindings(&reader),
                "an uncommitted table survived the cut"
            );
            assert!(
                !has_event_tables(&reader),
                "uncommitted lifecycle journal survived the cut"
            );
            println!("\nPAOS_MIGRATION_LEGACY_SCHEMA");
        }
        Ok("hold-commit") => {
            let flags = OpenFlags::default() - OpenFlags::SQLITE_OPEN_CREATE;
            let mut conn = Connection::open_with_flags(path, flags).unwrap();
            assert!(
                !has_bindings(&conn),
                "fixture must use the historical schema"
            );
            assert!(
                !has_event_tables(&conn),
                "fixture must predate the lifecycle journal"
            );
            let armed = Arc::new(AtomicBool::new(false));
            let pause_at_commit = Arc::clone(&armed);
            conn.commit_hook(Some(move || {
                if !pause_at_commit.load(Ordering::Relaxed) {
                    return false;
                }
                println!("\nPAOS_MIGRATION_COMMIT_PENDING");
                io::stdout().flush().unwrap();
                // QEMU is killed by the host while this callback is paused.
                thread::sleep(Duration::from_secs(130));
                true
            }))
            .unwrap();
            let tx = prepare_store(&mut conn, false, false).unwrap();
            assert!(has_bindings(&tx), "migration did not stage the new table");
            assert!(has_event_tables(&tx), "migration did not stage the journal");
            let (stream_count, fake_event_count, complete_stream_count): (i64, i64, i64) = tx
                .query_row(
                    "SELECT (SELECT count(*) FROM event_streams),
                            (SELECT count(*) FROM lifecycle_events),
                            (SELECT count(*) FROM event_streams WHERE history_complete<>0 OR last_sequence<>0)",
                    [],
                    |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
                )
                .unwrap();
            let run_count: i64 = tx
                .query_row("SELECT count(*) FROM runs", [], |row| row.get(0))
                .unwrap();
            assert_eq!(stream_count, run_count);
            assert_eq!(fake_event_count, 0, "migration fabricated old events");
            assert_eq!(
                complete_stream_count, 0,
                "legacy run history must be incomplete"
            );
            let reader = open_pilot_read_only(path).unwrap();
            assert!(
                !has_bindings(&reader),
                "staged schema escaped the transaction"
            );
            assert!(
                !has_event_tables(&reader),
                "staged event schema escaped the transaction"
            );
            drop(reader);
            armed.store(true, Ordering::Relaxed);
            let result = tx.commit();
            panic!("migration writer escaped the planned power cut: {result:?}");
        }
        _ => panic!("invalid QEMU migration probe mode"),
    }
}
