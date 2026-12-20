//! A bounded pool for trusted local operations. / 受信本地操作的有界线程池。
use super::{Error, Result, System};
use serde_json::{json, Value};
use std::panic::{catch_unwind, RefUnwindSafe};
use std::path::Path;
use std::sync::Mutex;
use std::thread;

/// A durable claim, never an instruction to load code from a service name.
/// 已持久化的派发记录。服务名不能用来加载代码。
#[derive(Debug)]
pub struct Step {
    pub task: String,
    pub index: i64,
    pub service: String,
}

fn perform(
    system: &mut System,
    task: String,
    claim: Value,
    handle: &(impl Fn(&Step) -> Result<String> + RefUnwindSafe),
) -> Result<()> {
    let index = claim["index"].as_i64().ok_or(Error::Corrupt)?;
    let step = Step {
        task,
        index,
        service: claim["service"].as_str().ok_or(Error::Corrupt)?.to_owned(),
    };
    let mut attempt = || -> Result<()> {
        system.execute_json(&json!({"op":"check", "id":step.task, "index":index}).to_string())?;
        let result = catch_unwind(|| handle(&step)).map_err(|_| Error::Conflict)??;
        if result.len() > 1024 {
            return Err(Error::Invalid);
        }
        system.execute_json(
            &json!({"op":"finish","id":step.task,"index":index,"result":result}).to_string(),
        )?;
        Ok(())
    };
    if let Err(error) = attempt() {
        // Never interrupt a successor if another caller already completed our step.
        // 别的调用者若已提交本步，不得中断后继步骤。
        system.execute_json(&json!({"op":"interrupt","id":step.task,"index":index}).to_string())?;
        return Err(error);
    }
    Ok(())
}

/// Run up to `max_steps` local steps with independent SQLite connections.
/// Returns the number of committed steps. On error inspect the database for
/// partial progress. A trusted callback must bound its own time and resources.
/// 使用独立连接并发执行本地步骤。返回提交步数，失败时须另查已提交进度。
/// 回调限于可信代码，须自行限制耗时和资源。
pub fn drain(
    path: &Path,
    workers: usize,
    max_steps: usize,
    handle: impl Fn(&Step) -> Result<String> + Sync + RefUnwindSafe,
) -> Result<usize> {
    drain_bound(path, "local", workers, max_steps, handle)
}

/// Same limits as [drain], with an explicit expected owner for every worker.
/// 与 [drain] 采用相同限制，每个工作线程均核验指定的数据库归属。
pub fn drain_bound(
    path: &Path,
    owner: &str,
    workers: usize,
    max_steps: usize,
    handle: impl Fn(&Step) -> Result<String> + Sync + RefUnwindSafe,
) -> Result<usize> {
    if !(1..=16).contains(&workers) || !(1..=4096).contains(&max_steps) {
        return Err(Error::Invalid);
    }
    let remaining = Mutex::new(max_steps);
    let work = || -> Result<usize> {
        let mut system = System::open_bound(path, false, owner)?;
        let mut finished = 0;
        loop {
            // Only the claim consumes a shared slot. Release both the pool lock
            // and the SQL transaction before entering the callback.
            // 仅领取占用共享名额，进入回调前释放池锁并结束 SQL 事务。
            let (task, claim) = {
                let mut slots = remaining.lock().map_err(|_| Error::Conflict)?;
                if *slots == 0 {
                    break;
                }
                let Some(job) = system.claim_next()? else {
                    break;
                };
                *slots -= 1;
                job
            };
            perform(&mut system, task, claim, &handle)?;
            finished += 1;
        }
        Ok(finished)
    };
    let stop = || {
        if let Ok(mut slots) = remaining.lock() {
            *slots = 0;
        }
    };
    thread::scope(|scope| {
        let mut pool = Vec::new();
        for _ in 0..workers.min(max_steps) {
            let thread = thread::Builder::new()
                .spawn_scoped(scope, || {
                    let outcome = work();
                    if outcome.is_err() {
                        stop();
                    }
                    outcome
                })
                .map_err(|_| {
                    stop();
                    Error::Exhausted
                })?;
            pool.push(thread);
        }
        pool.into_iter()
            .map(|thread| thread.join().unwrap_or(Err(Error::Conflict)))
            .sum()
    })
}

#[cfg(all(test, target_os = "linux"))]
mod tests {
    use super::*;
    use std::fs;
    use std::os::unix::fs::DirBuilderExt;
    use std::path::PathBuf;
    use std::sync::atomic::{AtomicUsize, Ordering::SeqCst};
    use std::sync::Condvar;
    use std::time::Duration;

    struct Scratch(PathBuf);

    impl Drop for Scratch {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    fn run(db: &mut System, request: Value) -> Value {
        db.execute_json(&request.to_string()).unwrap()
    }

    impl Scratch {
        fn new() -> Self {
            static SERIAL: AtomicUsize = AtomicUsize::new(0);
            let root = std::env::temp_dir().join(format!(
                "paos-pool-{}-{}",
                std::process::id(),
                SERIAL.fetch_add(1, SeqCst)
            ));
            fs::DirBuilder::new().mode(0o700).create(&root).unwrap();
            let scratch = Self(root);
            let mut db = System::create(&scratch.path()).unwrap();
            run(
                &mut db,
                json!({"op":"enroll","id":"operator","kind":"user"}),
            );
            run(&mut db, json!({"op":"enroll","id":"host","kind":"device"}));
            for service in ["read", "aggregate"] {
                run(
                    &mut db,
                    json!({"op":"register","id":service,"device":"host","capability":format!("cap:{service}")}),
                );
                run(&mut db, json!({"op":"start_service","id":service}));
            }
            scratch
        }

        fn path(&self) -> PathBuf {
            self.0.join("pool.db")
        }

        fn open(&self) -> System {
            System::open(&self.path(), false).unwrap()
        }

        fn submit(&self, name: &str, priority: u8, services: &[&str]) {
            let mut db = self.open();
            let mut steps = Vec::new();
            for (idx, service) in services.iter().enumerate() {
                let grant = format!("grant:{name}:{idx}");
                run(
                    &mut db,
                    json!({"op":"grant","id":grant,"actor":"operator","task":name,"service":service}),
                );
                steps.push(json!({"service":service,"grant":grant}));
            }
            run(
                &mut db,
                json!({"op":"submit","id":name,"actor":"operator","steps":steps,"priority":priority}),
            );
        }

        fn inspect(&self, name: &str) -> Value {
            run(&mut self.open(), json!({"op":"inspect","id":name}))
        }
    }

    #[test]
    fn overlaps_two_callbacks_without_holding_a_transaction() {
        let scratch = Scratch::new();
        for task in ["alpha", "beta"] {
            scratch.submit(task, 2, &["read"]);
        }
        let calls = AtomicUsize::new(0);
        let barrier = (Mutex::new(Vec::new()), Condvar::new());
        let finished = drain(&scratch.path(), 2, 2, |step| {
            calls.fetch_add(1, SeqCst);
            // A timed rendezvous detects serial execution without relying on a speedup.
            // 限时同步检验重叠执行，不依赖运行速度。
            let mut started = barrier.0.lock().unwrap();
            started.push(step.task.clone());
            barrier.1.notify_all();
            let (started, _) = barrier
                .1
                .wait_timeout_while(started, Duration::from_secs(10), |ids| ids.len() < 2)
                .unwrap();
            if started.len() != 2 || started[0] == started[1] {
                return Err(Error::Conflict);
            }
            Ok(format!("ok-{}", step.task))
        });
        assert_eq!(finished.unwrap(), 2);
        assert_eq!(calls.load(SeqCst), 2);
        for task in ["alpha", "beta"] {
            assert_eq!(scratch.inspect(task)["result"], format!("ok-{task}"));
        }
    }

    #[test]
    fn global_step_limit_preserves_later_work_across_reopen() {
        let scratch = Scratch::new();
        scratch.submit("low", 0, &["read"]);
        scratch.submit("high", 9, &["read", "aggregate"]);
        scratch.submit("equal", 9, &["aggregate"]);
        let log = Mutex::new(Vec::new());
        let record = |step: &Step| {
            log.lock()
                .unwrap()
                .push((step.task.clone(), step.index, step.service.clone()));
            Ok("ok".to_owned())
        };
        assert_eq!(drain(&scratch.path(), 4, 1, record).unwrap(), 1);
        assert_eq!(scratch.inspect("high")["next"], 1);
        assert_eq!(log.lock().unwrap()[0], ("high".into(), 0, "read".into()));
        assert_eq!(drain(&scratch.path(), 4, 2, record).unwrap(), 2);
        for name in ["high", "equal"] {
            assert_eq!(scratch.inspect(name)["state"], "DONE");
        }
        assert_eq!(scratch.inspect("low")["state"], "READY");
        assert_eq!(drain(&scratch.path(), 1, 32, record).unwrap(), 1);
        assert_eq!(drain(&scratch.path(), 2, 3, record).unwrap(), 0);
        assert_eq!(log.lock().unwrap().len(), 4);
    }

    #[test]
    fn failed_step_is_unknown_and_never_reissued() {
        let scratch = Scratch::new();
        scratch.submit("job", 5, &["read", "aggregate"]);
        let calls = AtomicUsize::new(0);
        let fail = |step: &Step| {
            let count = calls.fetch_add(1, SeqCst);
            assert_eq!(step.index, count as i64);
            if count == 0 {
                Ok("part".into())
            } else {
                Err(Error::Denied)
            }
        };
        assert!(matches!(
            drain(&scratch.path(), 2, 6, fail),
            Err(Error::Denied)
        ));
        assert_eq!(scratch.inspect("job")["state"], "UNKNOWN");
        assert_eq!(drain(&scratch.path(), 2, 6, fail).unwrap(), 0);
        assert_eq!(calls.load(SeqCst), 2);
    }

    #[test]
    fn external_revocation_during_handler_denies_commit() {
        let scratch = Scratch::new();
        scratch.submit("one", 0, &["read"]);
        let outcome = drain(&scratch.path(), 1, 1, |_| {
            run(
                &mut scratch.open(),
                json!({"op":"revoke","id":"grant:one:0"}),
            );
            Ok("rejected".into())
        });
        assert!(outcome.is_err());
        assert_eq!(scratch.inspect("one")["state"], "UNKNOWN");
    }

    #[test]
    fn stale_worker_cannot_interrupt_successor() {
        let scratch = Scratch::new();
        scratch.submit("one", 0, &["read", "aggregate"]);
        let outcome = drain(&scratch.path(), 1, 1, |_| {
            let mut db = scratch.open();
            run(
                &mut db,
                json!({"op":"finish","id":"one","index":0,"result":"complete"}),
            );
            run(&mut db, json!({"op":"claim","id":"one"}));
            Err(Error::Conflict)
        });
        assert!(outcome.is_err());
        assert_eq!(scratch.inspect("one")["state"], "RUNNING");
        run(
            &mut scratch.open(),
            json!({"op":"check","id":"one","index":1}),
        );
    }

    #[test]
    fn panic_and_invalid_output_do_not_publish_success() {
        for panics in [false, true] {
            let scratch = Scratch::new();
            scratch.submit("one", 7, &["read"]);
            let outcome = drain(&scratch.path(), 1, 2, |_| {
                assert!(!panics, "injected handler failure");
                Ok("x".repeat(1025))
            });
            assert!(outcome.is_err());
            assert_eq!(scratch.inspect("one")["state"], "UNKNOWN");
        }
    }

    #[test]
    fn foreign_owner_cannot_claim() {
        let scratch = Scratch::new();
        scratch.submit("one", 1, &["read"]);
        assert!(matches!(
            drain_bound(&scratch.path(), "other", 2, 4, |_| unreachable!()),
            Err(Error::Denied)
        ));
        assert_eq!(scratch.inspect("one")["state"], "READY");
        assert_eq!(
            drain_bound(&scratch.path(), "local", 2, 4, |_| Ok("ok".into())).unwrap(),
            1
        );
    }

    #[test]
    fn invalid_limits_claim_nothing() {
        let scratch = Scratch::new();
        scratch.submit("one", 1, &["read"]);
        for (workers, steps) in [(0, 1), (17, 1), (1, 0), (1, 4097)] {
            assert!(matches!(
                drain(&scratch.path(), workers, steps, |_| unreachable!()),
                Err(Error::Invalid)
            ));
        }
        assert_eq!(scratch.inspect("one")["state"], "READY");
    }
}
