# Export a local pilot snapshot

An operator can export the committed state of the PILOT-001 database and inspect the exported file. The command requires a new output filename in an existing private directory on a local filesystem that supports hard links and, on Unix, directory syncing. Choose a destination whose OS permissions already restrict access to the operator. On Unix, the command also sets the snapshot file to mode 0600.

```sh
paos pilot.db snapshot pilot-checkpoint.sqlite
paos pilot-checkpoint.sqlite snapshot-info
```

The result shows the snapshot format, source database format, SQLite integrity result, last audit sequence number and committed counters. Snapshot format `pilot-snapshot-2` includes grant states, domain epochs, runs, receipts, quota, audit rows, per-run event-stream heads and lifecycle events from source format `pilot-3`. Snapshot inspection recomputes each event ID from its domain, source stream and sequence and rejects mismatches. This checks deterministic ID consistency only; it is not cryptographic proof of event contents. SQLite captures committed state even while the source has an active write-ahead log. The command stages the copy beside the destination, checks the SQLite structure, flushes the snapshot file, publishes it without opening an existing destination, and syncs the destination directory on Unix before returning success. If that directory sync fails, the command returns an error after publication; inspect the destination before retrying. Format-1 snapshots remain inspectable and readable by history commands but have no lifecycle-journal tables; validation rejects either journal table in a format-1 snapshot. Exports from pre-`pilot-3` databases retain format 1 and record their actual source version. A killed exporter may leave a private staging directory in the output directory. [SQLite online snapshot methods](https://sqlite.org/backup.html)

The exporter reads the source format from the staged copy produced by `VACUUM INTO`. A concurrent `pilot-2` to `pilot-3` migration therefore cannot make the snapshot label disagree with the schema and rows actually copied. Inspection rejects known format/source-version mismatches; legacy format-1 snapshots without source-version metadata remain readable. Regressions migrate the source after the exporter opens it but immediately before `VACUUM INTO`, then check that the resulting pilot-3 copy is labeled `pilot-snapshot-2` / `pilot-3` and contains the lifecycle journal, and reject a pilot-3 snapshot relabeled as format 1.

Invocation and grant-management commands reject the snapshot format. Inspect the file with `snapshot-info` and keep using the original database for the pilot. The file contains local simulation data in plaintext. This work exercises local export under WP-042 and part of REQ-027. Encrypted manifests, retention, revocation reconciliation, recovery-key management and restoring devices under a new security term need separate implementation and acceptance. The snapshot lacks a cryptographic integrity proof.

Use `paos pilot-checkpoint.sqlite run-history <run-id> 20` to read a saved [run and its audit timeline](PILOT-001.md). Its reported grant state is the state captured at export.

### Check continuity before recovery

Compare a known baseline snapshot with a candidate from the same pilot.

```sh
paos baseline.sqlite snapshot-compare candidate.sqlite
```

The report checks that the candidate retains the baseline audit prefix, domain epochs and terms, grant bindings and quota, prior revocations, task ownership, run history, completed receipts, replay bindings, event-stream heads and prior lifecycle events. A run can advance through the pilot lifecycle between snapshots. A previously canceled run must stay canceled, and a queued run must still be present. It shows each check and both audit watermarks. When both files are valid snapshots, the command prints JSON to standard output and exits 0 for continuity or 1 for divergence. File or format errors produce the normal JSON error on standard error. The command uses read-only SQLite transactions. The comparison assumes an independently trusted baseline and exercises local checks before any future restore. Comparing a format-1 baseline that already contains runs with a format-2 candidate also reports `lifecycle_history_coverage=false` and `continuous=false`: the older format has no event journal from which to prove a lifecycle prefix.

---

# 导出本地试点快照

操作者可以导出 PILOT-001 数据库的已提交状态，再检查导出的文件。请在一个已存在的私有目录中指定新文件名，目录所在的本地文件系统须支持硬链接；在 Unix 上还须支持目录同步。使用操作系统权限限制该目录的访问范围。在 Unix 上，命令也会把快照文件设为仅拥有者可读写的 0600。

```sh
paos pilot.db snapshot pilot-checkpoint.sqlite
paos pilot-checkpoint.sqlite snapshot-info
```

结果显示快照格式、源库格式、SQLite 完整性检查结果、最后一条审计序号及已提交计数。`pilot-snapshot-2` 包含授权状态、域安全纪元、运行、回执、配额、审计记录、每条运行事件流的序号头及生命周期事件，源库格式为 `pilot-3`。检查快照时会根据域、来源流和序号重算每条事件 ID，并拒绝不匹配项。这只核验确定性 ID 一致性，不构成事件内容的密码学证明。即使源库的预写日志仍在使用，也只导出已提交状态。命令在目标旁准备临时副本，校验 SQLite 结构、刷入快照文件，再发布到新文件名；在 Unix 上，成功返回前还会同步目标目录。若目录同步失败，文件发布后命令会返回错误；重试前请先检查目标文件。格式 1 的旧快照仍可检查并读取运行历史，但不含生命周期日志表；格式 1 验证会拒绝任何生命周期日志表。从 `pilot-3` 之前的数据库导出的快照继续使用格式 1，并记录实际源库版本。导出进程被强制结束时，输出目录可能留下私有暂存目录。[SQLite 在线快照方式](https://sqlite.org/backup.html)

导出程序从 `VACUUM INTO` 生成的暂存副本读取源格式。因此，即使 `pilot-2` 到 `pilot-3` 的迁移并发发生，快照标签仍会与实际复制的结构和数据一致。

检查过程会拒绝已知的格式/源版本不匹配；没有源版本元数据的旧格式 1 快照仍可读取。回归用例在导出程序打开源库后、执行 `VACUUM INTO` 前完成迁移，核对生成的 pilot-3 副本标记为 `pilot-snapshot-2` / `pilot-3` 且包含生命周期日志，并验证把 pilot-3 快照改标为格式 1 会被拒绝。

调用和授权管理命令拒绝打开该快照格式。请用 `snapshot-info` 检查文件，试点继续使用原库。文件以明文保存本地模拟数据。当前覆盖 WP-042 的本地导出及 REQ-027 的一部分。加密清单、保留策略、撤权对账、恢复密钥和以新安全任期恢复设备仍待实现和验收。快照的检查范围是 SQLite 数据结构完整性。

可以用 `paos pilot-checkpoint.sqlite run-history <run-id> 20` 查看[保存的运行及其审计时间线](PILOT-001.md)。授权状态以导出时记录为准。

### 恢复前核对记录是否连续

将来源明确的基准快照与同一试点的候选快照比较。

```sh
paos baseline.sqlite snapshot-compare candidate.sqlite
```

报告检查候选快照是否保留基准的审计前缀、域安全纪元和任期、授权绑定和配额、既有撤权、任务归属、运行记录、已完成回执、重放绑定、事件流序号头及既有生命周期事件。运行可在两次快照之间按试点状态机推进。已取消的运行须保持取消，已排队的运行仍须有记录。报告显示各项结果及两份快照的最后审计序号。两个文件均为有效快照时，命令向标准输出写入 JSON，连续退出码为 0，有差异为 1。文件或格式错误仍向标准错误输出正常的 JSON 错误。比较全程使用 SQLite 只读事务，前提是基准快照可信。本次覆盖未来恢复流程的本地核验环节。 若格式 1 的基准快照已有运行记录，而候选快照为格式 2，比较会报告 `lifecycle_history_coverage=false` 和 `continuous=false`：旧格式没有事件日志，无法证明该运行的生命周期事件前缀。

<a id="snap-console"></a>

## Two-boot regression check / 两次启动回归检查

G4/G6 · WP-042/060 · REQ-018/034/045

Follow the [console demo](../distribution/README.md) on a fresh private ext4 disk shared across both QEMU boots. UID 65534 exports only from `/state/paos/plan.db` to two distinct fixed files on that disk. Never overwrite either file. Inspect both snapshots read-only with `plan-status plan:console`. The names `partial` and `complete` below stand for guest-selected files.

按[控制台演示](../distribution/README.md)操作，两次 QEMU 启动共用一块新的私有 ext4 盘。UID 65534 仅从 `/state/paos/plan.db` 导出到同盘两个不同的固定文件，禁止覆盖。用 `plan-status plan:console` 只读检查快照。下文的 `partial` 和 `complete` 代表来宾指定的文件。

1. **console-first** — After the expected stop, require exactly `before`, `after`, `partial` in the snap reply. Match `partial` to the plan reply’s `after` (one confirmed step, next step 2). / 按预期停止后，快照回复仅含上述三个字段。`partial` 应等于计划回复的 `after`，已确认一步，下一步为第二步。
2. **console-resume** — Require the intact partial snapshot before exporting the completed plan. Expect the same three fields plus exactly `complete`, `forward`, `reverse`. Reread `partial` and match it to boot one and the resumed plan’s `before`. Match `complete` to the resumed plan’s `after` (two confirmed steps, next step null). / 先确认首次快照完好，再导出完成快照。回复在原三个字段上仅增加上述三项。重读的 `partial` 应与首次结果及续跑计划的 `before` 一致。`complete` 应等于续跑计划的 `after`，已确认两步，下一步为 null。

| Read-only guest comparison / 来宾只读比较 | Report / 报告 | Exit / 退出码 | stdout JSON |
| --- | --- | --- | --- |
| `paos partial snapshot-compare complete` | `forward` | 0 | `continuous=true` |
| `paos complete snapshot-compare partial` | `reverse` | 1 | `continuous=false` |

The earlier snapshot lacks the second receipt and later audit records. Require the reverse divergence report even on exit 1. Reject missing files, errors, malformed reports or unexpected results. On **each** boot compare live plan database status immediately before and after all snapshot work. Both must equal that boot’s plan `totals` (one then two consumed calls, five then nine audit records). Check the separate final pilot status still shows one consumed call.

早期快照缺少第二份回执和后续审计记录。逆序退出码为 1 时仍须收到标准输出中的不连续报告。文件缺失、出错、报告格式异常或结果不符均判失败。每次启动都在全部快照操作前后读取活动计划库状态，两者均须等于本次计划的 `totals`（两次启动分别扣额一、两次，审计记录五、九条）。最后单独检查试点库仍只扣一次。

Assume a trusted local operator and baseline. Comparison leaves the active database untouched, reissues no grants and neither restores nor executes snapshot contents. Host fixtures check synthetic evidence only. QEMU verification on x86_64 and aarch64 awaits CI. This local simulation establishes no production trust, physical hardware result, CTS or gate completion.

假设本地操作者和基准快照可信。比较不修改活动库，不重新授权，不恢复或执行快照内容。主机夹具只检查合成证据。x86_64 和 aarch64 的 QEMU 验证待 CI 运行。本地模拟不能证明生产可信性、实机表现、CTS 或关卡通过。

<a id="snap-collision"></a>

### Occupied completion path / 完成快照路径已占用

Run the [offline guest suite](../distribution/README.md) from the repository root with `python -B -m unittest discover -s distribution/qemu -p "test_guest*.py" -v`. Compare the normal exports and both comparison reports above with this host-only simulation under a trusted local operator.

在仓库根目录运行 `python -B -m unittest discover -s distribution/qemu -p "test_guest*.py" -v`。将上面的正常导出和双向比较报告与以下结果对照。此项仅在主机上模拟，假设本地操作者可信。

- Start `console-resume` with a valid `partial.sqlite`, matching `partial.sqlite.sha256` and an occupied `complete.sqlite`. The trace must show `resume-plan plan:console` before `snap` stops the session. The active plan database may advance. Expect one `PAOS_REPLY plan`, no `snap` or `quit` reply and a nonzero exit.
- Keep all three files private and verify their bytes are unchanged. No new target may appear. Never follow a link to write. Keep the trace too. Shell overwrite protection (`set -C`) can hide an attempted write from a byte check, so require zero `snapshot` and `snapshot-compare` calls on resume.

- 为 `console-resume` 准备有效的 `partial.sqlite`、匹配的 `partial.sqlite.sha256`，并预先占用 `complete.sqlite`。调用记录须显示先执行了 `resume-plan plan:console`，随后 `snap` 终止会话。活动计划库可能已推进。应仅收到一次 `PAOS_REPLY plan`，没有 `snap` 或 `quit` 回复，退出码非零。
- 私下保留三个文件并逐字节核对原内容，不能出现新目标。禁止跟随链接写入。还须保留调用记录。由于 shell 防覆盖选项（`set -C`）可能阻止写入，仅凭字节不变无法排除写入尝试，因此续跑时 `snapshot` 和 `snapshot-compare` 的调用次数均须为零。

## Consistency checks / 一致性检查

Export stops before publication if the private copy fails to record its source format, retains `storage.*` metadata, or contains an invalid completed mock receipt. Inspection validates each receipt. In a journaled snapshot it also checks every run, event and daemon binding. The mock result must still be simulated, 25.3 and Celsius. The route must agree with the original creation correlation, including when the caller prepared a run whose ID resembles a direct call.

Comparison can report `continuous=false` for identical malformed snapshots. Check `completed_receipts`, `replay_bindings`, `run_lifecycle` and `lifecycle_events` individually. Structural damage can stop comparison entirely. For legacy histories the missing creation event cannot establish the original route. Keep a trusted baseline. See the [regressions](../crates/paos-core/tests/journal_integrity.rs).

若暂存副本未记录来源格式、仍保留 `storage.*` 元数据或含无效的已完成模拟回执，导出会在发布前停止。检查快照时逐份核验回执，有日志的快照还会核对每次运行、每条事件与后台调用绑定。模拟结果必须仍为模拟的 25.3 摄氏度。即使预建运行的 ID 与直接调用相同，调用入口也必须符合创建事件的关联标识。

两份相同的异常快照也可能得到 `continuous=false`。请分别检查已完成回执、重放绑定、运行生命周期和事件四项。结构损坏可能直接中止比较。旧历史缺少创建事件，无法据此证明原始入口。请保留可信基准并参阅[回归测试](../crates/paos-core/tests/journal_integrity.rs)。
