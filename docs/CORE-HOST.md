# Core 进程内服务生命周期 / In-process service lifecycle

## 中文

[Host 与 Handler](../crates/paos-core/src/system/host.rs) 让受信的 Rust 服务在
Core 进程中持有并释放实际资源。每个 `Host<H>` 独占一条可写的 `System` 连接，
绑定一个服务、一个设备及编译时确定的 `H::CAPABILITY`。管理方通过同域的另一条
受信连接注册服务、授予权限、提交任务。仅执行注册表命令不会加载代码。

1. `start()` 要求服务已注册并处于 `STOPPED`，设备有效且能力匹配。
   在数据库事务外调用 `H::open()`，随后在写事务内复核绑定，启动服务，
   记录启动事件序号。打开失败或竞争失败均不会发布这个实例。
2. `run_one()` 检查本次启动序号，按优先级及先进先出顺序领取一步。
   没有就绪任务或队首属于其他服务时返回 `Ok(false)`，队列不变。
   调用前复核授权，放开数据库写锁后调用 `H::call`，完成时再次校验授权及步骤序号。
   成功提交后返回 `Ok(true)`。回执上限为 1024 个 UTF-8 字节。
3. 回调返回错误、发生可展开的 panic 或回执过长时，丢弃故障实例。
   在同一事务中将仍在运行的原步骤标为 `UNKNOWN`，将仍在运行的原实例标为
   `FAILED` 并撤销相关授权。外部已终结的步骤、已停止的服务和新实例均保持原状态。
   `recover()` 仅从 `FAILED` 打开全新实例，须重新授权并提交新任务。
4. `stop()` 撤销授权并释放实例。`uninstall()` 可在同一事务内先停再卸载，
   保留 `UNINSTALLED` 记录和既有任务回执。显式停止可报告错误。
   宿主析构时仅尽力停止，数据库不可用时须核查未决状态，禁止自动重放。

本接口面向可自行限制执行时间、内存和副作用的受信本地函数。析构不得 panic。
它不隔离进程，不装载第三方代码，也无法强制中断阻塞、进程终止或撤销已发生的副作用。
[并行调度器](CORE-SCHEDULER.md) 是另一种领取入口，同一队列的消费方必须协调服务分工。

## English

[Host and Handler](../crates/paos-core/src/system/host.rs) let a trusted Rust service
own and release resources inside Core. Each `Host<H>` exclusively borrows one writable
`System` connection and binds a service, a device and a compile-time `H::CAPABILITY`.
The operator registers the service, grants access and submits tasks through a separate
trusted connection to the same domain. Registry commands alone load no code.

1. `start()` requires a registered `STOPPED` service, an active device and the matching
   capability. It calls `H::open()` outside the transaction, rechecks the binding in a
   write transaction, starts the service and records the activation event sequence.
   A failed open or lost race leaves this instance unpublished.
2. `run_one()` verifies the activation sequence and claims one step in priority and FIFO
   order. It returns `Ok(false)` without changing the queue when nothing is ready or
   the first task belongs to another service. It checks authority before calling
   `H::call` outside the write lock and checks authority and step index again on finish.
   A committed receipt yields `Ok(true)`. Receipts may contain up to 1024 UTF-8 bytes.
3. An error, unwinding panic or oversized receipt discards the handler. One transaction
   marks its still-running step `UNKNOWN` and its still-active service instance `FAILED`,
   revoking affected grants. Already resolved steps, stopped services and replacement
   instances retain their state. `recover()` opens a fresh instance only from `FAILED`.
   Grant new authority and submit fresh work.
4. `stop()` revokes grants and releases the instance. `uninstall()` can stop and remove
   the deployment in one transaction, preserving the `UNINSTALLED` record and prior
   receipts. Stop explicitly to observe errors. Drop attempts a best-effort stop.
   If storage fails, reconcile outstanding state without automatic replay.

Trusted local functions must bound their own time, memory and effects. Destructors must
never panic. There is no process isolation, third-party code loading, forced interruption
of blocked calls, protection from process aborts or rollback of external effects.
The [worker pool](CORE-SCHEDULER.md) can also claim work. Coordinate service ownership
among consumers of the same queue.

## 验证 / Verification

```sh
cargo test --locked -p paos-core --lib system::host::tests
```

测试实例在自有缓冲区中计算中位数 11，检查回执、资源释放、过期授权、故障恢复、
外部状态变更、卸载记录以及跨设备和只读拒绝。

The test handler computes a median of 11 in its own buffer. Tests cover receipts,
resource release, stale grants, fault recovery, concurrent state changes, uninstall
records, and denial for mismatched devices and read-only access.
