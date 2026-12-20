# Standalone Python store regression / Python 存储独立回归

[Batch 65 boot path / 第 65 批启动路径](CORE.md) · [Runtime profiles / 运行规格](../corelab/PROFILES.md)

The current image uses a single Rust Core database. It excludes [state.py](state.py) and does not import its files. This page documents the historical batch 60 design and its standalone regression tests.

当前镜像使用单一 Rust Core 数据库，不包含 [state.py](state.py)，也不导入其文件。本页记录第 60 批的历史设计和现有独立回归测试。

## Batch 60 design / 第 60 批设计

The batch 60 assistant image uses one private directory on the disposable Desktop ext4
disk. PID 1 selects the disk and creates `/persist/session` (UID 1101, mode 0700).
[Store](state.py) accepts only its own two mode-0600 files. The default PC Live image
continues to use RAM.

第 60 批助理镜像只在桌面的临时 ext4 虚拟盘上使用一个私有目录。PID 1 选择磁盘并创建
`/persist/session`（UID 1101、权限 0700）。[存储模块](state.py)仅接受自己的两个
0600 文件。默认 PC Live 镜像继续使用内存。

1. After confirmation, `begin` exclusively creates `state.db` and a fresh
   [inference ledger](../inference/BUDGET.md) in `budget.db`. It commits one
   pending task bound to the lab CA digest and the ledger generation. Only
   the originating process and handle can proceed.
2. The [guest](guest.py) verifies the Edge status and Micro acknowledgment.
   Before displaying a result, `commit` checks the winner by available KiB
   (ties favor Desktop, then Edge, then Server), the query code, six evaluations
   and the matching invocation. Each settlement used 50 of at most 320 simulated
   micro-USD. The task records 350 spent and 650 remaining. One SQLite transaction
   stores the receipt and revokes approval.
3. On the offline recovery boot, `restore` first requires rollback-journal headers so
   SQLite cannot create WAL files during inspection. It opens both files read-only and checks
   the same domain and account, the revoked state, all seven settlements and a
   checksum of the receipt and decision bindings. Missing files, unknown state,
   unsettled calls or a mismatched ledger stop recovery. A pending operation has
   no automatic retry. Preserve the disk for inspection.

1. 确认后，`begin` 独占创建 `state.db`，并在 `budget.db` 初始化[推理账本](../inference/BUDGET.md)。
   待执行任务绑定本轮实验的 CA 摘要与账本代次。仅发起进程中的原存储实例可继续执行。
2. [来宾](guest.py)核对 Edge 分级和 Micro 回执。显示前，`commit` 按可用 KiB 复核推荐设备
   （相同则依次优先桌面、边缘、服务器），核对查询代号、六次评价和对应调用。每笔上限 320、
   实扣 50 模拟微美元，共用 350，余 650。保存回执和撤销批准在同一 SQLite 事务中完成。
3. 离线恢复时，`restore` 先检查回滚日志格式，防止只读检查生成 WAL 辅助文件。
   随后只读打开两个文件，检查域、账户、撤权状态、七笔结算及回执和决策绑定
   的校验值。缺文件、状态未知、结算未完成或账本不匹配时停止恢复。未完成任务不会自动重试，
   保留虚拟盘以便核查。

## Verify / 验证

Run as an ordinary Linux user in the [isolated fixture environment](../inference/FIXTURE.md).
The [tests](test_state.py) cover both queries over loopback HTTPS, competing starts,
ledger substitution, altered receipts and process exit immediately before or after
the final commit. Only the post-commit case recovers a result.

在[隔离实验环境](../inference/FIXTURE.md)以普通 Linux 用户运行。[测试](test_state.py)覆盖
两条回环 HTTPS 查询、并发启动、替换账本、改写回执、最终提交前后进程退出。只有提交后的情形
可以恢复结果。

```sh
python3 -B -W error -m unittest distribution.assistant.test_state
```

**Limits / 边界** · The operator protects the private files and the temporary enrollment.
The checksum detects changes after the task commits. It assumes a trusted ledger at
commit time. A process with the same privileges could substitute a decision binding
before commit or rewrite both files later. The receipt retains available KiB only.
Without Edge's total, recovery rejects impossible statuses but cannot repeat the exact
threshold check performed by the guest. The ledger settles separately from
the final task commit. This trial provides no distributed atomicity, long-lived pairing,
real billing or physical power-loss evidence.

操作者负责保护私有文件与临时登记信息。校验值以提交时可信的账本为准，检查提交后的变化。
同权进程可能在提交前替换决策绑定，也可能事后改写两个文件。回执只保留可用 KiB，
缺少 Edge 总内存，恢复时只能排除不可能的分级，无法重复来宾的精确阈值检查。
预算结算与最终任务提交分别完成。实验未验证分布式原子性、长期配对、
真实计费或实机掉电恢复。
