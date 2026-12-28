# Review the next step after an interruption / 中断后审核下一步

Copy [paos_replan.py](paos_replan.py) outside the checkout. The reviewer needs only Python 3.11+ and the standard library. It handles `survey`, `audit` and `guard`. Each process starts empty. It cannot grant access, send commands or verify who exported the snapshots.

将 [paos_replan.py](paos_replan.py) 复制到仓库外。审核器仅依赖 Python 3.11 及以上版本的标准库，支持上述三类目标。每次启动都不读取本地历史。它无法授权、发送命令或验证快照来源。

## Try a changed document / 尝试文档版本变化

In a private [Full console](../../distribution/unified/AGENT_CLI.md), check `goal show 1` followed by `resource list`. Substitute the real goal ID. Copy the two fresh, single-line JSON replies in that order to a private ASCII file named `review.jsonl`. The inventory includes filenames. Keep it local. To try the reviewer alone, use this synthetic sample.

在私有 [Full 控制台](../../distribution/unified/AGENT_CLI.md) 中依次执行 `goal show 1` 和 `resource list`，请替换实际目标号。将最新的两行 JSON 响应按顺序保存到本地私有 ASCII 文件 `review.jsonl`。清单含文件名，请勿上传。单独试用时可以用以下合成样本。

```jsonl
{"ok":true,"data":{"id":1,"goal":"survey","actor":"alpha","epoch":1,"name":"note","version":1,"caps":["memory.read","file.inspect","file.protect"],"tasks":[1,2],"status":"paused"}}
{"ok":true,"data":[{"cap":"memory.read","name":"","version":0},{"cap":"file.inspect","name":"note","version":2},{"cap":"file.protect","name":"note","version":2}]}
```

Linux

```sh
python3 -I -S -B paos_replan.py < review.jsonl
```

Windows PowerShell

```powershell
Get-Content -LiteralPath .\review.jsonl | py -3 -I -S -B .\paos_replan.py
```

Expect `Review | goal replan 1 2`. Confirm the actor, epoch, file, current version and earlier task receipts in the trusted console before considering that command. The memory sample survives. Task 2 remains in `superseded` as a historical inspection. Its grant was already charged.

预期输出为 `Review | goal replan 1 2`。先在可信控制台核对主体、代次、文件、当前版本及历史任务回执，再决定是否执行。内存采样会保留，任务 2 作为旧版检查保存在 `superseded` 中，已扣的授权次数不会退回。

## Resume / 恢复

After a replan, app upgrade or restart, export both replies again. A survey with `version=2`, `tasks=[1]` and `superseded=[2]` should yield `Review file.inspect | goal step 1 G`. The operator must independently approve the next action and check a matching grant before replacing `G`. Check the resulting receipt before proceeding to protection. Never pipe the output into a shell or the console. If an outcome is uncertain, stop and reconcile it. A missing proposal never authorizes a retry.

重规划、应用升级或重启后重新导出两条响应。若巡检的 `version=2`、`tasks=[1]` 且 `superseded=[2]`，应得到 `Review file.inspect | goal step 1 G`。操作员应独立批准下一步并核对匹配授权，再替换 `G`。先核对新检查回执，再考虑保护文档。禁止将输出通过管道送入命令行或控制台。结果未决时应停止并核对。没有建议也不代表可以重试。
