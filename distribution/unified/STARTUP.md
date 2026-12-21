# Full startup and assistant supervision / Full 启动与助理监管

The [unified guest](guest.py) starts the Desktop assistant after Core and
discovery. The [worker](../resident/assistant.py) must open the private
budget ledger, start its isolated HTTPS fixture and complete six verified
rating samples before acknowledging readiness with `R`. A decision uses
one `C` request and one `C` receipt. Every receipt requires the expected
balance. Only then may the Desktop use the result.

[统一来宾](guest.py)启动 Core 和发现服务后，再启动桌面助理。
[工作进程](../resident/assistant.py)必须打开私有预算账本、启动隔离 HTTPS
回环服务并通过六次评级核验，才可发回就绪字节 `R`。每次决策只发送一个
`C`，对应一个 `C` 回执。每次回执均须核对余额，核验通过后桌面才可使用结果。

## Diagnostics / 故障分类

Use `distribution.resident.assistant.failure_code(exc)` when recording an
assistant failure. It returns one fixed code for each exact exception type.
The worker exceptions inherit from `AssistantError` and `RuntimeError`.
Do not store arguments, exception text, tracebacks, paths or request data.
The existing startup reporter can distinguish the types by name. Callers
that catch errors internally must opt in to recording these codes.

记录助理故障时调用 `distribution.resident.assistant.failure_code(exc)`。
函数按异常的精确类型返回固定码。工作进程异常继承 `AssistantError` 和
`RuntimeError`。禁止记录参数、异常文本、堆栈、路径或请求内容。现有启动
报告已可按类型名称区分故障，内部捕获异常的调用方需另行接入固定码。

| Code / 故障码 | Type / 异常类型 | Observation / 观测结果 |
| --- | --- | --- |
| `ASSISTANT_LAUNCH` | `LaunchFailure` | Process creation failed / 创建进程失败 |
| `ASSISTANT_READY_TIMEOUT` | `ReadyTimeout` | No readiness reply within 90 s, child still running at the check / 90 秒内未就绪，检查时子进程仍在运行 |
| `ASSISTANT_DECISION_TIMEOUT` | `DecisionTimeout` | No decision reply within 35 s, child still running at the check / 35 秒内未收到决策回执，检查时子进程仍在运行 |
| `ASSISTANT_EXIT` | `WorkerExited` | Process unavailable, EOF or broken pipe without a known stage / 进程不可用、管道关闭或断开，无法确定阶段 |
| `ASSISTANT_EXIT_BOOK` | `BookExit` | Child preflight or ledger open, exit 20 / 子进程预检或打开账本时退出，状态 20 |
| `ASSISTANT_EXIT_FIXTURE` | `FixtureExit` | Fixture setup, exit 21 / 回环服务初始化时退出，状态 21 |
| `ASSISTANT_EXIT_RATING` | `RatingExit` | Rating or renewal, exit 22 / 首评或复评时退出，状态 22 |
| `ASSISTANT_EXIT_DECISION` | `DecisionExit` | Classification, exit 23 / 判定意图时退出，状态 23 |
| `ASSISTANT_RECEIPT` | `ReceiptMismatch` | Wrong byte or balance / 回执字节或余额不符 |
| `ASSISTANT_IO` | `WorkerIOFailure`, `BalanceFailure` | Supervisor communication, balance read or cleanup failed / 监管端通信、查账或清理失败 |
| `ASSISTANT_UNKNOWN` | Other / 其他 | Unrecognized, including subclasses outside the list / 未识别，含表外子类 |

All supervisor balance reads, including the one before launch, reject
unreadable, non-integer and out-of-range balances. `BalanceFailure` also
inherits from `ValueError` for compatibility. A failed preflight launches
no process and leaves the generation unchanged.

监管端每次查账均拒绝不可读、非整数或超出范围的余额，启动前检查同样适用。
`BalanceFailure` 也继承 `ValueError` 以兼容旧调用。预检失败时不创建进程，
不递增代次。

Exit stages narrow the search. They do not identify a particular cause such
as machine load or a certificate error. The 90 s wait begins after process
creation. Total boot duration includes other work. Old generic failures
cannot be classified retroactively. A rebuilt image is required to collect
the new evidence.

退出阶段只能缩小排查范围，无法单独确认主机负载或证书错误等具体原因。
90 秒等待从进程创建后开始，整机启动还包含其他工作。旧版泛化异常无法
事后重分类，采集新证据需要重新构建镜像。

## Recovery and checks / 恢复与检查

A failed exchange disables the worker before cleanup. Wait up to 2 s, then
kill and wait up to 5 s. Failed cleanup leaves the handle for reaping and
blocks dispatch. Recovery can start a new generation only after cleanup.
Never resend an interrupted decision, clear a reservation or refill the
ledger. The 10,000-unit session still charges 50 per settled sample or
decision. [Renewal](services.py) checks both clocks before claiming a task
and requires 620 units for six samples and a 320-unit request ceiling.
Unapproved inputs still raise `ValueError` before dispatch. The
[online-first route](../resident/ASSISTANT.md) uses only the isolated
loopback fixture here. No external inference or automatic local fallback.

交互失败后先停用工作进程，再清理。最多等待 2 秒，随后强制终止并再等
5 秒。清理失败时保留句柄以便回收，阻止继续派发。清理完成后才能启动
新一代进程。禁止重发中断的决策、取消预留或重置账本。会话预算仍为
10,000 单位，每个结算的样本或决策扣 50 单位。[复评](services.py)在领取
任务前检查双时钟，要求至少 620 单位以覆盖六个样本和 320 单位的请求
上限。未授权输入仍在派发前抛出 `ValueError`。本次[线上优先路由](../resident/ASSISTANT.md)
只使用隔离回环服务，不调用外部模型，不自动切换本地推理。

Run the synthetic suite without launching workers or services. Linux
integration and guest boots require separate verification.

以下模拟测试不启动工作进程或服务。Linux 集成和来宾启动需另行验证。

```sh
python -B -W error -m unittest distribution.resident.test_assistant.Supervision
```
