# WP-012: Linux ext4 reserve implementation candidate

## English

This is the first opt-in storage-reserve slice for the local PAOS pilot. It builds on the design reviewed in [PR #83](https://github.com/JayM0826/PAOS/pull/83) and the physical `SQLITE_FULL` baseline in [PR #118](https://github.com/JayM0826/PAOS/pull/118). It covers one Linux local database on a private ext4 directory. It does not complete CTS-049 or the PAOS storage architecture.

### Enable the profile

The database parent must be owned by the service account with mode `0700`; the initialized database must be a regular file with one hard link. Set `SQLITE_TMPDIR` in the shell or service manager **before starting every PAOS process that opens this database**. It must name that same private directory. The database directory and SQLite temporary directory must both be ext4 on the same device.

```sh
export SQLITE_TMPDIR=/var/lib/paos
paos /var/lib/paos/pilot.db init
paos /var/lib/paos/pilot.db storage-init 65536
paos /var/lib/paos/pilot.db storage-status
```

There is no automatic reserve-size default. `65536` bytes is the current minimum candidate and must remain qualified by the disposable ext4 test; operators may select a larger explicit value. The recovery path also requires at least 1 MiB of free ext4 space after re-creating the reserve. The Linux CI fixture reports the observed allocation and recovery-write headroom.

`storage-init` creates a preallocated same-directory reserve, a stable sidecar lock, and a profile marker. It changes the database format from `pilot-1` to `pilot-2`; older PAOS writers reject that format rather than bypassing the new storage admission path. The reserve profile is opt-in. Databases that have not enabled it keep the existing pilot behavior.

### Full-disk and recovery behavior

Every Core mutation checks the profile while holding the stable sidecar `flock`. The lock file is service-owned, mode `0600`, and is never removed or replaced. For the protected database, SQLite temporary storage is set to file mode and must use the validated `SQLITE_TMPDIR` path.

When a protected SQLite write returns `SQLITE_FULL`, the failed transaction unwinds first. The admission guard releases and syncs the reserve, writes a durable degraded marker, then attempts to record the degraded state and audit event. The missing/invalid reserve and marker both fail closed. Reads, status inspection, and snapshot/export remain available; new Core writes return `RESOURCE_EXHAUSTED` until recovery.

After freeing disk space, the operator supplies a stable, globally unique recovery ID and an explicit reserve size:

```sh
paos /var/lib/paos/pilot.db storage-recover recovery:incident-001 65536
```

Recovery preallocates and syncs the reserve before a bounded SQLite transaction stores the receipt, clears the database degraded flag, and appends the recovery audit event. It clears the sidecar marker last. A retry with the same ID and reserve size returns the stored receipt; reusing that ID with a different size or generation conflicts. If space is still insufficient, the database remains closed to writes.

### Review boundary

The physical ext4 loop-device fixture passed in [Linux CI run #566](https://github.com/JayM0826/PAOS/actions/runs/49117918046). It covers reserve release after a real `SQLITE_FULL`, unchanged invocation/quota state, degraded read-only behavior, recovery with a stable ID, duplicate recovery, competing writers, and process-abort cuts after reserve release, degraded-marker creation, reserve recreation, and recovery commit. The recorded run began with 4 MiB free for a 32 MiB transactional audit write; its recovery report recorded a 64 KiB reserve, 24 KiB recovery-transaction growth, and at least 1 MiB of recovery headroom. These measurements apply to this disposable CI fixture; they do not qualify every ext4 mount option, storage device, or sudden physical power loss. The database-owning service account and root remain trusted, and this local pilot reserve is not a backup or tamper-proof boundary. The x86_64 and ARM64 QEMU migration/crash suite also passed in [run #236](https://github.com/JayM0826/PAOS/actions/runs/49117918175).

All canonical system CTS remain tracked separately. CTS-049 is not complete because the remaining crash, recovery, and system-level acceptance cases have not been run.

## 中文

这是 PAOS 本地原型的首个可选存储预留切片，建立在 [PR #83](https://github.com/JayM0826/PAOS/pull/83) 的设计评审和 [PR #118](https://github.com/JayM0826/PAOS/pull/118) 的真实 `SQLITE_FULL` 基线之上。范围是一份位于私有 ext4 目录中的 Linux 本地数据库；它不代表 CTS-049 或 PAOS 存储架构已经完成。

### 启用配置

数据库父目录必须由后台账户持有，权限为 `0700`；已初始化数据库必须是只有一个硬链接的普通文件。每个会打开此数据库的 PAOS 进程启动前，都要在 shell 或服务管理器中设置 `SQLITE_TMPDIR`，并指向同一个私有目录。数据库目录和 SQLite 临时目录必须位于同一设备上的 ext4。

```sh
export SQLITE_TMPDIR=/var/lib/paos
paos /var/lib/paos/pilot.db init
paos /var/lib/paos/pilot.db storage-init 65536
paos /var/lib/paos/pilot.db storage-status
```

系统不会自动猜测预留容量。`65536` 字节是当前候选下限，必须由一次性 ext4 测试持续验证；操作者也可明确指定更大容量。恢复时，重新建立预留文件后还必须留有至少 1 MiB ext4 可用空间。Linux CI 夹具会报告实际分配和恢复写入所需余量。

`storage-init` 会创建同目录预留文件、稳定的旁路锁及配置标记，并将数据库格式从 `pilot-1` 升至 `pilot-2`。旧版 PAOS 写入程序会拒绝该格式，避免绕过新的存储准入流程。预留配置默认关闭；未启用的数据库保持原有原型行为。

### 磁盘写满与恢复

Core 的每项写入都在持有同一个稳定旁路 `flock` 时核验配置。锁文件由后台账户持有，权限为 `0600`，不会删除或替换。受保护数据库将 SQLite 临时存储设为文件模式，并要求使用已核验的 `SQLITE_TMPDIR` 路径。

受保护 SQLite 写入返回 `SQLITE_FULL` 时，失败事务先退出。准入锁随后释放并同步预留空间，写入持久降级标记，再尝试记录数据库降级状态与审计事件。预留文件缺失或不合规都会关闭写入。只读查询、状态检查和快照/导出仍可使用；恢复前，新的 Core 写入返回 `RESOURCE_EXHAUSTED`。

操作者清出磁盘空间后，提供稳定且全局唯一的恢复 ID 和明确容量：

```sh
paos /var/lib/paos/pilot.db storage-recover recovery:incident-001 65536
```

恢复流程先预分配并同步预留文件，再通过有界 SQLite 事务保存回执、清除数据库降级标记并追加恢复审计事件，最后才清除旁路标记。使用相同 ID 和容量重试会返回已存回执；同一 ID 对应不同容量或代次时会冲突。磁盘空间仍不足时，数据库继续禁止写入。

### 评审边界

真实 ext4 loop 设备夹具已在 [Linux CI run #566](https://github.com/JayM0826/PAOS/actions/runs/49117918046) 通过。它覆盖实际 `SQLITE_FULL` 后释放预留、调用与配额保持不变、降级只读、稳定 ID 恢复、重复恢复、竞争写入，以及预留释放、降级标记创建、预留重建和恢复提交后的进程强制中止切点。该次记录显示：写入 32 MiB 审计事务前有 4 MiB 可用空间；恢复报告预留 64 KiB、恢复事务增长 24 KiB，且至少保留 1 MiB 恢复余量。这些测量只适用于此次一次性 CI 夹具，不代表覆盖所有 ext4 挂载配置、存储设备或真实物理断电。数据库所属后台账户和 root 仍在信任边界内；本地预留机制不是备份，也不能防篡改。x86_64 和 ARM64 的 QEMU 迁移/崩溃套件也已在 [run #236](https://github.com/JayM0826/PAOS/actions/runs/49117918175) 通过。

89 项规范系统 CTS 仍单独追踪。由于崩溃、恢复和系统级验收尚未全部运行，CTS-049 仍未完成。
