# Inference budget / 推理预算

[Ledger](budget.py) · [Tests](test_budget.py) · [ADR-029](../../spec/adr/ADR-029-intelligence.md)

The trusted operator assigns a dedicated file and a fixed cap in integer micro-USD. Use Python 3.11+ with SQLite 3.37+ on a local filesystem that supports SQLite locking. Start with a new file name inside an existing private directory. The ledger refuses in-memory databases, links, unrecognized files and cap changes on reopen. Keep credentials, prompts and personal identifiers out of the path and invocation IDs.

可信操作者指定专用文件和固定的整数微美元上限。使用 Python 3.11 及以上、SQLite 3.37 及以上和支持 SQLite 文件锁的本地文件系统。首次在已有私有目录中指定一个尚未创建的文件名。账本拒绝内存数据库、链接、无法识别的文件和重开时的额度变更。路径和调用编号中不得含凭据、请求原文或个人标识。

| Call / 调用 | Required state / 前置状态 | Result / 结果 | Committed usage / 已占额度 |
| --- | --- | --- | --- |
| `reserve` | Fresh ID / 全新编号 | RESERVED | Ceiling / 最高费用 |
| `cancel` | RESERVED | CANCELED | 0 |
| `start` | RESERVED | STARTED | Ceiling / 最高费用 |
| `settle` | STARTED | SETTLED | Actual / 核实费用 |

- Amounts range from zero to 2⁶³ − 1. Invocation IDs match `[A-Za-z0-9._-]{1,64}`. The runtime supplies a 64-character hexadecimal decision binding. Compare it exactly, including letter case. Never reuse an ID, including after cancellation. Only an identical settlement can be replayed.
- The runtime checks permissions separately. Commit `start` once before contacting a provider. Missing, ambiguous or over-ceiling receipts leave the full hold in place. An interrupted invocation stays STARTED until a trusted, matching usage record supports settlement. A rejection or timeout cannot authorize another attempt.
- A failed commit acknowledgement raises `BudgetUncertain`, a subclass of `BudgetError`, even for the initial reservation. The write may already be durable. Handle this case first. Stop, preserve the ledger and reconcile the invocation without automatic cancellation or retry. An explicit pre-commit rejection remains a regular `BudgetError`.
- Each operation checks the account and recomputes the balance inside `BEGIN IMMEDIATE`. `reserve` records the hold in the same transaction. A snapshot from `remaining()` can go stale. Lock contention can raise `BudgetError` after SQLite's three-second busy timeout. Preserve the file and reconcile the invocation before any further action.

- 金额范围为 0 至 2⁶³ − 1。调用编号符合 `[A-Za-z0-9._-]{1,64}`。运行时提供 64 位十六进制决策绑定值，严格区分大小写。取消后也不得复用编号。仅完全一致的结算可以重复提交。
- 运行时单独检查授权。联系供应商之前先提交唯一一次 `start`。回执缺失、结果不明或费用超出预留时，继续保留全部额度。中断后调用保持 STARTED，收到可信且匹配的用量记录后才能结算。拒绝或超时均不授权重试。
- 提交回执失败时，即使是首次预留也会抛出 `BudgetError` 的子类 `BudgetUncertain`。记录可能已落盘。优先处理此异常，停止执行、保留账本并核对调用，禁止自动取消或重试。提交前已经明确的拒绝仍抛出普通 `BudgetError`。
- 每次操作都在 `BEGIN IMMEDIATE` 事务内检查账户并复算余额，`reserve` 在同一事务写入预留。`remaining()` 的快照可能过期。锁竞争时 SQLite 等待三秒后可能抛出 `BudgetError`。应保留文件，先核对调用状态再作处理。

This lab simulates costs. The operator must protect the account file against deletion, rollback and substitution. A new file creates a new account. There is no external billing, remote receipt verification or distributed recovery. Tests cover process exit and competing connections. Power loss remains untested.

本实验模拟费用。操作者须防止账本被删除、回滚或替换，新建文件即为新账户。尚未接入真实计费、远端回执验证或分布式恢复。测试覆盖进程退出和并发连接，未验证物理断电。

```sh
python -B -W error -m unittest distribution.inference.test_budget
```
