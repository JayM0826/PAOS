//! Live resources for one statically linked, trusted service deployment.
//! 为一个受信的静态链接服务实例管理运行资源。
use super::registry::{self, Command as Service};
use super::tasks::{self, Command as Task};
use super::{id, Error, Result, Step, System};
use rusqlite::{Connection, TransactionBehavior};
use std::panic::{catch_unwind, AssertUnwindSafe};

/// A bounded local operation. Its destructor must release its resources without panicking.
/// 有界本地操作。析构时须释放资源且不得引发异常。
pub trait Handler: Sized {
    const CAPABILITY: &'static str;
    fn open() -> Result<Self>;
    fn call(&mut self, step: &Step) -> Result<String>;
}

/// Exclusive in-process supervisor. Issue grants and submit work through a separate
/// trusted Core connection to the same domain.
/// 进程内独立监管一个实例。授权和任务提交使用同域的另一条受信核心连接。
pub struct Host<'a, H: Handler> {
    system: &'a mut System,
    service: String,
    device: String,
    live: Option<(i64, H)>,
}

fn binding(
    db: &Connection,
    service: &str,
    device: &str,
    capability: &str,
    state: &str,
) -> Result<()> {
    let allowed: bool = db.query_row(
        "SELECT EXISTS(SELECT 1 FROM services s JOIN principals p ON p.id=s.device
         WHERE s.id=?1 AND s.device=?2 AND s.capability=?3 AND s.state=?4
         AND p.kind='device' AND p.active=1)",
        [service, device, capability, state],
        |r| r.get(0),
    )?;
    if !allowed {
        return Err(Error::Denied);
    }
    Ok(())
}

// Prevent a stale host from invoking or stopping a subsequent activation.
// 旧宿主不得调用或停掉之后启动的新实例。
fn activation(db: &Connection, service: &str) -> Result<i64> {
    db.query_row(
        "SELECT seq FROM events WHERE subject=?1 AND kind IN ('start_service','recover_service')
         ORDER BY seq DESC LIMIT 1",
        [service],
        |r| r.get(0),
    )
    .map_err(Into::into)
}

fn current(db: &Connection, service: &str, epoch: i64) -> Result<()> {
    if activation(db, service)? != epoch {
        return Err(Error::Conflict);
    }
    Ok(())
}

impl<'a, H: Handler> Host<'a, H> {
    pub fn new(system: &'a mut System, service: &str, device: &str) -> Result<Self> {
        if system.read_only {
            return Err(Error::Denied);
        }
        for key in [service, device, H::CAPABILITY] {
            id(key)?;
        }
        Ok(Self {
            system,
            service: service.to_owned(),
            device: device.to_owned(),
            live: None,
        })
    }

    pub fn start(&mut self) -> Result<()> {
        self.activate(false)
    }

    pub fn recover(&mut self) -> Result<()> {
        self.activate(true)
    }

    fn activate(&mut self, recover: bool) -> Result<()> {
        if self.live.is_some() {
            return Err(Error::Conflict);
        }
        let state = if recover { "FAILED" } else { "STOPPED" };
        binding(
            &self.system.db,
            &self.service,
            &self.device,
            H::CAPABILITY,
            state,
        )?;
        // Open without a SQL lock. A failed race drops the provisional resource.
        // 打开资源时不持有数据库锁，若并发竞争失败则丢弃临时资源。
        let resource = catch_unwind(H::open).map_err(|_| Error::Conflict)??;
        let tx = self
            .system
            .db
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        binding(&tx, &self.service, &self.device, H::CAPABILITY, state)?;
        let id = self.service.clone();
        registry::apply(
            &tx,
            if recover {
                Service::RecoverService { id }
            } else {
                Service::StartService { id }
            },
        )?;
        let epoch = activation(&tx, &self.service)?;
        tx.commit()?;
        self.live = Some((epoch, resource));
        Ok(())
    }

    pub fn stop(&mut self) -> Result<()> {
        self.deactivate(false)
    }

    pub fn uninstall(&mut self) -> Result<()> {
        self.deactivate(true)
    }

    fn deactivate(&mut self, uninstall: bool) -> Result<()> {
        let tx = self
            .system
            .db
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        if let Some((epoch, _)) = &self.live {
            current(&tx, &self.service, *epoch)?;
            registry::apply(
                &tx,
                Service::StopService {
                    id: self.service.clone(),
                },
            )?;
        } else if !uninstall {
            return Err(Error::Conflict);
        }
        if uninstall {
            // An inactive host may only uninstall the deployment it is bound to.
            // 未启动的宿主也只能卸载自身绑定的实例。
            let matches: bool = tx.query_row(
                "SELECT EXISTS(SELECT 1 FROM services WHERE id=? AND device=? AND capability=?)",
                [&self.service, &self.device, H::CAPABILITY],
                |r| r.get(0),
            )?;
            if !matches {
                return Err(Error::Denied);
            }
            registry::apply(
                &tx,
                Service::Uninstall {
                    id: self.service.clone(),
                },
            )?;
        }
        tx.commit()?;
        self.live = None;
        Ok(())
    }

    /// Leave unrelated queue heads for their own workers. / 队首属于其他服务时不领取。
    pub fn run_one(&mut self) -> Result<bool> {
        let (epoch, handler) = self.live.as_mut().ok_or(Error::Denied)?;
        let tx = self
            .system
            .db
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        binding(&tx, &self.service, &self.device, H::CAPABILITY, "RUNNING")?;
        current(&tx, &self.service, *epoch)?;
        let Some(task) = tasks::next_ready(&tx)? else {
            return Ok(false);
        };
        let claim = tasks::apply(&tx, Task::Claim { id: task.clone() })?;
        if claim["service"] != self.service {
            return Ok(false);
        } // Roll back. / 回滚。
        let index = claim["index"].as_i64().ok_or(Error::Corrupt)?;
        let step = Step {
            task,
            index,
            service: self.service.clone(),
        };
        tx.commit()?;

        if let Err(error) = tasks::check(&self.system.db, &step.task, index) {
            self.interrupt(step, false)?;
            return Err(error);
        }
        // Discard a panicking handler even if the database becomes unavailable.
        // 回调异常时即使数据库不可用也不得复用故障实例。
        let result = catch_unwind(AssertUnwindSafe(|| handler.call(&step)))
            .map_err(|_| Error::Conflict)
            .and_then(|v| v)
            .and_then(|text| {
                if text.len() <= 1024 {
                    Ok(text)
                } else {
                    Err(Error::Invalid)
                }
            });
        let result = match result {
            Ok(result) => result,
            Err(error) => {
                self.interrupt(step, true)?;
                return Err(error);
            }
        };
        let finish = (|| -> Result<()> {
            let tx = self
                .system
                .db
                .transaction_with_behavior(TransactionBehavior::Immediate)?;
            tasks::apply(
                &tx,
                Task::Finish {
                    id: step.task.clone(),
                    index,
                    result,
                },
            )?;
            tx.commit()?;
            Ok(())
        })();
        if let Err(error) = finish {
            self.interrupt(step, false)?;
            return Err(error);
        }
        Ok(true)
    }

    fn interrupt(&mut self, step: Step, fault: bool) -> Result<()> {
        let failed = if fault { self.live.take() } else { None };
        let tx = self
            .system
            .db
            .transaction_with_behavior(TransactionBehavior::Immediate)?;
        // External stop and task resolution are independent. A stale transition in
        // either domain must not roll back cleanup of the other.
        // 服务停止与任务终结可独立发生，任一状态已更新都不应回滚另一项清理。
        let in_flight: bool = tx.query_row(
            "SELECT EXISTS(SELECT 1 FROM tasks WHERE id=? AND next=? AND state='RUNNING')",
            (&step.task, step.index),
            |r| r.get(0),
        )?;
        if in_flight {
            tasks::apply(
                &tx,
                Task::Interrupt {
                    id: step.task,
                    index: Some(step.index),
                },
            )?;
        }
        if let Some((epoch, _)) = &failed {
            let active: bool = tx.query_row(
                "SELECT EXISTS(SELECT 1 FROM services WHERE id=? AND state='RUNNING')",
                [&self.service],
                |r| r.get(0),
            )?;
            if active && activation(&tx, &self.service)? == *epoch {
                registry::apply(
                    &tx,
                    Service::FailService {
                        id: self.service.clone(),
                    },
                )?;
            }
        }
        tx.commit()?;
        Ok(())
    }
}

impl<H: Handler> Drop for Host<'_, H> {
    fn drop(&mut self) {
        if self.live.is_some() {
            let _ = self.stop();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::{json, Value};
    use std::cell::Cell;

    thread_local! {
        static LIVE: Cell<usize> = const { Cell::new(0) };
    }

    // One real local operation on an owned data buffer. / 实例自有缓冲区上的本地操作。
    struct Median(Vec<i32>);
    impl Handler for Median {
        const CAPABILITY: &'static str = "stats.median";
        fn open() -> Result<Self> {
            LIVE.set(LIVE.get() + 1);
            Ok(Self(vec![19, 7, 3, 11, 23]))
        }
        fn call(&mut self, step: &Step) -> Result<String> {
            match step.task.as_str() {
                "panic" => panic!("handler test"),
                "error" => return Err(Error::Conflict),
                _ => {}
            }
            self.0.sort_unstable();
            Ok(self.0[self.0.len() / 2].to_string())
        }
    }
    impl Drop for Median {
        fn drop(&mut self) {
            LIVE.set(LIVE.get() - 1);
        }
    }

    fn cmd(db: &mut System, value: Value) -> Value {
        db.execute_json(&value.to_string()).unwrap()
    }

    fn setup() -> System {
        let mut db = System::memory().unwrap();
        cmd(&mut db, json!({"op":"enroll","id":"user","kind":"user"}));
        cmd(&mut db, json!({"op":"enroll","id":"dev","kind":"device"}));
        for service in ["stats", "other"] {
            cmd(
                &mut db,
                json!({"op":"register","id":service,"device":"dev","capability":"stats.median"}),
            );
        }
        db
    }

    fn submit(db: &mut System, task: &str, service: &str) {
        cmd(
            db,
            json!({"op":"grant","id":task,"actor":"user","task":task,"service":service}),
        );
        cmd(
            db,
            json!({"op":"submit","id":task,"actor":"user","priority":1,"steps":[{"service":service,"grant":task}]}),
        );
    }

    fn state(db: &mut System) -> Value {
        cmd(db, json!({"op":"list_services"}))["services"][1]["state"].clone()
    }

    #[test]
    fn real_resource_start_stop_and_tombstone() {
        let mut db = setup();
        let mut host = Host::<Median>::new(&mut db, "stats", "dev").unwrap();
        host.start().unwrap();
        assert!(host.start().is_err());
        assert_eq!(LIVE.get(), 1);
        submit(host.system, "old", "stats");
        host.stop().unwrap();
        assert_eq!(LIVE.get(), 0);
        assert_eq!(state(host.system), "STOPPED");
        assert!(host.run_one().is_err());
        host.start().unwrap();
        assert!(!host.run_one().unwrap());
        submit(host.system, "new", "stats");
        assert!(host.run_one().unwrap());
        assert_eq!(
            cmd(host.system, json!({"op":"inspect","id":"new"}))["result"],
            "11"
        );
        host.uninstall().unwrap();
        assert_eq!(LIVE.get(), 0);
        assert_eq!(state(host.system), "UNINSTALLED");
        assert!(host.start().is_err());
        assert!(host.recover().is_err());
        assert_eq!(
            cmd(host.system, json!({"op":"inspect","id":"new"}))["result"],
            "11"
        );
    }

    #[test]
    fn failed_handler_requires_new_resource_and_permission() {
        for fault in ["error", "panic"] {
            let mut db = setup();
            let mut host = Host::<Median>::new(&mut db, "stats", "dev").unwrap();
            host.start().unwrap();
            submit(host.system, fault, "stats");
            submit(host.system, "pending", "stats");
            assert!(host.run_one().is_err());
            assert_eq!(LIVE.get(), 0);
            assert_eq!(state(host.system), "FAILED");
            assert_eq!(
                cmd(host.system, json!({"op":"inspect","id":fault}))["state"],
                "UNKNOWN"
            );
            assert!(host.start().is_err());
            host.recover().unwrap();
            assert_eq!(LIVE.get(), 1);
            assert!(!host.run_one().unwrap());
            submit(host.system, "new", "stats");
            assert!(host.run_one().unwrap());
            drop(host);
            assert_eq!(LIVE.get(), 0);
            assert_eq!(state(&mut db), "STOPPED");
        }
    }

    #[test]
    fn fault_after_external_stop_still_resolves_claim() {
        for restart in [false, true] {
            let mut db = setup();
            let mut host = Host::<Median>::new(&mut db, "stats", "dev").unwrap();
            host.start().unwrap();
            submit(host.system, "work", "stats");
            let (task, claim) = host.system.claim_next().unwrap().unwrap();
            let step = Step {
                task,
                index: claim["index"].as_i64().unwrap(),
                service: "stats".into(),
            };
            cmd(host.system, json!({"op":"stop_service","id":"stats"}));
            if restart {
                cmd(host.system, json!({"op":"start_service","id":"stats"}));
            }
            host.interrupt(step, true).unwrap();
            assert_eq!(LIVE.get(), 0);
            assert_eq!(
                cmd(host.system, json!({"op":"inspect","id":"work"}))["state"],
                "UNKNOWN"
            );
            assert_eq!(
                state(host.system),
                if restart { "RUNNING" } else { "STOPPED" }
            );
        }
    }

    #[test]
    fn fault_after_external_interrupt_still_fails_service() {
        let mut db = setup();
        let mut host = Host::<Median>::new(&mut db, "stats", "dev").unwrap();
        host.start().unwrap();
        submit(host.system, "work", "stats");
        let (task, claim) = host.system.claim_next().unwrap().unwrap();
        let step = Step {
            task,
            index: claim["index"].as_i64().unwrap(),
            service: "stats".into(),
        };
        cmd(
            host.system,
            json!({"op":"interrupt","id":"work", "index":step.index}),
        );
        host.interrupt(step, true).unwrap();
        assert_eq!(LIVE.get(), 0);
        assert_eq!(state(host.system), "FAILED");
        host.recover().unwrap();
        assert_eq!(LIVE.get(), 1);
    }

    #[test]
    fn other_queue_head_stays_claimable() {
        let mut db = setup();
        cmd(&mut db, json!({"op":"start_service","id":"other"}));
        submit(&mut db, "first", "other");
        let mut host = Host::<Median>::new(&mut db, "stats", "dev").unwrap();
        host.start().unwrap();
        assert!(!host.run_one().unwrap());
        assert_eq!(host.system.claim_next().unwrap().unwrap().0, "first");
    }

    #[test]
    fn stale_instance_cannot_control_replacement() {
        let mut db = setup();
        let mut host = Host::<Median>::new(&mut db, "stats", "dev").unwrap();
        host.start().unwrap();
        cmd(host.system, json!({"op":"stop_service","id":"stats"}));
        cmd(host.system, json!({"op":"start_service","id":"stats"}));
        submit(host.system, "later", "stats");
        assert!(host.run_one().is_err());
        assert!(host.uninstall().is_err());
        drop(host);
        assert_eq!(LIVE.get(), 0);
        assert_eq!(state(&mut db), "RUNNING");
        assert_eq!(db.claim_next().unwrap().unwrap().0, "later");
    }

    #[test]
    fn wrong_device_and_read_only_are_denied() {
        let mut db = setup();
        let mut host = Host::<Median>::new(&mut db, "stats", "foreign").unwrap();
        assert!(host.start().is_err());
        assert!(host.uninstall().is_err());
        assert_eq!(LIVE.get(), 0);
        drop(host);
        db.read_only = true;
        assert!(Host::<Median>::new(&mut db, "stats", "dev").is_err());
    }
}
