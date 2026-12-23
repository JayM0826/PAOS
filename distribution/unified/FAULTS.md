# 启动中断与双卷保护 / Launch interruption and paired state

## 中文

[宿主故障测试](test_faults.py)在普通 Linux 账号的私有临时目录内运行。使用[离线配发](PROVISION.md)列出的工具，并把 `PAOS_CORE_CLI` 指向本地可信的 PAOS Rust 可执行文件。临时目录应位于源码仓库和发行包之外。缺少 CLI 会跳过真实账本联验，不能据此宣称整组通过。

- **写入互斥**　一个 Python 进程持有 [启动器](run.py) 的独占锁，另一个进程尝试进入。后者必须得到锁冲突，前者释放后合法检查点仍能打开。
- **三处中断**　子进程调用真实的 `locked`、`prior`、`write` 和目录同步。分别在待定标记持久化后、`next` 仅写入部分 JSON 时、检查点替换并同步但尚未清除待定标记时调用 `os._exit`。父进程检查原始字节和启动计数，确认既不能恢复派发，也不能在原目录重新初始化。测试单独构造主机事务边界，未运行完整来宾启动序列。
- **元数据损坏**　拒绝失去锁文件或检查点、权限放宽、额外硬链接、符号链接、待定标记缺失时遗留的 `next`、截断和重复键、构建不匹配、计数越界及设备或卷绑定冲突。结构校验只能说明记录格式与约束有效。
- **卷与回执**　从全新配发卷移走 Edge 文件后必须停止，保持 Desktop 原始摘要不变。另用[审计夹具](test_audit.py)构造已停机的双端 ext4 卷，写入真实 Core 回执和用户报告。用检查点重新打开并[只读审计](audit.py)，再翻转镜像内单个比特。即使检查点仍可解析，启动前核验和离线审计也都必须拒绝受损卷。

### 中断后如何判断

1. **写入标记前**　[凭据期限复核](LIFETIME.md)失败时不创建本次启动目录或 `pending`，已配发的卷仍须保留。若在创建目录与写入标记之间中断，可能留下 `orphan_launch`。没有标记不能证明从未运行。
2. **写入标记后**　宿主同步 `pending` 后再次复核期限。此时发生回拨或余量不足会保留标记，即使尚未启动来宾。若 Full 来宾报告[助理启动故障](STARTUP.md)，宿主只在 Desktop 初始化时识别规定故障码，停止联验，保留标记，不发布本次成功证据或检查点。助理未领取任务也不能据此清除标记。故障阶段不能单独证明证书过期。
3. **发布检查点时**　正常路径在双端退出、同步和[离线审计](AUDIT.md)后写入本次证据与 `next`，替换 `checkpoint.json` 并同步目录，最后删除 `pending` 再同步。中断时即使出现 `pending_published`，也须停止派发。

遇到 `pending`、遗留 `next` 或摘要不一致时，停止派发并保留整个私有运行目录。停机后，按[只读诊断](RECONCILE.md)使用原始锁文件、双卷及独立保管的清单摘要。遇到 `busy` 先确认写入者已停止。`checkpoint_match` 仅说明检查点与卷字节相符，不能确认任务效果或授予重放权限。两组完整试验的证据另按[离线联合核验](AGREEMENT.md)检查。禁止删除标记、改写摘要、上传凭据卷、自动重试或重新配发。本流程不续签证书。

[期限测试](test_provision.py)用真实临时卷和模拟启动边界，助理与只读诊断由各自的测试覆盖。上述宿主测试不启动虚拟机。物理断电、存储控制器失效、恶意宿主及检查点与双卷一起回滚仍需独立验证或保护。

## English

The [host fault tests](test_faults.py) run in private temporary directories under an ordinary Linux account. Install the [provisioning prerequisites](PROVISION.md), point `PAOS_CORE_CLI` at a trusted local Rust PAOS executable, and keep temporary storage outside checkouts and release bundles. Without the CLI the real ledger test is skipped, so the result is incomplete.

- **Writer exclusion.** One Python process holds the [launcher](run.py) lock while a second process attempts entry. The contender must receive a lock conflict. A valid checkpoint must reopen after release.
- **Three process exits.** A child uses the real `locked`, `prior`, `write` and directory sync operations. It calls `os._exit` after syncing the pending marker, partway through the JSON in `next`, or after replacing and syncing the checkpoint while the pending marker still exists. The parent checks bytes and boot counters and confirms that both resumption and reinitialization are refused. The test reconstructs host transaction boundaries without running a guest boot sequence.
- **Damaged metadata.** Checks cover lost locks or checkpoints, excess permissions, hard links and symlinks, orphaned `next`, truncated JSON, duplicate keys, wrong build, counter limits and duplicate device labels or volume pins. Structural checks alone establish only record shape and bounds.
- **Volumes and receipts.** Removing Edge from a newly provisioned pair must stop launch and preserve the Desktop digest. A separate [audit fixture](test_audit.py) constructs stopped ext4 volumes with real Core receipts and user reports. The test reopens them against a checkpoint, [audits both read-only](audit.py), then flips one bit in an image. The checkpoint still parses, but prelaunch verification and offline audit must both reject the damaged pair.

### Reading an interrupted launch

1. **Before the marker.** A failed [lifetime recheck](LIFETIME.md) creates neither the launch directory nor `pending`. Preserve any provisioned volumes. An interruption between directory creation and marker writing may leave an `orphan_launch`. An absent marker cannot rule out prior execution.
2. **After the marker.** The host rechecks lifetime after syncing `pending`. A clock rollback or inadequate time leaves the marker in place even if no guest has started. If Full reports an [assistant startup failure](STARTUP.md), the host recognizes the defined startup codes only during Desktop initialization. It stops the trial, keeps the marker and publishes no success evidence or checkpoint for this launch. An assistant failure before the first claim does not authorize marker removal. A failure stage alone cannot establish certificate expiry.
3. **During publication.** After both guests exit, volume sync and [offline audit](AUDIT.md), the launcher writes evidence and `next`, replaces `checkpoint.json`, syncs the directory, removes `pending` and syncs again. Even `pending_published` requires a dispatch hold.

If `pending`, leftover `next` or a digest mismatch is present, stop dispatch and preserve the entire private run directory. Once stopped, follow [read-only diagnosis](RECONCILE.md) with the original lock file, both images and an independently retained manifest digest. If `busy`, first verify that writers have stopped. A `checkpoint_match` establishes byte agreement alone. It cannot confirm task effects or authorize replay. Use the [joint offline check](AGREEMENT.md) separately for evidence from two complete trials. Never remove markers, rewrite pins, publish credential volumes, retry automatically or reissue credentials. This procedure provides no certificate renewal.

The [lifetime tests](test_provision.py) use real temporary volumes and a simulated boot boundary. Assistant startup and read-only diagnosis have separate tests. These host tests start no VMs. Physical power cuts, controller faults, hostile hosts and rollback of both images together with their checkpoint need separate validation or safeguards.

## 运行 / Run

```sh
test -x "$PAOS_CORE_CLI" && python3 -B -W error -m unittest -v \
    distribution.unified.test_faults distribution.unified.test_provision \
    distribution.unified.test_reconcile distribution.unified.test_startup distribution.unified.test_run
```
