# Local Core scheduler / 本地核心调度器

[Implementation and tests / 实现与测试](../crates/paos-core/src/system/scheduler.rs) · [Task state / 任务状态](../crates/paos-core/src/system/tasks.rs) · [Batches 61–65 / 研发路线](../management/INTEGRATION-46-65.md)

## Calling the pool / 使用线程池

In a trusted Linux caller, prepare a private Core database. Enroll an actor and device, register and start the services, grant each step its own task-scoped permission, and submit one or more tasks. The caller supplies a Rust closure with a closed set of local operations. Map each service ID to reviewed code and deny unknown services. Do not execute a service ID as a command or load a plug-in from it.

在受信的 Linux 调用方中准备私有核心数据库。登记用户与设备，注册并启动服务，给每个步骤单独授予限定该任务的权限，再提交一个或多个任务。调用方提供仅含已审核本地操作的 Rust 闭包。服务标识只用于匹配已有操作，未知服务须拒绝，禁止将其当成命令执行或据此加载插件。

```rust
use paos_core::system::{drain_bound, Error, Result};
use std::path::Path;

fn sample(path: &Path, owner: &str) -> Result<usize> {
    drain_bound(path, owner, 2, 16, |step| match step.service.as_str() {
        "cpu.parallelism" => std::thread::available_parallelism()
            .map(|n| n.get().to_string())
            .map_err(|_| Error::Exhausted),
        _ => Err(Error::Denied),
    })
}
```

Use `drain` for databases with the default owner `local`. For other databases, `drain_bound` verifies the expected owner when each worker opens its connection. The caller is responsible for authenticating the operator. An owner string alone cannot establish identity. The worker count applies to one call and ranges from 1 to 16. The step limit ranges from 1 to 4,096 and applies across the entire pool. These are local execution limits, independent of the engineering team size.

默认归属为 `local` 的数据库可用 `drain`。其他数据库使用 `drain_bound`，各工作线程打开连接时核验预期归属。调用方负责确认操作者身份，归属字符串本身不能证明身份。每次调用可选 1 至 16 个工作线程，全池共享 1 至 4,096 步的上限。这些是本地执行限制，与研发团队规模无关。

## Execution and recovery / 执行与恢复

- Each worker takes the highest-priority eligible step in an immediate transaction. Equal priorities follow task insertion order. Different tasks may overlap. One task has at most one running step. The pool rechecks authorization after claiming and before the callback. It holds neither the pool lock nor a SQL transaction during the callback. Completion checks authority again. / 每个线程在写事务中领取最高优先级的合格步骤，同优先级按任务加入顺序处理。不同任务可以重叠执行，同一任务至多一个步骤在执行。领取后、进入回调前再次检查授权，回调期间不持有池锁和数据库事务，提交时再次核验权限。
- A successful call returns the number of steps committed by that pool. Workers stop when no eligible task is available or the call budget is exhausted. Ready work can be picked up by a later call. This API does not poll continuously. / 成功时返回本次调用提交的步骤数。无可领取任务或步数用尽时停止。后续调用可继续处理剩余的就绪步骤，无需持续轮询。
- An error, unwinding panic, oversized result or failed completion triggers an indexed interruption attempt. If the same step is still running and the interrupt commits, the task becomes `UNKNOWN`. A stale worker cannot interrupt a subsequent step. After a worker reports failure, the pool stops making new claims and waits for workers already dispatched. Earlier commits remain valid. A process crash or database failure can leave a step `RUNNING`. Inspect and reconcile before any further action. Neither state is reissued automatically. / 回调错误、可展开的异常、结果超长或提交失败均尝试按步骤编号中断。该步骤仍在运行且中断提交成功时，任务进入 `UNKNOWN`。过期工作线程无法中断后续步骤。收到失败通知后，线程池停止领取新步骤，等待已派发线程退出。先前提交仍有效。进程崩溃或数据库故障可能留下 `RUNNING`，需先核对再处理。这两种状态均不会自动重发。
- The callback must bound its own duration, output and resource use. A slow callback can delay the caller. Use only trusted local operations. The implementation covers the local priority and concurrency subset of REQ-017. Calendar triggers, preemption, isolation of arbitrary code, distributed execution leases and exactly-once external effects remain outside this test. / 回调须自行限制耗时、输出和资源使用，慢回调会延迟调用方。仅限受信的本地操作。当前覆盖 REQ-017 的本地优先级与并发部分。日历触发、抢占、任意代码隔离、分布式执行租约和外部操作恰好一次均不在此测试范围内。

## Verification / 验证

```sh
cargo test --locked -p paos-core --lib system::scheduler
```

The overlap test requires two different tasks to reach a timed rendezvous before either callback can complete. Additional tests cover shared limits, reopening, stale workers, owner mismatch, revocation, panic and failed receipts. A pass shows actual overlap in one process. It provides no throughput guarantee or formal CTS verdict.

并发测试要求两个不同任务在任一回调结束前到达限时同步点。另测共享步数上限、重开数据库、过期线程、归属不符、撤权、异常和回执失败。通过表示单进程内实际重叠运行，不承诺吞吐量，也不产生正式 CTS 结论。
