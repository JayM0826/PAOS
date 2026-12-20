# Offline pair inspection / 双端离线检查

After a [durable run](durable.py) exits, inspect the last committed pair under the same ordinary Linux account. The check starts no VM, mounts no filesystem and makes no network request. Use a trusted Rust Core CLI built from the matching checkout. The operator chooses this executable independently of the vault. Never take the executable path from untrusted evidence.

在[持久化运行](durable.py)退出后，用同一 Linux 普通账户离线检查最后提交的双端卷。检查不启动虚拟机、不挂载文件系统、不发起网络请求。使用同一版本源码构建的可信 Rust Core 命令行程序。由操作者独立指定程序，禁止从待查证据中取得可执行文件路径。

```sh
python3 -B -m distribution.resident.inspect_store "$VAULT" "$PAOS_CORE_CLI"
```

Both arguments must be canonical absolute paths. Keep the private vault and its immediate parent at mode 0700. Use the Debian lab with Python 3.11+, e2fsprogs, util-linux and writable private temporary space under `/dev/shm`. The inspection takes the vault lock. Wait for an active writer to finish before checking.

两个参数都须使用规范绝对路径。私有库及其直接父目录的权限为 0700。Debian 实验环境需 Python 3.11 以上版本、e2fsprogs、util-linux 以及可在 `/dev/shm` 创建私有临时目录的权限。检查会独占存储锁，须等待写入方退出。

## Evidence / 证据

1. The [vault reader](vault.py) checks the manifest, both volume digests and the enrolled pair. A pending commit or a pair without a completed generation blocks inspection. The durable scenario covers generations 1 through 32, one completed comparison per boot.
2. After sealing each 32 MiB anonymous copy, the inspector recomputes its SHA-256 and compares it with the validated manifest. Only matching copies reach `e2fsck -fn` and read-only `debugfs`. The checker requires the expected label, clean state, internal journal, consumed seed, role marker, ownership and exact session layout. It refuses pending journal recovery. Filesystem commands have time, memory and output limits. The database extraction limit is 8 MiB.
3. The [identity](IDENTITY.md) must match the enrolled role, device label, standing permission, generation and boot counter. The fixed scenario grants once on Desktop and never rotates. Other histories require separate checks.
4. The Rust `system-read` command checks a private copy of each [Core ledger](core.py). The inspector verifies enrollment, service, the full ordered event history, all completed comparison steps, settled invocation bindings and the remaining task credits. Both roles must agree on every winner. The checker never dispatches, cancels, settles or replays work.

1. [存储读取器](vault.py)核验清单、两份卷摘要和登记关系。提交未完成或尚无已完成代次时拒绝检查。持久化场景仅覆盖第 1 至 32 代，每次启动完成一次比较。
2. 每端的 32 MiB 匿名副本密封后，检查器复算副本的 SHA-256，与已核验清单中的摘要比对。仅将通过比对的副本交给 `e2fsck -fn` 和只读 `debugfs`。校验卷标、干净状态、内部日志、已使用的首次启动标记、角色标记、属主和完整会话目录。待回放日志不予恢复。文件系统命令限制时间、内存和输出量。每个账本最多提取 8 MiB。
3. [身份记录](IDENTITY.md)须与登记角色、设备标识、持续授权、代次及启动计数一致。此固定流程仅在桌面首次授权，期间不轮换。其他操作历史须另行验证。
4. 用 Rust `system-read` 读取每个 [Core 账本](core.py)的私有副本。核对登记、服务、完整事件序列、全部已完成的比较步骤、已结算的调用绑定和剩余任务额度。双方每次记录的胜者必须相同。检查不派发、取消、结算或重放任务。

## Interpretation / 结果解释

Exit 0 reports `consistent`, the generation, matched receipt count and remaining credits per role. Exit 1 reports `blocked` for all other cases, including missing tools, lock contention and inconsistent data. The Python API `inspect_pair(root, cli)` raises `InspectionError` on refusal. Preserve uncertain stores for separate review. Do not remove the dirty marker or retry a task on the basis of this report.

退出码 0 表示 `consistent`，仅报告代次、匹配回执数量和每端剩余额度等汇总信息。其他情况均返回退出码 1 和 `blocked`，包括工具缺失、锁冲突和数据不一致。Python 接口 `inspect_pair(root, cli)` 在拒绝时抛出 `InspectionError`。结果不明时保留原库另行复核，不得根据本报告移除未决标记或重试任务。

A match applies to these records under a trusted host and operator. It cannot prove physical execution, certificate freshness, rollback resistance, future boot success or external effects. No credential, identifier, task result or raw tool output belongs in the public report. Formal CTS and physical activation remain unrun.

一致性只覆盖可信宿主和操作者管理下的这些记录，无法证明实机执行、证书仍有效、防回滚、下次启动成功或外部效果。公开报告不包含凭据、标识、任务结果或工具原始输出。正式 CTS 和实机激活均未执行。

## Reproduce tests / 复现实验

With `PAOS_CORE_CLI` pointing to the trusted executable, run the following from the repository root. Synthetic ext4 images use disposable anonymous files. Only test setup uses write-enabled debugfs to reproduce guest ownership and an invalid link count. No test targets host media.

设置 `PAOS_CORE_CLI` 为可信程序路径后，从仓库根目录执行以下命令。合成 ext4 镜像使用一次性匿名文件，仅测试准备阶段以可写方式调用 debugfs 设置来宾属主并构造错误链接数。测试不操作宿主介质。

```sh
python3 -B -W error -m unittest -v distribution.resident.test_inspect_store
```
