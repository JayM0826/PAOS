# Cold Core archives / Core 冷归档

[ADR-038](../../spec/adr/ADR-038-continuity.md) · [Core](../../docs/GENERAL-CORE.md) · [Implementation / 实现](snapshot.py)

Use these archives to inspect historical receipts after an interruption. Both
outputs keep the recorded events, holds, identities and grants as history.
The Rust Core rejects writable opens, identity verification and task authorization
on either archive. An older archive can show an identity that is now suspended.
Only the active store can resolve current authority.

中断后可用归档查阅历史回执。两份输出均保留当时的事件、预留额、身份和授权记录。
Rust Core 拒绝对任一归档进行读写打开、身份验证和任务授权检查。
旧归档可能显示现在已经暂停的身份。当前权限须以活动库为准。

## Operator procedure / 操作步骤

1. Stop dispatch, workers and **all** database clients. Keep both directories
   and their ancestors under exclusive operator control until verification ends.
   Use an ordinary Linux account, canonical absolute `Path` objects, existing
   private parent directories (`0700`) and a single-link regular file (`0600`),
   all owned by that account. The active store must be v2, at most 16 MiB,
   in SQLite rollback mode. If a journal, WAL or shared memory file exists,
   stop and investigate with the matching Core. Never delete it to force export.

   停止派发、工作进程和**所有**数据库客户端。直到核查完成，操作者须独占源目录、
   目标目录及其上级路径。用普通 Linux 账户及规范绝对路径 `Path`，直接父目录须已存在
   且权限为 `0700`，库文件须为单链接普通文件且权限为 `0600`，均属该账户。
   活动库须为 v2、至多 16 MiB，使用 SQLite 回滚日志模式。若有回滚日志、WAL 或
   共享内存文件，停止操作并用匹配版本的 Core 排查，禁止删除这些文件强行导出。

2. Call `snapshot.save(live, archive, owner)`. Preserve the returned lowercase
   SHA-256 digest of the **archive** together with its domain and checkpoint in
   a separate trusted record. The original store is unchanged. Protect the
   archive like the original, including residual SQLite pages. It is plaintext.

   调用 `snapshot.save(live, archive, owner)`。将返回的**归档**小写 SHA-256
   摘要连同域及检查点保存在独立可信记录中。源库保持不变。归档为明文，
   可能包含 SQLite 残留页，须按原库级别保护。

3. Obtain the expected digest independently. Call
   `snapshot.restore(archive, recovered, owner, digest)` with a **new** target.
   Inspect with `paos system-read PATH OWNER` using `{"op":"store_info"}`.
   Require `{"ok":{"version":2,"archived":true}}` before reading receipts.
   Never point a live service at either output. For a v1 store, follow the
   [separate upgrade procedure](../../spec/adr/ADR-038-continuity.md).

   从独立记录取得预期摘要，调用 `snapshot.restore(archive, recovered, owner, digest)`
   写入**新**目标。用 `paos system-read PATH OWNER` 查询 `{"op":"store_info"}`，
   确认返回 `{"ok":{"version":2,"archived":true}}` 后再查看回执。禁止让活动服务
   使用任一输出。v1 库请遵循[单独的升级流程](../../spec/adr/ADR-038-continuity.md)。

## Failure handling / 失败处理

The helper checks the pinned bytes before parsing a restore. It validates both
images in memory against the domain, version, archive flag, reviewed schema,
SQLite integrity and foreign keys. It syncs and reads back an unnamed file,
links it without replacing a name, then syncs the directory and rechecks the
paths and bytes. Linux must support `O_TMPFILE` and linking via `/proc/self/fd`.
Both APIs raise `RuntimeError` on verification or I/O failure. A crash, directory
sync failure or detected race after linking can leave a visible target. Isolate
that file and verify the original before making a fresh attempt. Never overwrite
an ambiguous result.

恢复前先比对预存摘要，再解析文件。源与目标均在内存中核查域、版本、归档标志、
经评审的库结构、SQLite 完整性与外键。先同步并回读匿名文件，再创建不覆盖已有名称的
链接，随后同步目录并复核路径和内容。Linux 需支持 `O_TMPFILE` 与经 `/proc/self/fd`
建立链接。验证或读写失败时两项接口均抛出 `RuntimeError`。链接建立后若崩溃、
目录同步失败或检测到竞争，目标文件可能仍可见。隔离该文件并核查原件，再另选新目标。
禁止覆盖结果不明的文件。

`archived=1` is enforced by Core. File permissions remain `0600`. A writer
with access to the same account can modify the database. A digest alone cannot
establish freshness, authorize failover or protect against a rollback of both
the file and the trusted record. Encrypted backup, a separate recovery root,
authority transfer and revocation reconciliation remain open for REQ-027.
CTS-027 and CTS-044 remain `not_run`.

`archived=1` 由 Core 执行，文件权限仍为 `0600`。同一账户下的写入者仍可改库。
摘要本身不能证明时效、授权接管或防范文件与可信记录同时回退。REQ-027 所需的加密备份、
独立恢复根、权威转移与撤权核对仍待完成。CTS-027 和 CTS-044 保持 `not_run`。

## Reproduce / 复验

From the repository root use Python 3.11+ with SQLite STRICT tables and
`serialize`/`deserialize`, plus a trusted private CLI build. With no
`PAOS_CORE_CLI`, the tests skip. Review schema changes in
[store.rs](../../crates/paos-core/src/system/store.rs) before updating
`_SCHEMA`. Recompute `_schema_digest` on a fresh reviewed `system-init` store.
It covers ordered SQLite schema rows including indexes and views, independent
of physical root pages. The archive digest covers every byte.

在仓库根目录使用 Python 3.11 及以上、支持 STRICT 表及 `serialize`/`deserialize`
的 SQLite 和私有可信 CLI 构建。未指定 `PAOS_CORE_CLI` 时测试跳过。更新 `_SCHEMA`
前请评审 [store.rs](../../crates/paos-core/src/system/store.rs) 的结构变更，再对经评审
版本的 `system-init` 新库计算 `_schema_digest`。结构摘要涵盖按序排列的 SQLite 结构记录，
含索引和视图，与物理根页无关。归档摘要则覆盖全部字节。

```sh
PAOS_CORE_CLI="$PWD/target/debug/paos" python3 -B -m unittest -v distribution.continuity.test_snapshot
```
