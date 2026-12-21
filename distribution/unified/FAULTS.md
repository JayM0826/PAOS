# 启动中断与双卷保护 / Launch interruption and paired state

## 中文

[宿主故障测试](test_faults.py)在普通 Linux 账号的私有临时目录内运行。使用[离线配发](PROVISION.md)列出的工具，并把 `PAOS_CORE_CLI` 指向本地可信的 PAOS Rust 可执行文件。临时目录应位于源码仓库和发行包之外。缺少 CLI 会跳过真实账本联验，不能据此宣称整组通过。

- **写入互斥**　一个 Python 进程持有 [启动器](run.py) 的独占锁，另一个进程尝试进入。后者必须得到锁冲突，前者释放后合法检查点仍能打开。
- **三处中断**　子进程调用真实的 `locked`、`prior`、`write` 和目录同步。分别在待定标记持久化后、`next` 仅写入部分 JSON 时、检查点替换并同步但尚未清除待定标记时调用 `os._exit`。父进程检查原始字节和启动计数，确认既不能恢复派发，也不能在原目录重新初始化。测试单独构造主机事务边界，未运行完整来宾启动序列。
- **元数据损坏**　拒绝失去锁文件或检查点、权限放宽、额外硬链接、符号链接、待定标记缺失时遗留的 `next`、截断和重复键、构建不匹配、计数越界及设备或卷绑定冲突。结构校验只能说明记录格式与约束有效。
- **卷与回执**　从全新配发卷移走 Edge 文件后必须停止，保持 Desktop 原始摘要不变。另用[审计夹具](test_audit.py)构造已停机的双端 ext4 卷，写入真实 Core 回执和用户报告。用检查点重新打开并[只读审计](audit.py)，再翻转镜像内单个比特。即使检查点仍可解析，启动前核验和离线审计也都必须拒绝受损卷。

遇到 `pending`、遗留 `next` 或卷摘要不一致时，应保留整个私有运行目录并停止派发。不要删除标记、改写摘要、上传凭据卷或自动重试。本组仅证明本机文件与进程级行为。物理断电、存储控制器失效、恶意宿主及检查点与双卷一起回滚仍需独立验证或保护。

## English

The [host fault tests](test_faults.py) run in private temporary directories under an ordinary Linux account. Install the [provisioning prerequisites](PROVISION.md), point `PAOS_CORE_CLI` at a trusted local Rust PAOS executable, and keep temporary storage outside checkouts and release bundles. Without the CLI the real ledger test is skipped, so the result is incomplete.

- **Writer exclusion.** One Python process holds the [launcher](run.py) lock while a second process attempts entry. The contender must receive a lock conflict. A valid checkpoint must reopen after release.
- **Three process exits.** A child uses the real `locked`, `prior`, `write` and directory sync operations. It calls `os._exit` after syncing the pending marker, partway through the JSON in `next`, or after replacing and syncing the checkpoint while the pending marker still exists. The parent checks bytes and boot counters and confirms that both resumption and reinitialization are refused. The test reconstructs host transaction boundaries without running a guest boot sequence.
- **Damaged metadata.** Checks cover lost locks or checkpoints, excess permissions, hard links and symlinks, orphaned `next`, truncated JSON, duplicate keys, wrong build, counter limits and duplicate device labels or volume pins. Structural checks alone establish only record shape and bounds.
- **Volumes and receipts.** Removing Edge from a newly provisioned pair must stop launch and preserve the Desktop digest. A separate [audit fixture](test_audit.py) constructs stopped ext4 volumes with real Core receipts and user reports. The test reopens them against a checkpoint, [audits both read-only](audit.py), then flips one bit in an image. The checkpoint still parses, but prelaunch verification and offline audit must both reject the damaged pair.

If `pending`, leftover `next` or a digest mismatch is observed, preserve the entire private run directory and stop dispatch. Never clear markers, rewrite pins, publish credential volumes or retry automatically. These tests cover host processes and files. Physical power cuts, controller faults, hostile hosts and rollback of both images together with their checkpoint need separate validation or safeguards.

## 运行 / Run

```sh
test -x "$PAOS_CORE_CLI" && python3 -B -W error -m unittest -v \
    distribution.unified.test_faults distribution.unified.test_provision
```
