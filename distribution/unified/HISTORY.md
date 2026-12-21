# Full · 内存比较历史 / Memory comparison history

## 第 107 批接口 / Batch 107 API

[history.py](history.py) 为 Full 的第 9 页提供只读分页数据。控制器在[用户报告](REPORTS.md)成功打开或发布后创建视图。翻页只更改内存中的页码。重新启动后用重新核验的用户数据创建视图，默认回到最新一页。切换用户、关闭会话或保存失败时丢弃旧视图。本模块不绑定按键，也不修改镜像、存储格式或权限。后续由 Full 控制器接入。Edge 和 Micro 无需安装此模块。

[history.py](history.py) supplies read-only pages for Full's report view on screen 9. The controller takes a snapshot after opening or publishing [user reports](REPORTS.md) successfully. Navigation changes only the in-memory page number. Rebuild from the revalidated user after reboot to start at the newest page. Discard the old view on user change, session close or publication failure. This module does not assign keys or change images, storage formats or permissions. The Full controller owns the remaining UI integration. Edge and Micro need no history module.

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

## 轻量测试 / Lightweight checks

```sh
python -B -W error -m unittest -v distribution.unified.test_history distribution.unified.test_reports.Format
```

只用合成内存数据测试翻页、空记录、边界、最大容量、敏感字段过滤、异常拒绝，以及从同一份编码数据重建视图。重启场景为内存复验。整机启动和按键操作留给系统联验。

Synthetic in-memory fixtures cover navigation, empty pages, boundaries, capacity, private fields, rejection and reconstruction from the same encoded data. The restart case models reopening a snapshot. Guest boot and keyboard operation require integration tests.
