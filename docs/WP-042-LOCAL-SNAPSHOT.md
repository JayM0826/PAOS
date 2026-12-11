# Export a local pilot snapshot

An operator can export the committed state of the PILOT-001 database and inspect the exported file. The command requires a new output filename in an existing private directory on a local filesystem that supports hard links. Choose a destination whose OS permissions already restrict access to the operator. On Unix, the command also sets the snapshot file to mode 0600.

```sh
paos pilot.db snapshot pilot-checkpoint.sqlite
paos pilot-checkpoint.sqlite snapshot-info
```

The result shows the snapshot format, source database format, SQLite integrity result, last audit sequence number and committed counters. The SQLite snapshot includes grant states, domain epochs, runs, receipts, quota and audit rows. SQLite captures committed state even while the source has an active write-ahead log. The command stages the copy beside the destination, labels it `pilot-snapshot-1`, checks the SQLite structure, flushes its data and publishes it without opening an existing destination. A killed exporter may leave a private staging directory in the output directory. [SQLite online snapshot methods](https://sqlite.org/backup.html)

Normal CLI and daemon commands reject the snapshot format. Inspect the file with `snapshot-info` and keep using the original database for the pilot. The file contains local simulation data in plaintext. This work exercises local export under WP-042 and part of REQ-027. Encrypted manifests, retention, revocation reconciliation, recovery-key management and restoring devices under a new security term need separate implementation and acceptance. The snapshot lacks a cryptographic integrity proof.

---

# 导出本地试点快照

操作者可以导出 PILOT-001 数据库的已提交状态，再检查导出的文件。请在一个已存在的私有目录中指定新文件名，目录所在的本地文件系统须支持硬链接。使用操作系统权限限制该目录的访问范围。在 Unix 上，命令也会把快照文件设为仅拥有者可读写的 0600。

```sh
paos pilot.db snapshot pilot-checkpoint.sqlite
paos pilot-checkpoint.sqlite snapshot-info
```

结果显示快照格式、源库格式、SQLite 完整性检查结果、最后一条审计序号及已提交计数。SQLite 快照包含授权状态、域安全纪元、运行、回执、配额和审计记录。即使源库的预写日志仍在使用，也只导出已提交状态。命令在目标旁准备临时副本，标记为 `pilot-snapshot-1`，校验 SQLite 结构并刷盘，再发布到新文件名。导出进程被强制结束时，输出目录可能留下私有暂存目录。[SQLite 在线快照方式](https://sqlite.org/backup.html)

普通 CLI 和后台拒绝打开该快照格式。请用 `snapshot-info` 检查文件，试点继续使用原库。文件以明文保存本地模拟数据。当前覆盖 WP-042 的本地导出及 REQ-027 的一部分。加密清单、保留策略、撤权对账、恢复密钥和以新安全任期恢复设备仍待实现和验收。快照的检查范围是 SQLite 数据结构完整性。
