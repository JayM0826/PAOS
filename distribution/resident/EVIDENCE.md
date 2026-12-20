# 常驻联验证据核查 / Resident evidence checks

[联验驱动 / Runner](RUN.md) · [核查工具 / Checker](evidence.py) · [合成测试 / Synthetic tests](test_evidence.py)

在仓库根目录用 Python 3.11 及以上版本运行。只读取已结束、停止写入的本地实验目录。命令不会启动来宾、访问网络或修改证据。输出重定向到实验目录之外。

Run from the repository root with Python 3.11 or newer. Use private local directories after the runner has closed all files. The checks operate offline and leave the evidence untouched. Redirect output outside the input directories.

```sh
python3 -B -m unittest -v distribution.resident.test_evidence
python3 -B -m distribution.resident.evidence --mode smoke "$smoke"
python3 -B -m distribution.resident.evidence "$smoke" "$reconnect" "$reboot" "$soak"
```

单项用 `--mode` 指定下表任一场景。四项联验省略该参数，按表中顺序提供四个目录。Python 接口为 `check(directory, mode="smoke")` 和 `check(smoke, reconnect, reboot, soak)`。每个目录须含当前驱动原样写出的 `report.json` 和 `boot-NN` 子目录。每轮均须有 `desktop.log`、`edge.log`。允许仅复制报告和串口记录。若某轮附带截图，须保留该轮完整的截图文件名集合。文件大小有上限，拒绝链接、额外文件和未换行的末帧。

For one trial, use `--mode` with a row below. For all four, omit the flag and supply the directories in table order. The Python calls are `check(directory, mode="smoke")` and `check(smoke, reconnect, reboot, soak)`. Preserve the current runner's original `report.json` and `boot-NN` subdirectories containing `desktop.log` and `edge.log`. Serial-only copies may omit screenshots. When included, each boot requires the full set of capture names. Inputs are size bounded. Linked files, extras and unterminated serial tails fail validation.

| 模式 / Mode | 验收记录 / Required observations |
| --- | --- |
| `smoke` | 两次拒绝、两次完成、工作进程和界面重启、八页、撤销与轮换。Two denials, two completions, worker and panel restarts, eight pages, revocation and rotation. |
| `reconnect` | 完成 1、一次错误、完成 2，间隔至少 12 秒。Completion 1, one error, completion 2, spanning at least 12 seconds. |
| `reboot` | 首次启动后十次冷重启，两端标识稳定，序号持续递增。权限只确认一次，每轮完成一项。Ten cold restarts after initial boot. Both role labels stay stable, counters advance, approval occurs once and one task completes per boot. |
| `soak` | 100 次完成，逐项核对调度偏移，第 1 到第 100 次至少 1,800,000 毫秒。100 completions with paced offsets, spanning at least 1,800,000 ms from the first to the last. |

核查每台来宾的 UEFI USB 启动、地址、恢复计数、完整事件顺序、停止和正常退出。每轮 Edge 完成数须与 Desktop 本轮新增任务数相同。四种模式分别独立登记，拒绝重复标识。完整通过时汇总 14 轮、115 个已完成任务。每轮含一对 Linux 来宾，轮数不等于仿真机数量。标准输出只含固定标签、计数和时长。失败返回非零状态。原始日志、截图和身份标签请私下保存。

Checks cover each guest's UEFI USB boot, address, restored counters, ordered events, stop and clean exit. Each Edge count must match the Desktop tasks added in that boot. The four trials use separate enrollments and reject repeated labels. A full pass totals 14 rounds and 115 completed tasks. Each round includes a pair of Linux guests. Output contains only fixed labels, counts and durations. Failure returns a nonzero status. Keep logs, screenshots and identity labels private.

完整性边界为离线记录一致性。记录中的时间依赖可信宿主时钟。错误标记不能单独证明中断原因。工具不能发现格式和内容都一致的整体伪造，也不能独立证明运行来源、镜像字节、截图像素、真实断电恢复或实机状态。请另行核对构建摘要并按[界面说明](PANEL.md)检查截图。

The result covers offline consistency. Timing depends on a trusted host clock. An error marker alone cannot identify the cause of an interruption. A coherent forgery can pass. The checker cannot establish run provenance, image bytes, screenshot pixels, power-loss recovery or physical device state. Verify build digests separately and use the [panel checks](PANEL.md) to assess captures.
