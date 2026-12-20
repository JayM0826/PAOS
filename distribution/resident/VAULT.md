# Resident host vault / 常驻系统宿主状态库

[Launch and inspect / 启动与核查](DURABLE.md) · [Enrollment / 登记](IDENTITY.md) · [Guest ledger / 来宾账本](CORE.md) · [Implementation / 实现](vault.py)

The [private launcher](durable.py) can exit completely between comparisons. One vault preserves a Desktop and an Edge volume, their short-lived credentials and the pins for one exact USB image and Micro firmware. Micro restarts from its firmware. Each successful launch advances both Linux roles by one task. The vault generation counts these publications. It is independent of the guest's device-label generation.

[私有启动器](durable.py)可以在两次比较之间完全退出。同一状态库保留 Desktop 和 Edge 的独立卷、短期登记凭据及指定 USB 镜像和 Micro 固件的摘要。Micro 重新从固件启动。每轮成功启动后，两台 Linux 来宾各增加一项任务。状态库代次统计成功发布的轮数，与来宾的设备标识代次独立。

## Local boundaries / 本地边界

- Use a trusted unprivileged Linux account and a private local filesystem supporting directory locks, atomic replacement and directory synchronization. Supply a new absolute path inside an owned 0700 directory, separate from sources, evidence, credentials and other vaults. The launcher verifies the exact artifact bytes before opening the vault. A different image or firmware requires a separate experiment.
- 使用可信 Linux 普通账户和支持目录锁、原子替换、目录同步的本地私有文件系统。在本人拥有的 0700 目录下指定尚不存在的绝对路径，避开源码、证据、其他凭据和状态库。启动器在打开库之前核对制品实际字节。更换镜像或固件须另建实验。
- Allow 64 MiB for the two image files and 128 MiB during publication, plus metadata, private staging and emulator memory. Each persistent file is a single-link 0600 regular file. Both images are 32 MiB ext4 files. The [existing formatter](../assistant/run.py) only initializes new anonymous memory files. Guests receive writable anonymous copies, never the host's committed files or a physical disk.
- 双卷镜像共需 64 MiB，发布期间需 128 MiB，另留元数据、私有暂存及仿真内存。持久文件均为单链接 0600 普通文件。两份 ext4 镜像各 32 MiB。[已有格式化程序](../assistant/run.py)只初始化全新匿名内存文件。来宾使用可写匿名副本，不直接访问已提交的宿主文件或实物磁盘。
- [Enrollment](../fabric/enroll.py) runs in private temporary memory. Only the two roles' CA certificates, local certificates, peer pins and leaf keys are persisted. The CA private key and Server credentials stay out of the vault. The leaf keys are **plaintext**. Never upload, commit, back up to a public service or log the directory. Use a host with private swap and a protected filesystem. Normal exit removes staging. An abrupt host-process exit may leave private temporary files in `/dev/shm`.
- [登记](../fabric/enroll.py)在私有临时内存目录完成。仅持久保存两端的 CA 证书、本机证书、对端摘要和叶私钥。CA 私钥及 Server 凭据不进入状态库。叶私钥为**明文**，禁止上传、提交、写入日志或备份至公开服务。宿主须保护交换空间与文件系统。正常退出会清理暂存，进程异常终止可能在 `/dev/shm` 留下私有临时文件。
- The one-day lab certificates must still validate when reopening for launch. The round limit is 32. No automatic renewal, conversion, enrollment replacement or fallback to an older volume. The host, account, clock and fixed launcher are trusted. Checksums detect accidental damage. They cannot stop a privileged writer from replacing or rolling back the entire vault.
- 实验证书有效期一天，再次启动时仍须通过校验。最多 32 轮。不自动续签、迁移、更换登记或退回旧卷。实验信任宿主、账户、时钟及固定启动器。校验和可检测意外损坏，无法防止特权写入者整体替换或回滚状态库。

## Publication / 发布

1. `session(..., create=True, approve=True)` creates a fresh pair at generation zero. Reopening uses the same pins with `create=False`. One nonblocking exclusive directory lock covers validation, execution and publication. A read-only inspection also takes the lock. The launcher's checks for a fresh run differ from those for a resumed run.
2. `begin()` atomically publishes and synchronizes a dirty manifest before the first guest can launch. A missing, malformed or dirty manifest blocks further dispatch. The guest step requires separate consent and Rust Core checks.
3. After both guests stop and both serial logs pass independent checks, the launcher calls `commit(devices)`. Both volumes must have changed and the device labels must remain stable. Write and synchronize two new files, verify their hashes by reading them back, then atomically point the still-dirty manifest at both. Retire only the two verified prior inodes. Synchronize the directory, publish a clean manifest and synchronize again.
4. If any step fails, preserve the vault and both sets of evidence. The final rename may already be visible even if directory synchronization or report output fails. Never clear the marker, recreate a missing file, roll back or retry the comparison automatically. Use the [read-only inspector](inspect_store.py) with the matching Rust CLI. Extra files left by interrupted publication also block admission. The inspector reports consistency only and cannot repair, grant permission or establish physical power-loss durability.

1. `session(..., create=True, approve=True)` 创建初始代次为零的新卷对。重开时保持制品摘要不变并使用 `create=False`。校验、执行和发布共用一个非阻塞目录独占锁，只读核查同样需要取得此锁。启动器分别核对首次与后续启动条件。
2. 首台来宾启动之前，`begin()` 原子发布并同步未决清单。清单缺失、格式错误或仍处于未决状态都会阻断后续派发。来宾任务仍需独立授权和 Rust Core 裁决。
3. 双端均退出且两份串口记录独立核查通过后，启动器调用 `commit(devices)`。双卷均须有变化，设备标识须保持稳定。写入并同步两份新文件，回读核验摘要，再将仍处于未决状态的清单一次指向两份新卷。只移除核对过文件身份的两份旧卷。同步目录，发布已完成清单，再次同步。
4. 任一步骤失败后保留库与双端证据。即使目录同步或报告输出失败，最后一次替换也可能已经可见。不得清除标记、重建缺失文件、回滚或自动重做比较。使用配套 Rust CLI 和[只读检查器](inspect_store.py)核验。发布中断留下的额外文件同样会阻止准入。检查器仅报告一致性，不能修复、授权或证明实物掉电耐久性。

The vault checks each digest again on the exact bytes copied into anonymous guest memory. A changed second read prevents launch. If final publication fails after the clean manifest becomes visible, the vault attempts to mark the same **new** pair dirty, then raises `PublicationUncertain`. A continuing storage failure can prevent that safeguard. Even if a later inspection sees a clean pair, stop and reconcile the recorded generation against the evidence before considering another request.

将卷复制到来宾使用的匿名内存时，状态库对实际复制的字节再次核验摘要。第二次读取内容变化会阻止启动。若已完成清单可见后最终发布失败，状态库尝试将同一**新卷对**重新标记为未决，并抛出 `PublicationUncertain`。持续的存储故障可能使这项保护也失败。即使后续核查看到已完成的卷对，也须先停下，将代次与双方证据对账，再评估后续请求。

## Host tests / 宿主测试

Use the [Debian lab environment](IMAGE.md) from the repository root. The tests use disposable anonymous ext4 volumes, synthetic edits outside the superblock, real child processes and injected write failures. They cover role bindings, permission checks, process exit, conflicting access, partial publication, refusal after an uncertain launch and inspection without writes. They do not run QEMU, mount filesystems or interact with real devices.

在仓库根目录使用 [Debian 实验环境](IMAGE.md)运行。测试使用一次性匿名 ext4 卷，在超级块之外进行合成变更，启动真实子进程并注入写入故障。覆盖角色绑定、权限检查、进程退出、访问冲突、部分发布、未决启动后拒绝重开和只读核查。测试不启动 QEMU，不挂载文件系统，不操作真实设备。

```sh
python3 -B -W error -m unittest -v distribution.resident.test_vault
```
