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

If starting the assistant fails, the Full guest emits exactly one
`RESIDENT FAIL <code>` line and exits with status 1. It releases the session
without opening the keyboard or claiming a task. The [host](run.py)
recognizes this diagnostic only from Desktop during initialization.
It stops the trial and keeps the pending state for [inspection](FAULTS.md).
Do not replay a pending run or clear its marker.

Full 来宾启动助理失败时，仅发出一条 `RESIDENT FAIL <code>` 故障记录，
释放会话并以状态 1 退出，不打开键盘、不领取任务。[宿主](run.py)仅在
Desktop 初始化阶段接收这一诊断，随即停止联验，保留未决状态供
[核验](FAULTS.md)。禁止重放未决运行或清除标记。

The guest uses `assistant.startup_code(exc)` to match exact types. Unknown
types, subclasses and decision-only errors map to `ASSISTANT_UNKNOWN`.
`assistant.failure_code(exc)` also classifies decisions for internal callers.
Never include arguments, exception names or text, tracebacks, paths or
request data in a new assistant startup diagnostic. Older images with
line numbers and type names still require the host's legacy parser.

来宾调用 `assistant.startup_code(exc)` 按精确类型分类，未知类型、表外
子类和仅在决策时出现的故障一律返回 `ASSISTANT_UNKNOWN`。内部调用方可用
`assistant.failure_code(exc)` 进一步区分决策故障。新版助理启动诊断禁止
包含参数、异常类名或原文、堆栈、路径及请求数据。旧镜像的行号与类型名
仍由宿主兼容解析。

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
| `ASSISTANT_IO` | `WorkerIOFailure`, `BalanceFailure` | Supervisor setup, communication, balance read or cleanup failed / 监管端准备、通信、查账或清理失败 |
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

The first suite simulates worker faults. The [Linux tests](test_startup.py)
also start one real child with an invalid generation. Its preflight must
stop before the HTTPS fixture starts. A pipe carries the Full controller's
diagnostic to the host serial collector. Tests verify the exact log bytes
and absence of dispatch. Other faults use simulated children. No VM boots.

第一组模拟工作进程故障。[Linux 测试](test_startup.py)还会用非法代次启动
一个真实子进程，它必须在启动 HTTPS 回环服务之前因预检失败而退出。管道
将 Full 控制器的诊断传给宿主串口采集器，测试逐字节核对日志并确认未派发
任务。其余故障使用模拟子进程。两组测试都不启动虚拟机。

```sh
python -B -W error -m unittest distribution.resident.test_assistant.Supervision
python3 -B -W error -m unittest distribution.unified.test_startup distribution.unified.test_run
```

## Virtual fault trial / 虚拟故障联验

For a separately approved negative test, use an isolated source copy.
In `_serve()` of [assistant.py](../resident/assistant.py), insert
`raise ValueError("synthetic rating fault")` immediately after
`stage = _RATING` at the same indentation. Keep both deadlines unchanged.
[Build and verify](BUILD.md) that copy with its own manifest. Use a new
private run directory outside all source and artifact trees.

仅在获准的独立反向联验中使用隔离源码副本。在
[assistant.py](../resident/assistant.py) 的 `_serve()` 内，紧接
`stage = _RATING` 按相同缩进插入
`raise ValueError("synthetic rating fault")`。保持两个时限不变。
为该副本独立[构建并核验](BUILD.md)清单，使用源码与制品目录之外的
全新私有运行目录。

```sh
python3 -B -m distribution.unified.run "$FAULT_BUNDLE" "$FAULT_PIN" "$CLI" \
    "$UNUSED_PRIVATE_ROOT" --approve --fresh --mode once
```

Expect exit 1, `RESIDENT FAIL ASSISTANT_EXIT_RATING` in
`launch-01/desktop.log` and `ASSISTANT_EXIT_RATING` in the host diagnostic.
There must be no exception text, Desktop readiness or completed task.
Preserve `pending` and both volumes. No checkpoint or success evidence may
be published. This fault build checks the diagnostic path only. Use a
separately verified unmodified build for acceptance.

预期退出码 1，`launch-01/desktop.log` 出现
`RESIDENT FAIL ASSISTANT_EXIT_RATING`，宿主诊断含
`ASSISTANT_EXIT_RATING`。不得出现异常原文、桌面就绪或已完成任务。
保留 `pending` 和两卷，不得生成检查点或成功证据。该故障构建仅验证
诊断路径，正式验收须使用另行核验且未注入故障的构建。
