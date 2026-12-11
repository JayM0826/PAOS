# Offline PAOS Task Center

Export a page from an existing pilot database or [backup snapshot](../../docs/WP-042-LOCAL-SNAPSHOT.md) and open the HTML file in a browser.

The [local plan example](../../docs/WP-030-LOCAL-PLANS.md) creates runs to explore in the Task Center.

```sh
paos pilot.db task-center > task-center.html
paos pilot-checkpoint.sqlite task-center > archive.html
```

On Windows Command Prompt, use the same commands with `paos.exe`. The page embeds all the assets it needs. Filter by run ID or status, select a run to view the simulated reading and linked audit events, and use the top button to switch between English and Chinese. The default language follows the browser. Keep reports in a private directory because the HTML includes the exported records.

The export reads up to 100 runs in run ID order and the first 20 linked events per run in one SQLite read transaction. To export the next page, pass the displayed cursor to `paos pilot.db task-center <after-run-id>`. To read later entries for a run, use [run-history](../../docs/PILOT-001.md). The browser presents the state captured at export. The ordinary interface is read-only and runs offline.

---

# PAOS 离线任务中心

从已有试点数据库或[备份快照](../../docs/WP-042-LOCAL-SNAPSHOT.md)导出页面，然后用浏览器打开 HTML 文件。

可以运行[本地计划示例](../../docs/WP-030-LOCAL-PLANS.md)，在任务中心查看生成的运行记录。

```sh
paos pilot.db task-center > task-center.html
paos pilot-checkpoint.sqlite task-center > archive.html
```

在 Windows 命令提示符中用 `paos.exe` 执行相同命令。页面所需资源随文件导出。可按运行 ID 或状态筛选，点选运行查看模拟读数和关联审计，使用顶部按钮切换中英文。默认语言跟随浏览器。HTML 包含导出的记录，请保存在私有目录。

导出在一个 SQLite 只读事务内按运行 ID 读取至多 100 条运行，以及每条运行最早的 20 条关联审计。导出下一页时，把页面显示的游标传给 `paos pilot.db task-center <after-run-id>`。查看某条运行后续的审计，请用 [run-history](../../docs/PILOT-001.md)。浏览器显示导出时的状态，页面只读且可离线打开。
