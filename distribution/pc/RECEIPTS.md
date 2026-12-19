# Batch 25 · Receipt replay / 第 25 批 · 回执重放

G3 · WP-033B, WP-012 · REQ-014/045/099 · [ADR-021](../../spec/adr/ADR-021-local-pilot.md) · [ADR-029](../../spec/adr/ADR-029-intelligence.md)

The default [PC Live session](LIVE.md) keeps its state in RAM and starts fresh on every boot. Two separate experiments use PAOS receipt test logic and synthetic data. Neither adds persistent storage to the Live image. The checks below describe expected outcomes. Review the evidence for the exact commit.

默认 [PC Live 会话](LIVE.md)只在内存中保存状态，每次启动重新初始化。以下两项独立实验使用 PAOS 回执测试逻辑和合成数据，均不向 Live 镜像添加持久化存储。下文给出预期结果，须按实际提交核对证据。

## 1. Host SQLite fault tests / 主机 SQLite 故障测试

Run from the source root with Python 3.11 and SQLite. / 在源码根目录用 Python 3.11 和 SQLite 运行。

```sh
python -B -m unittest discover -s distribution/pc -p test_receipts.py -v
```

### Expected counts / 预期计数

In `test_duplicate_at_exhausted_quota`, suggest “Show memory usage” with one
logical unit. Dispatches, target reads and deductions move from (0,0,0) to
(1,0,1). Explicit confirmation gives (1,1,1). Repeating both steps returns
the same receipt at zero remaining quota. A new request fails. In
`test_revoked_after_lost_reply`, revocation blocks even a committed result.

在 `test_duplicate_at_exhausted_quota` 中，用一个逻辑额度建议“查看内存用量”。
派发数、目标读取数、扣额从 (0,0,0) 变为 (1,0,1)，明确确认后变为 (1,1,1)。
剩余额度为零时重复两步仍返回同一回执，新请求被拒绝。
`test_revoked_after_lost_reply` 展示撤权后连已提交的结果也无法取回。

### Transaction boundaries / 事务边界

Each host database models one operator, domain, task, grant epoch and
fixed local action version. Only the preset is accepted. The harness supplies
an opaque session, policy and confirmation event. A new process reconstructs
the simulated operator with a new handle. The database retains both permissions,
the simulated freshness flag and permanent revocation across reopen. A model
grant permits a suggestion only. Confirmation and receipt replay check both
grants and freshness in the same transaction as the receipt lookup.

每个主机临时库只模拟一个操作者、域、任务、授权周期和固定版本的本地动作。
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

每一步重开 SQLite 连接。立即事务串行执行额度检查、扣减和唯一派发记录插入。
最多派发 1024 次，每次可在后续事务中取得一个回执序号，同时保存模拟样本。重试复用已存结果。
计数只反映已提交记录。回滚前的采样可以重做，这些计数无法证明外部服务只执行一次。
`test_process_exit_at_transaction_boundaries` 启动四个子进程，分别在建议与确认的
提交前、提交后但应答前异常退出。父进程重开数据库，检查计数、重试及撤权后的拒绝行为。
实验结束即删除临时卷。启动镜像无此依赖。未涉及来宾采样、真实认证、外部服务、
计费、防篡改或实机断电。

## 2. Two boots with one virtual state volume / 同一虚拟状态卷的两次启动

Use the [Linux CI reproduction steps](LIVE.md). Review the [state experiment](state_lab.py) separately from the [main UEFI boot](boot_test.py). It starts two fresh QEMU q35/TCG guests with the same kernel and a dedicated test initramfs. Each boots the kernel directly, with networking disabled and no primary Live disk or internal disk. The only storage device is a temporary 64 MiB FAT32 file presented as a virtual USB volume. The harness reuses it once, then discards it. The volume is absent from the export.

按 [Linux CI 复现步骤](LIVE.md)操作。将[状态卷实验](state_lab.py)与[主镜像 UEFI 启动](boot_test.py)分开复核。两次启动各创建一台全新的 QEMU q35/TCG 虚拟机，使用同一内核和专用测试 initramfs。两次均直接引导内核，关闭网络，不挂接 Live 主盘或内盘。唯一存储设备是用 64 MiB 临时文件模拟的 FAT32 虚拟 U 盘。脚本在第二次启动时复用该卷，实验结束后销毁，归档不含卷本身。

| Boot / 启动 | Required marker after unmount / 卸载成功后应出现的标记 | Expected observation / 预期行为 |
| --- | --- | --- |
| 1 | `PAOS STATE COMMITTED 1 1 1` | Commit a receipt for one request. / 为一次请求提交回执。 |
| 2 | `PAOS STATE REPLAY 1 1 1 REVOKED` | Replay the same receipt without another dispatch, read or deduction. Deny access after revocation. / 复用原回执，不重复派发、读取或扣额。撤权后拒绝访问。 |

The guest fixture reuses [the same SQLite schema and receipt logic](receipts.py) as the host tests. Its sample is the fixed value `fixture-memory-v1`. On the second boot, check for exactly one valid receipt and repeat both suggestion and confirmation for the same request. After revocation, require denial of both operations for the old request and a new one. Reopening with a fresh session handle must preserve denial and the original counts.

来宾测试程序与主机测试复用[同一套 SQLite 表结构和回执逻辑](receipts.py)，样本固定为 `fixture-memory-v1`。第二次启动时先核对唯一有效回执，再对同一请求重复建议和确认。撤权后，旧请求和新请求的建议与确认均须被拒绝。更换会话句柄重新打开数据库，仍须拒绝且计数不变。

The three counts are dispatches, committed synthetic reads and logical quota deductions, in that order. Inspect `evidence/state-lab.json` for `scope=isolated-emulation`, `boot=direct-kernel`, `disk_bytes=67108864`, `filesystem=FAT32` and `physical=not_run`. Check the kernel and test initramfs digests, the ordered `boots` array and `exit_codes=[0,0]`. Missing, repeated or out-of-order markers, unexpected media or abnormal exits leave the check unverified.

三个计数依次为派发次数、已提交的模拟读取次数和逻辑扣额次数。在 `evidence/state-lab.json` 中核对 `scope=isolated-emulation`、`boot=direct-kernel`、`disk_bytes=67108864`、`filesystem=FAT32` 和 `physical=not_run`。检查内核与测试 initramfs 摘要、`boots` 数组中的标记顺序和 `exit_codes=[0,0]`。标记缺失、重复、乱序，介质不符或异常退出时均不能判为通过。

The [candidate verifier](candidate.py) compares `kernel_sha256` with `esp/boot/vmlinuz` in `first/image.sha256`. The dedicated `initrd_sha256` must differ from the Live and rescue initramfs digests. Check `boot.log` if the report is missing. A matching report covers a clean handoff between guest boots. Neither experiment establishes UEFI startup, installation, real disk recovery or power loss behavior. No gate, CTS or language evaluation advances.

[候选检查器](candidate.py)将 `kernel_sha256` 与 `first/image.sha256` 中的 `esp/boot/vmlinuz` 比对。专用的 `initrd_sha256` 必须与 Live 和救援环境的 initramfs 摘要不同。缺少报告时查看 `boot.log`。报告一致仅覆盖正常卸载后跨两次来宾启动的回执恢复。两项实验都不能代替 UEFI 启动、安装、真实磁盘恢复或断电测试，不推进门禁、CTS 或语言评估状态。
