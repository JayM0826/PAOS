# Batch 25 · Host receipt experiment / 第 25 批 · 主机回执实验

G3 · WP-033B, WP-012 · REQ-014/045/099 · [ADR-021](../../spec/adr/ADR-021-local-pilot.md) · [ADR-029](../../spec/adr/ADR-029-intelligence.md)

Run from the source root with Python 3.11 and SQLite. / 在源码根目录用 Python 3.11 和 SQLite 运行。

```sh
python -B -m unittest discover -s distribution/pc -p test_receipts.py -v
```

## Demo / 演示

In `test_duplicate_at_exhausted_quota`, suggest “Show memory usage” with one
logical unit. Dispatches, target reads and deductions move from (0,0,0) to
(1,0,1). Explicit confirmation gives (1,1,1). Repeating both steps returns
the same receipt at zero remaining quota. A new request fails. In
`test_revoked_after_lost_reply`, revocation blocks even a committed result.

在 `test_duplicate_at_exhausted_quota` 中，用一个逻辑额度建议“查看内存用量”。
派发数、目标读取数、扣额从 (0,0,0) 变为 (1,0,1)，明确确认后变为 (1,1,1)。
剩余额度为零时重复两步仍返回同一回执，新请求被拒绝。
`test_revoked_after_lost_reply` 展示撤权后连已提交的结果也无法取回。

## Boundaries / 边界

Each temporary database models one operator, domain, task, grant epoch and
fixed local action version. Only the preset is accepted. The harness supplies
an opaque session, policy and confirmation event. A new process reconstructs
the simulated operator with a new handle. The database retains both permissions,
the simulated freshness flag and permanent revocation across reopen. A model
grant permits a suggestion only. Confirmation and receipt replay check both
grants and freshness in the same transaction as the receipt lookup.

每个临时库只模拟一个操作者、域、任务、授权周期和固定版本的本地动作。
只接受预设问题。测试框架提供不透明会话、策略及确认事件。
新进程用新句柄重建模拟操作者。两项权限、模拟时效标志和本次实验的永久撤权记录
在重开数据库后仍然有效。模型权限只允许建议。确认和回执重放在读取回执的同一事务内
检查两项权限及时效。

Each step opens a new SQLite connection. An immediate transaction serializes
the quota check, deduction and unique dispatch insert. At most 1024 dispatches
can each acquire one receipt sequence in a later transaction. That transaction
saves the synthetic sample alongside the sequence. Retries use the saved sample.
Counters reflect committed rows. A sample taken before a rollback can run again,
so these counts cannot prove exactly-once execution by an external provider.
`test_process_exit_at_transaction_boundaries` starts four child processes. Each
exits abruptly before commit or after commit but before replying, during suggestion
or confirmation. The parent reopens the database and checks the counters, retry
and denial after revocation. Closing the experiment removes the volume.
No USB image dependency, guest reading, real authentication, provider, billing,
tamper resistance or physical power-loss test is involved.
Host evidence is partial. Emulator and physical verification remain separate.
No gate, CTS or language evaluation advances.

每一步重开 SQLite 连接。立即事务串行执行额度检查、扣减和唯一派发记录插入。
最多派发 1024 次，每次可在后续事务中取得一个回执序号，同时保存模拟样本。重试复用已存结果。
计数只反映已提交记录。回滚前的采样可以重做，这些计数无法证明外部服务只执行一次。
`test_process_exit_at_transaction_boundaries` 启动四个子进程，分别在建议与确认的
提交前、提交后但应答前异常退出。父进程重开数据库，检查计数、重试及撤权后的拒绝行为。
实验结束即删除临时卷。启动镜像无此依赖。未涉及来宾采样、真实认证、外部服务、
计费、防篡改或实机断电。
主机证据仅覆盖部分行为，仿真和实机另验。门禁、CTS 和语言评估状态不变。
