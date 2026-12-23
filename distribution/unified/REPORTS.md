# Saved memory reports / 已保存的内存报告

After Full and Edge commit a comparison, the persistent Full guest publishes
one local report. Press **9** for the latest result, **O** for an older report
and **N** for a newer one. The [history view](HISTORY.md) shows one report
at a time and stops at both ends. The standalone RAM desktop, Edge and Micro
do not maintain this report store.

Full 与 Edge 提交比较结果后，持久化 Full 来宾在本地发布一份报告。按 **9** 查看
最新结果，按 **O** 查看较旧的报告，按 **N** 查看较新的报告。[历史视图](HISTORY.md)
一次显示一份，到两端后停留在原处。无状态的本机内存桌面、Edge 和 Micro 均不维护此报告库。

## Profile and measurements / 配置与读数

The initial profile binds the local user to the stable domain and device
enrollment. Rotating the displayed device ID preserves this binding. The profile
fixes English and Chinese summaries, MiB units, a strict 20% threshold
and local notifications. This version has no preference editor.

初始配置绑定本地用户所在的域和设备登记信息。轮换显示的设备标识后，绑定关系保持不变。
配置固定为中英文双语摘要、MiB 单位、严格低于 20% 的告警阈值和本地通知。
此版本未提供偏好编辑器。

| Field / 字段 | Meaning / 含义 |
| --- | --- |
| `number` | Committed comparison index, 1–512 / 已提交的比较序号，范围 1–512 |
| `winner` | Greater available KiB, or equal / 按可用 KiB 判断较多的一方或相同 |
| `desktop_mib`, `edge_mib` | Available memory rounded down, 0–768 MiB / 向下取整的可用内存，范围 0–768 MiB |
| `desktop_low`, `edge_low` | Flags from the original samples using `5 × available < total` / 根据原始样本判断，恰好 20% 不告警 |
| `notification` | `none`, `desktop`, `edge` or `both` / 无、桌面、边缘设备或两端告警 |
| `summary_en`, `summary_zh` | Local deterministic summaries / 由本地固定格式生成的双语摘要 |

A rounded tie can hide a difference in KiB. The [network adapter](network.py)
supplies the sample values and flags from the committed exchange. The
[viewer](panel.py) receives only the six fields needed for display. It
derives the visible alert locally. Saving the report sends no additional
network message. Full sample totals are not stored, so an offline reader
cannot recompute the flags.

两端显示的 MiB 相同时，原始 KiB 读数仍可能不同。[网络模块](network.py)从已提交的
交互中取得读数和告警标记。[视图](panel.py)只接收显示所需的六个字段，在本地
生成提示。保存报告不会额外发送网络消息。报告未保存完整内存总量，离线读取时无法重算告警标记。

The footer pairs the selected record's `number` with the verified total.
The selection, grant indicator and budget display are session metadata.
They are never written into a report. Browsing reuses verified in-memory
records without sampling, inference, budget charges or device commands.
Restarting the panel keeps the selection. Rebooting the guest reopens
the latest record and incurs the normal assistant startup rating cost.
See [controls and simulated charges](PANEL.md).

页脚显示选中记录的 `number` 和经核验的总数。当前选择、授权提示和预算显示属于会话
信息，不写入报告。浏览只使用已核验的内存记录，不采样、不推理、不扣费，也不发送设备
指令。重启面板保留选择。重启来宾后重新打开最新记录，助理启动仍会产生正常的模拟评级
费用。参见[按键和模拟费用](PANEL.md)。

## Commit and recovery / 提交与恢复

The Desktop stores one bounded UTF-8 snapshot in `/persist/users/reports.json`
under UID and GID 1101. The directory mode is 0700 and the regular file
mode is 0600. The maximum size is 512 KiB. The file contains a profile,
an ordered history and a SHA-256 checksum. The checksum detects accidental
changes. It does not authenticate storage or prevent whole-volume rollback.

桌面将有界的 UTF-8 快照保存在 `/persist/users/reports.json`，用户和组编号均为
1101。目录权限为 0700，普通文件权限为 0600，最大 512 KiB。快照包含配置、
按序排列的历史和 SHA-256 校验值。校验值用于发现意外损坏，无法认证存储介质
或防止整卷回滚。

- [`open_user`](reports.py) creates an empty profile only on the first boot
  with no prior tasks. Reopening checks the complete snapshot against every
  committed Core winner and the current enrollment. The [offline audit](audit.py)
  uses the same verifier.
- `publish` checks for an unchanged prior snapshot under an exclusive directory
  lock. It writes a new file, flushes and syncs it, replaces the previous
  snapshot atomically, and syncs the directory before updating the visible count.
- The Core commit and report write are separate transactions. A crash between
  them may leave a missing report. A leftover stage, corruption or history
  mismatch blocks reopening. A failed publication or subsequent verification
  clears the old selection, marks history unavailable and blocks further comparisons.
  Revoke and quit remain available. Preserve the volume for diagnosis.
  No code path reissues a measurement to repair a missing receipt.

- [`open_user`](reports.py) 仅在首次启动且没有历史任务时创建空配置。重新打开时
  核验完整快照、Core 每一条已提交的比较结果和当前登记信息。
  [离线审计](audit.py)复用同一校验逻辑。
- `publish` 在目录独占锁内核对前一版快照未发生变化，写入并同步新文件，
  原子替换旧快照，随后同步目录。以上步骤成功后才更新可见数量。
- Core 提交和报告写入分属两次事务。两者之间发生崩溃可能导致报告缺失。
  遗留临时文件、数据损坏或历史不符均阻止重新打开。发布或随后的复验失败时，
  清除旧选择，提示历史不可用并阻止新的比较，保留撤销和退出操作。
  应保留卷供诊断，禁止通过重发测量请求补齐回执。

## Linux checks / Linux 验证

Run as an unprivileged Linux user in a checkout. Tests use temporary directories
owned by that user. They inject storage errors and terminate test processes on
either side of the rename. They do not simulate a physical power cut.

在仓库根目录使用 Linux 普通账户运行。测试在当前用户的临时目录内注入存储错误，
并分别在原子替换前后终止测试进程。测试未覆盖物理断电。

```sh
python3 -B -W error -m unittest -v distribution.unified.test_reports
```

Use the [screenshot checks](PANEL.md#核验--verification) for two separate
scenarios. Two consecutive `once` launches compare the saved record across
reboot. A fresh `smoke` launch checks five frames including **O N N**.
Correlate captures with the [offline audit](AUDIT.md) and boot logs.

[截图核验](PANEL.md#核验--verification)分两种场景。连续两次 `once` 对比重启前后的
同一份记录。新卷首次 `smoke` 核对包括 **O N N** 在内的五帧画面。
请结合[离线审计](AUDIT.md)和启动日志核对。
