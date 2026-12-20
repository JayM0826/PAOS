# Selecting a status classifier / 选择状态分类器

[Decision / 架构决策](../../spec/adr/ADR-035-online-inference.md) · [Selector / 选择器](schedule.py) · [Offline tests / 离线测试](test_schedule.py)

For this trusted host pilot, `select(candidates, policy, remaining, hw, now)` compares one immutable snapshot. The caller supplies the time, remaining micro-USD, measured hardware if available and current grants. The selector never opens a socket, inspects the machine, reads a key, reserves money or starts inference. Supply fresh inputs before dispatch. A returned candidate grants no rights. If no candidate qualifies, the result is `None`. Malformed snapshots and duplicate configuration IDs raise `ValueError`.

可信宿主试验使用 `select(candidates, policy, remaining, hw, now)` 比较一次不可变快照。调用方提供时间、剩余预算（微美元）、已有硬件实测值及当前授权。选择器不联网、不探测本机、不读取凭据、不预留资金、不启动推理。派发前须更新输入并复查。入选不授予任何权限。没有合格方案时返回 `None`，快照格式错误或配置标识重复时抛出 `ValueError`。

| Check / 检查 | Rule / 规则 |
|---|---|
| Authority / 授权 | Require execution and availability. Cloud needs the exact configuration in `transfers`, even when free. Local needs explicit opt-in and an admitted CPU and memory measurement. / 要求执行授权和目标可用。云端配置须列入 `transfers`，免费时也不例外。本机须明确启用并通过处理器和内存实测准入。 |
| Public evaluation / 公开评测 | Running the six public holdouts requires an explicit `evaluate=True` grant in addition to applicable permissions. It defaults to `False`. Selecting with an existing report runs no holdout. / 执行六条公开留出样例须在其他适用权限之外显式授予 `evaluate=True`，该开关默认关闭。使用已有报告选择方案不会执行评测。 |
| Cost / 费用 | Require `0 ≤ expected ≤ ceiling ≤ min(cap, remaining)`. A positive ceiling needs spending permission even for a zero estimate. / 最坏费用须同时满足策略上限及可用余额。费用上限大于零时，即使预估免费也须获支出授权。 |
| Quality / 质量 | After permissions, [recompute](ratings.py) the report for this configuration, revision and time. Exclude stale, incompatible or inconsistent evidence. Every requested threshold must pass. Use a nonempty dictionary of integer percentages from 0 to 100 keyed by `en`, `zh` or `overall`. / 授权通过后按配置、修订版及当前时间[复算](ratings.py)，排除失效、不兼容或不一致的报告。门槛字典不得为空，各项必须同时满足。键限英文、中文和整体三项，值为 0 到 100 的整数百分比。 |
| Ranking / 排序 | `economy` compares all eligible locations by expected cost, ceiling, then ASCII configuration ID, ascending. Explicit `ranking="online-first"` places eligible cloud candidates ahead of eligible local ones and uses the same ordering within each group. / 默认 `economy` 在所有合格位置间依次按预期费用、上限、配置标识 ASCII 顺序升序比较。仅显式指定 `ranking="online-first"` 时，合格云端方案先于合格本机方案，各组内部沿用同样排序。 |

For example, if both pass and the cloud estimate is 3 with a ceiling of 5, a free local classifier wins under economy. With online preference, cloud wins at a balance of 5 and loses eligibility at 4. A selection failure cannot expand grants. Recovery after an uncertain dispatch belongs to the ledger and runtime.

例如，两者都合格，云端预期费用为 3、上限为 5，本机免费。经济策略选择本机。明确选择线上优先后，余额为 5 时选云端，降到 4 时云端失去资格。选择失败不能扩大权限。已派发且结果未知的调用由账本和运行时负责恢复。

```sh
python3 -B -m unittest -v distribution.inference.test_schedule
```

The pilot supports cloud and local only. Personal-domain placement, real settlement and formal CTS certification remain open.

当前仅覆盖云端与本机。个人域其他设备调度、真实结算和正式 CTS 验收仍待完成。
