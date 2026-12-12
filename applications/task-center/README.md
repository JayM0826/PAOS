# Offline PAOS Task Center

Export a page from an existing pilot database or [backup snapshot](../../docs/WP-042-LOCAL-SNAPSHOT.md) and open the HTML file in a browser.

The [local plan example](../../docs/WP-030-LOCAL-PLANS.md) creates a saved plan and runs to explore in the Task Center. The saved-plan table shows each plan ID, the number of consecutive steps with committed receipts, and the next step. Use the ID with `resume-plan` from the active database if the source JSON is missing.

```sh
paos pilot.db task-center > task-center.html
paos pilot-checkpoint.sqlite task-center > archive.html
```

On Windows Command Prompt, use the same commands with `paos.exe`. The page embeds all the assets it needs. Filter by run ID or status, select a run to view the simulated reading and linked audit events, and use the top button to switch between English and Chinese. The default language follows the browser. Keep reports in a private directory because the HTML includes the exported records.

The export reads up to 100 runs and 100 saved plans in ID order, including the first 20 linked events per run, in one SQLite read transaction. Use the displayed cursor with `paos pilot.db task-center <after-run-id>` or `paos pilot.db task-center --after-plan <after-plan-id>` to continue that list. To read later events for a run, use [run-history](../../docs/PILOT-001.md). The browser presents the state captured at export. The interface is read-only and runs offline.

---

# PAOS 离线任务中心

从已有试点数据库或[备份快照](../../docs/WP-042-LOCAL-SNAPSHOT.md)导出页面，然后用浏览器打开 HTML 文件。

可以运行[本地计划示例](../../docs/WP-030-LOCAL-PLANS.md)，在任务中心查看已保存的计划和运行记录。计划表显示计划 ID、有已提交回执的连续步骤数和下一步。原 JSON 丢失时，可用该 ID 在活动数据库上运行 `resume-plan`。

```sh
paos pilot.db task-center > task-center.html
paos pilot-checkpoint.sqlite task-center > archive.html
```

在 Windows 命令提示符中用 `paos.exe` 执行相同命令。页面所需资源随文件导出。可按运行 ID 或状态筛选，点选运行查看模拟读数和关联审计，使用顶部按钮切换中英文。默认语言跟随浏览器。HTML 包含导出的记录，请保存在私有目录。

导出在一个 SQLite 只读事务内按 ID 读取至多 100 条运行和 100 条计划，以及每条运行最早的 20 条关联审计。把页面显示的游标传给 `paos pilot.db task-center <after-run-id>` 或 `paos pilot.db task-center --after-plan <after-plan-id>`，可继续查看对应列表。查看某条运行后续的审计，请用 [run-history](../../docs/PILOT-001.md)。浏览器显示导出时的状态，页面只读且可离线打开。
