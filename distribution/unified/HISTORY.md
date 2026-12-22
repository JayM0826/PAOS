# Full · 内存比较历史 / Memory comparison history

## 第 107 批桌面操作 / Batch 107 desktop controls

在持久化 Full 桌面按 **9** 查看最新的[用户报告](REPORTS.md)。在报告页按 **O** 查上一份，按 **N** 看下一份，到两端时停留在当前记录。再次按 **9** 回到最新一份。下方的 `1 / 2` 表示正在查看两份报告中的第一份，`0 / 0` 表示没有报告。报告只读，按 **Enter** 才会请求新的比较，仍须通过[授权和预算检查](PANEL.md)。授权提示中只有单独按 **Y** 才能确认，**N** 仍为取消。撤销后仍可查看历史。

On the persistent Full desktop, press **9** to view the latest [saved report](REPORTS.md). On this page **O** moves to an older report and **N** to a newer one. Both stop at the boundaries. Press **9** again to return to the latest report. The footer reads `1 / 2` for the first of two reports and `0 / 0` for an empty history. **Enter** requests a new comparison under the existing [consent and budget checks](PANEL.md). In a consent prompt only **Y** alone can approve and **N** still cancels. Saved reports remain readable after revocation.

## 只读视图 / Read-only view

[Full 控制器](guest.py)在打开报告和发布成功后用 [history.py](history.py) 建立最新视图，每页一份，最多 512 份。重启界面保留选择。系统重启后复验并回到最新一份。页码不写入存储。保存或保存后复验失败时，控制器清除旧视图，提示报告不可用，阻止新的比较，保留 **R** 撤销和 **Q** 退出。启动时报告无效则拒绝打开会话。Edge 和 Micro 不加载此界面。

The [Full controller](guest.py) uses [history.py](history.py) after opening or successfully publishing reports. It selects the newest record, with one report per page and at most 512 reports. Restarting the panel preserves the selection. Rebooting revalidates and opens the latest record. The page number is never persisted. If publication or subsequent verification fails, the controller drops the old view, displays an unavailable message and blocks further comparisons. **R** to revoke and **Q** to quit remain available. Invalid reports at boot prevent the session from opening. Edge and Micro do not load the viewer.

```python
from distribution.unified import history

view = history.browse(user)        # reports.User from the Full controller
report = view.current              # six display fields or None
view = view.older()
view = view.newer()
if view.count:
    view = view.go(1)
```

| API | 中文 | English |
| --- | --- | --- |
| `browse(user, size=1)` | 每页 1 至 512 条，默认 1 条，最新记录在前。无效页长抛出 `ValueError` | 1–512 records per page, default 1, newest first. Invalid size raises `ValueError` |
| `count`, `size` | 已保存总数、每页容量 | Total saved reports and page capacity |
| `page`, `pages` | 当前页、总页数。从 1 起算，空记录时两者均为 0 | Current page and page count, one-based. Both are zero for empty history |
| `current`, `rows` | 本页第一条的副本与本页所有副本组成的元组。无记录时分别为 `None` 和 `()` | Copy of the first report on this page and a tuple of all copies on it. Empty values are `None` and `()` |
| `has_older`, `has_newer` | 是否能向前查阅旧记录、向后返回新记录 | Whether an older or newer page exists |
| `older()`, `newer()` | 返回新视图，到达边界时停留在原页 | Return a new view or stay put at a boundary |
| `go(page)` | 直接定位。空历史、非整数或越界均抛出 `IndexError` | Select an exact page. Empty history, non-integer or out-of-range page raises `IndexError` |

## 显示与验证 / Display and verification

只向界面传递选中的 `current`。六个字段是 `number`、`winner`、`desktop_mib`、`edge_mib`、`desktop_low`、`edge_low`。界面应区分报告序号 `number` 与总数 `count`。例如五条记录按每页两条分页，第一页显示序号 5、4，第三页只有序号 1。按 KiB 比较得出的结果可能在显示 MiB 时看起来相同，翻页不会重新推算。

Send only the selected `current` to the display. The six fields are `number`, `winner`, `desktop_mib`, `edge_mib`, `desktop_low` and `edge_low`. Keep the report identifier `number` distinct from the total `count`. For example, five reports with two per page show numbers 5 and 4 on page one and only number 1 on page three. Two MiB readings can appear equal despite a difference in KiB. The viewer preserves the recorded outcome.

`browse` 仅在创建快照时读取 `reports.User` 的内存数据，调用 [reports.verify](reports.py) 核对域、设备登记、规范编码与 Core 历史。保存未决、身份不符或记录不一致会触发 `reports.ReportError`。界面应显示历史不可用，保留撤销和退出操作。视图不保留用户、摘要、域、登记或 Core 句柄。翻页不调用存储、模型、设备或调度器，不增加预算开销。快照的校验范围沿用报告服务的信任边界。

At snapshot creation, `browse` uses only the data already loaded in `reports.User`. [reports.verify](reports.py) checks the domain, enrollment, canonical encoding and Core history. Uncertain publication, identity mismatch or inconsistent data raises `reports.ReportError`. Keep revoke and quit available if history cannot be displayed. The view retains no user, summaries, domain, enrollment or Core handle. Paging never calls storage, a model, a device or a scheduler and consumes no inference budget. The report service's trust boundary still applies.

## 验证 / Verification

```sh
python -B -W error -m unittest -v distribution.unified.test_history distribution.unified.test_reports.Format
python3 -B -W error -m unittest distribution.unified.test_guest distribution.resident.test_guest distribution.unified.test_panel distribution.resident.test_panel
python3 -B -m distribution.unified.test_panel "$root" --history
```

前两条命令使用合成数据，第二条需要 Linux、Pillow 和文泉驿微米黑。测试覆盖翻页、空记录、边界、最大容量、敏感字段过滤、重开、保存失败和两种分辨率。翻页复用已显示的状态，不会复评、扣款或触发采样。独立的发现维护仍按时进行。执行新操作前照常读取实际权限和余额。

The first two commands use synthetic inputs. The second needs Linux, Pillow and WenQuanYi Micro Hei. Tests cover navigation, empty pages, boundaries, capacity, private fields, reopening, failure to save and both resolutions. Navigation reuses display metadata without triggering rating, charges or sampling. Independent discovery maintenance remains scheduled. New actions still check current grants and funds.

最后一条命令只核验全新卷对首次 `smoke` 启动的本地截图。界面完成绘制后，控制器按 **O N N** 顺序输出 `RESIDENT HISTORY 1 2`、`RESIDENT HISTORY 2 2`、`RESIDENT HISTORY 2 2`。核验器逐像素重建两张报告页和三张翻页图，核对序号、总数、授权和原始保存内容是否一致。还须结合启动日志与[卷审计](AUDIT.md)核对总共只完成两项任务。截图不证明整机启动、持久化或正式 CTS 通过。

The last command reads local screenshots from a fresh pair's first `smoke` launch. After frame acknowledgement, **O N N** should yield `RESIDENT HISTORY 1 2`, `RESIDENT HISTORY 2 2` and `RESIDENT HISTORY 2 2`. The checker reconstructs the two report frames and three navigation frames pixel for pixel. It compares report numbers, totals, grant status and displayed data against the first two frames. Correlate boot logs and the [volume audit](AUDIT.md) to check that only two tasks completed. Screenshots alone cannot establish boot, persistence or a formal CTS verdict.
