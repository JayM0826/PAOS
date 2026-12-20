# Inspect a saved Core database / 查阅 Core 历史库

Use the [archive command](archive.py) as the ordinary Linux account that owns
the store. Run from a trusted repository root. The command works offline.
It creates a **new, read-only archive** on both save and restore. It never
starts a service, replays a task or replaces the active database.

请在可信仓库根目录下，以持有数据库的普通 Linux 账户运行[归档命令](archive.py)。
命令可离线使用。保存与恢复都会**新建只读归档**，不会启动服务、重放任务或替换活动库。

## Before running / 操作前

- Stop dispatch, workers and **all clients**. Keep exclusive control of the
  files and directories throughout. Use the exact domain identifier, canonical
  absolute paths, existing `0700` private directories, a `0600` source and
  absent targets. Supply no secrets on the command line. The shell can keep
  arguments in history.
- Use Python 3.11+ with SQLite STRICT tables, serialization and deserialization.
  The [storage rules](STORAGE.md) require Linux `O_TMPFILE`, `/proc/self/fd`,
  a v2 database in rollback mode, no sidecar files and a maximum of 16 MiB.
  Protect archives as plaintext copies of private history.

- 停止派发、工作进程及**所有客户端**。全程独占目录与文件。使用准确的域标识、
  规范绝对路径、已有的 `0700` 私有目录、`0600` 源文件和未占用的目标名。
  命令行参数可能进入历史记录，禁止输入秘密。
- 使用 Python 3.11 及以上版本，SQLite 需支持 STRICT 表、序列化和反序列化。
  [存储规则](STORAGE.md)要求 Linux 支持 `O_TMPFILE` 和 `/proc/self/fd`，
  v2 数据库采用回滚日志模式，无残留日志或共享内存文件，大小不超过 16 MiB。
  归档为明文，须按私有历史数据保护。

## Save / 保存

In this example `LIVE` is the stopped active store, `SAVED` a new archive
path and `OWNER` the domain identifier. Set these variables in your shell.

下例中，`LIVE` 是已停止使用的活动库，`SAVED` 是新的归档路径，`OWNER` 是域标识。
在当前终端设置这些变量。

```sh
python3 -B -m distribution.continuity.archive save "$LIVE" "$SAVED" "$OWNER"
```

On success, stdout contains one JSON object with `operation` equal to `save`,
`archived` equal to `true` and `sha256` equal to the 64 lowercase hexadecimal
digits identifying the saved bytes. Keep that value with the domain and
checkpoint in a **separate trusted record**. It cannot prove freshness.

成功时，标准输出是一行 JSON，其中 `operation` 为 `save`，`archived` 为 `true`，
`sha256` 为归档文件的 64 位小写十六进制摘要。请将摘要、域及检查点存入
**独立可信记录**。摘要本身无法证明时效。

## Restore and inspect / 恢复并检查

Set `PIN` from that independent record and `COPY` to a fresh path. Do not
derive the expected digest from the file being recovered. Set `PAOS` to a
trusted Core executable. Check the restore exit status and the returned
`sha256` before running the read command.

从独立记录取得 `PIN`，将 `COPY` 设为新路径。禁止从待恢复文件自行推导预期摘要。
将 `PAOS` 设为可信 Core 可执行文件路径。先核对恢复退出状态和返回的 `sha256`，
再运行只读查询。

```sh
python3 -B -m distribution.continuity.archive restore "$SAVED" "$COPY" "$OWNER" --sha256 "$PIN"
```

```sh
printf '%s\n' '{"op":"store_info"}' | "$PAOS" system-read "$COPY" "$OWNER"
```

Expect `operation` equal to `restore` and the verified digest from the first
command. Require `version` equal to `2` and `archived` equal to `true` inside
the second command's `ok` object. Use [Core queries](../../docs/GENERAL-CORE.md)
for historical inspection only. Never use archived grants as current permission.

第一条命令应返回 `operation` 为 `restore` 和已核验的摘要。第二条命令的 `ok` 对象中，
`version` 应为 `2` 且 `archived` 为 `true`。仅用 [Core 查询](../../docs/GENERAL-CORE.md)
查阅历史，禁止把归档授权当作当前权限。

## Failures and checks / 故障与验证

Exit 0 indicates success. Exit 2 reports `invalid_arguments` and exit 1
reports `archive_failed` as a JSON error on stderr. The command omits paths
and domain identifiers from reports. On interruption, a missing acknowledgment
or any failure, inspect the target before proceeding. A file may be visible
even after a directory sync failure. Isolate uncertain output. Never retry
over an existing file or remove a journal to force export.

退出码 0 表示成功。退出码 2 对应 `invalid_arguments`，退出码 1 对应
`archive_failed`，错误以 JSON 写入标准错误流。报告省略路径和域标识。
中断、缺失确认或任何失败后，请先检查目标。即使目录同步失败，目标文件也可能已可见。
请隔离结果不明的文件。禁止覆盖重试，禁止通过删除日志强制导出。

Run the subprocess tests with a trusted CLI build. / 用可信 CLI 构建运行跨进程测试。

```sh
PAOS_CORE_CLI="$PAOS" python3 -B -m unittest -v distribution.continuity.test_archive
```
