# Import one offline volume / 离线导入单个旧卷

Run from the repository root on Linux. Stop the old guest and writers first.
Use a trusted, initialized 1 MiB **regular file** in a private directory. Check
the source image and its backup against your own trusted copy. Keep the original.
The importer accepts `home-v1` or `agent.2`, never devices or live sessions.
Checksums detect accidental damage. They cannot authenticate source data or
detect replacement of the complete image with an older one.

请从 Linux 仓库根目录运行。先关闭旧来宾和所有写入者。只选用私有目录中可信、
已初始化的 1 MiB **普通文件**。用自己的可信副本核对原卷和备份，保留原卷。
仅接受 `home-v1` 或 `agent.2`，不支持设备或在线会话。摘要可以检测意外损坏，
无法证明来源或识别整卷被替换成旧版本。

```sh
umask 077
python3 -B -m distribution.unified.domain_migrate old.img new.img --fresh
```

`--fresh` requires a nonexistent destination. Without it the destination must be
a distinct, single-link, private regular file owned by the current user and
already initialized with `agent_store.blank()`. The source uses a shared
read-only lease. The new image uses an exclusive lease and a single verified
publication. The command prints only source format, total files, projected
files, archive-only files and historical task counts. It never starts a guest,
restores a credential, contacts a provider or runs a task.

`--fresh` 要求目标不存在。省略该选项时，目标必须是当前用户拥有、仅有一个
硬链接、其他用户无权访问的独立普通文件，并已用 `agent_store.blank()` 初始化。
旧卷只读且只加共享锁。新卷独占，一次发布后回读核对。命令仅输出格式、文件总数、
可用文件数、仅归档文件数和历史任务数，不启动来宾、不恢复凭据、不联网、不执行任务。

For a new `play_agent` session, use an empty dedicated directory and the
trusted SHA-256 of the **target boot image**, verified separately. On Linux
with user xattrs, the importer binds the new volume only after publication,
readback and domain validation succeed. Reopen that session without
`--fresh`. An unpinned file is for offline use.

若要给 `play_agent` 创建可恢复会话，请单独核验**目标启动镜像**的 SHA-256。
在支持用户扩展属性的 Linux 文件系统中使用空的专用目录。新卷发布、回读及域校验
全部成功后才会绑定启动镜像。
启动时以已有会话恢复，不加 `--fresh`。未绑定文件仅供离线使用。

```sh
mkdir -m 700 new-session
python3 -B -m distribution.unified.domain_migrate old.img new-session/agent.img \
  --fresh --image-sha256 "$trusted_target_sha256"
```

## Data rules / 数据规则

* **Home** retains the complete decoded snapshot under `legacy.snapshot`,
  including identity, generation, both folders, Meter and all task records.
  Archived permissions never become grants. Only printable ASCII text of
  1–80 characters becomes an editable version-1 file. Empty, Chinese or longer
  documents stay intact in the private archive. No transliteration or truncation.
* **Home** 在 `legacy.snapshot` 中完整保留解码后的身份、代数、两个目录、Meter
  和任务原始记录。旧授权不生效。仅 1–80 个可打印 ASCII 字符的文档生成可编辑的
  第 1 版副本。空文档、中文和超长文档仅在私有归档中原样保留，不转写、不截断。
* `legacy.mapping[folder][name]` holds the destination name or `null` for archive
  only. Process `root` then `work`, sorting names in each. Keep compatible names.
  For conflicting or digit-leading names use the next free `import1`, `import2`,
  etc., reserving all original names first.
* `legacy.mapping[目录][原名]` 保存新名，`null` 表示仅归档。先处理 `root` 再处理
  `work`，各目录内按原名排序。合法名称优先保留。同名冲突或数字开头时，跳过
  全部原名，依次分配可用的 `import1`、`import2` 等。
* **agent.2** retains its original private snapshot and copies documents, versions,
  protections and task history. Draft and approved copies become revoked.
  Uncertain outcomes remain uncertain. No imported task has a live binding.
  Existing history counts toward the 128-task limit. Import never prunes it.
* **agent.2** 保留原始私有快照，并复制文件、版本、保护和任务历史。副本中草稿及
  已批准任务转为已撤销，未决仍为未决。导入的任务没有有效绑定。已有历史计入
  128 项上限，导入不会删减记录。

## Failure and rollback / 失败与回退

On interruption, stop and inspect the destination offline with
`agent_store.Store.load()` and `domain_service.validate(state)`. If valid and
published, compare the private archive with the original before use. A pending
or damaged image is rejected. Set it aside without overwriting it. No automatic
retry or activation occurs. For rollback before new work, retain the new image
separately and return to the untouched old format with its original software.
Old grants on the source are unchanged. Review them before resuming. After
new work starts, reconcile separately. There is no reverse sync or automatic
merge. Never run both histories in parallel.

中断后先停止，离线使用 `agent_store.Store.load()` 和 `domain_service.validate(state)`
检查新卷。若发布完成且有效，使用前核对私有归档与原卷。未完成发布或损坏的卷会被
拒绝，保留现场，不要覆盖。不会自动重试或激活。新卷尚未开展工作时，可单独保留
新卷，用原软件打开未改动的旧卷。旧卷中的授权没有变化，恢复前应重新核查。
新卷已发生变更时须另行对账，不提供反向同步或自动合并，禁止并行运行两份历史。
