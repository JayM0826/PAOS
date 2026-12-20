# Core v1 → v2 · Operator procedure / 操作者升级手册

[Private CLI / 私有命令行](GENERAL-CORE.md) · [Decision / 决策](../spec/adr/ADR-038-continuity.md) · [Store checks / 开库检查](../crates/paos-core/src/system/mod.rs)

## 1. Stop and inspect / 停机核查

Use the trusted Linux v2 CLI from the repository root. Stop dispatch, schedulers, workers and **all** database clients. Keep them stopped throughout. Set `PAOS` to the executable, `DB` to the original General Core database, `OWNER` to its existing domain and `BACKUP` to a new protected directory name. Use canonical absolute paths under exclusive operator control. The non-root operator must own the immediate directories (`0700`) and single-link regular files (`0600`).

在仓库根目录使用受信 Linux v2 命令行。停止派发、调度器、工作进程和**全部**数据库客户端，全程保持停机。`PAOS` 指向可执行文件，`DB` 指向通用 Core 原库，`OWNER` 为原域名，`BACKUP` 为将要新建的受保护目录。使用操作者独占的规范绝对路径。直接父目录（`0700`）和单链接普通文件（`0600`）须归该非特权操作者所有。

Reserve the suffixes `-journal`, `-wal` and `-shm`. **Stop if any companion file exists.** Preserve the whole set. SQLite may need the rollback journal to undo an incomplete transaction, which a read-only open cannot do. Investigate using the matching Core before restarting this procedure. Never discard the journal or copy just the main file in that state.

保留 `-journal`、`-wal`、`-shm` 后缀，库名不得使用。**发现任一附属文件即停止**，整组保留。SQLite 可能需要回滚日志撤销未完成的事务，只读开库无法完成此操作。先用匹配版本的 Core 排查，再从头开始。禁止丢弃日志或在此状态下单独复制主文件。

```sh
printf '%s\n' '{"op":"store_info"}' | "$PAOS" system-read "$DB" "$OWNER"
```

Require `ok` with `version=1`, `archived=false`. Check every JSON reply and exit status. An operation can return `error` with exit code zero. For active v2 skip to step 4. Keep archives read-only.

确认 `ok` 中 `version=1`、`archived=false`。逐行核查 JSON 回复和退出码。退出码为零时操作仍可能返回 `error`。活动 v2 库直接转第 4 步。归档只读。

## 2. Back up v1 offline / 离线备份 v1

On a cleanly closed v1 store, create a new directory on protected storage. Require a byte match and a readable v1 copy before continuing. Keep the copy offline. It contains old grants.

仅对已正常关闭的 v1 库操作。在受保护存储上新建目录，确认副本逐字节一致且可按 v1 读取后再继续。副本包含旧授权，须离线保管。

```sh
(
  set -eu
  umask 077
  for suffix in -journal -wal -shm; do
    test ! -e "$DB$suffix" && test ! -L "$DB$suffix" || exit 1
  done
  mkdir -m 700 -- "$BACKUP"
  cp -- "$DB" "$BACKUP/v1.db"
  sync -f "$BACKUP/v1.db"
  cmp -- "$DB" "$BACKUP/v1.db"
  printf '%s\n' '{"op":"store_info"}' | "$PAOS" system-read "$BACKUP/v1.db" "$OWNER"
)
```

## 3. Upgrade once / 一次性升级

```sh
"$PAOS" system-upgrade "$DB" "$OWNER" </dev/null
printf '%s\n' '{"op":"store_info"}' | "$PAOS" system-read "$DB" "$OWNER"
```

The upgrade commits before reading stdin. Require `version=2`, `archived=false`. The transaction includes step 4's interruption handling. On failure or lost acknowledgment, keep clients stopped and inspect the version and events before deciding what happened. Never overwrite the active store with the backup or run old clients against v2.

升级在读取标准输入前提交。确认 `version=2`、`archived=false`。迁移事务已包含第 4 步的中断处理。失败或应答丢失时保持停机，先核查版本与事件再判断结果。禁止用备份覆盖活动库，禁止旧客户端连接 v2。

## 4. Recover interrupted work / 处理中断任务

For a **separate unexpected stop** on active v2, after all workers and clients exit, run the following once. Ordinary `system-open` leaves task state intact. Skip this command after a successful upgrade.

仅当活动 v2 库**另遇异常停机**时，待工作进程和客户端全部退出后执行一次。普通 `system-open` 保留任务状态。刚完成升级时跳过此命令。

```sh
printf '%s\n' '{"op":"recover_interrupted"}' | "$PAOS" system-open "$DB" "$OWNER"
```

Review [counts and events](RESTART.md). Both paths revoke every active grant, stop running services and mark running tasks `UNKNOWN`. Keep receipts and outstanding holds. Check `inspect`, `hold` and `balance` before resuming. Reconcile unknown effects before any retry. Cancel or replan ready work and obtain fresh grants.

核对[计数与事件](RESTART.md)。两条路径均撤销全部有效授权、停止运行中的服务，并将运行中的任务标为 `UNKNOWN`。保留回执和未决预留。用 `inspect`、`hold` 和 `balance` 复核后再恢复派发。效果未明须先对账，禁止盲目重试。待执行任务须取消或重新规划并取得新授权。

## 5. Archive v2 history / 归档 v2 历史

Core requires SQLite format 3 with header bytes 18–19 equal to `01 01` (zero-based), DELETE journaling, the expected schema, domain and valid integrity and foreign keys. The [archive tool](../distribution/continuity/ARCHIVE.md) additionally limits each image to 16 MiB. Keep all clients stopped, use fresh absolute paths `SAVED` and `RESTORED`, and protect plaintext outputs.

Core 要求 SQLite 格式 3，文件头偏移 18、19（从零计）均为 `01`，日志模式为 DELETE，表结构和域匹配，完整性和外键检查通过。[归档工具](../distribution/continuity/ARCHIVE.md)另限制每个库文件至多 16 MiB。保持所有客户端停止，`SAVED` 和 `RESTORED` 使用未占用的绝对路径，保护明文输出。

```sh
python3 -B -m distribution.continuity.archive save "$DB" "$SAVED" "$OWNER"
```

Keep the returned `sha256` with the domain and checkpoint in a separate trusted record. Retrieve `DIGEST` from that record at restore time.

将返回的 `sha256` 连同域和检查点另存于独立可信记录。恢复时从该记录取得 `DIGEST`。

```sh
python3 -B -m distribution.continuity.archive restore "$SAVED" "$RESTORED" "$OWNER" --sha256 "$DIGEST"
printf '%s\n' '{"op":"store_info"}' | "$PAOS" system-read "$RESTORED" "$OWNER"
```

Expect `version=2`, `archived=true`. Both outputs are for [historical inspection](../distribution/continuity/STORAGE.md) only. A digest match cannot establish current authority. Never activate a restored copy or clear the archive flag.

应返回 `version=2`、`archived=true`。两份输出仅供[历史核查](../distribution/continuity/STORAGE.md)。摘要一致无法证明当前权限。禁止启用恢复副本或清除归档标志。
