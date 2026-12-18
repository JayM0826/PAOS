# WP-033A/B · Offline model selection / 离线模型选择

[中文](#zh) · [ADR-029](../../spec/adr/ADR-029-intelligence.md) · [Scenarios / 场景](../../spec/proposals/wp-033-intelligence.json) · [Exchange / 消息示例](../../spec/proposals/wp-033-exchange.json) · [Schema / 结构](../../spec/proposals/wp-033-intelligence.schema.json)

**G3 simulation only.** Compare fictional configurations for one editor operation. No network, model invocation, permission checks against a live system, reservations or billing. A selection grants no rights.

Use Python 3.11+ with the [spec dependencies](../../spec/requirements.txt) from the repository root. The numbers below select complete, one-based examples. The CLI accepts no credentials, policy files, prompts or provider settings.

```sh
python -B -m tools.placement --operation plan --coding 110
python -B -m tools.placement --case 5
python -B -m tools.placement --case 10
python -B -m tools.placement --case 11
python -B -m tools.placement --all
python -B -m unittest discover -s tools/placement -p "test_*.py" -v
```

| Input / 输入 | What to expect / 预期 |
|---|---|
| `plan --coding 110` | Only `a-v1-high` reaches 110. / 只有 `a-v1-high` 达到 110。 |
| Case 5 / 场景 5 | Automatic economy chooses `a-v1-fast` at a ceiling of 6000 micro-USD. / 自动经济模式选择 `a-v1-fast`，上限 6000 微美元。 |
| Case 10 / 场景 10 | The user pin restricts the choice to `a-v1-high`, ceiling 9000. / 用户固定 `a-v1-high`，上限 9000 微美元。 |
| Case 11 / 场景 11 | Budget 8000 excludes the pinned plan. `NO_MATCH` prevents substitution. / 预算 8000 低于固定方案上限，返回 `NO_MATCH`，不换用其他方案。 |
| Case 18 / 场景 18 | Local-only patch has no qualifying model. / 仅限本机时没有符合补丁需求的模型。 |

## Interpreting the output

The JSON wrapper contains `simulation_only: true` and a `decisions` array. Each decision follows the proposal schema. Policy `p1` is the base example. A suffix such as `-c10` identifies a case-specific override in this snapshot. A selected plan shows the reason, configuration and ceiling. No rejected candidate identities, raw targets or user content are included.

- **WP-033A** recomputes all three profiles from [nine fictional observations](evidence.json) at simulated Unix second 150. Each eligible profile must agree with its own recomputed bounds, standard and evidence tier. The cloud report must also match the shared exchange. No evaluator identities or artifacts have been authenticated.
- **WP-033B** validates the listing and request before considering candidates. `open` needs no model, `suggest` permits a deterministic fallback, `patch` requires both dimensions, `plan` requires an integer coding target from 90 through 115, and `hosted` needs separate review. The reviewed scenarios fix policy and endpoint locations. Pins only narrow the set. Each nonlocal endpoint needs its own fictional transfer permission.
- Eligible plans must meet the standard, evidence floor, every threshold and the maximum charge under the remaining budget. Economy sorts by expected total, ceiling and ASCII configuration ID. Local-first places eligible local plans first, then applies that ordering within each group.
- Exit 0 includes ordinary decision outcomes such as `INVALID_TARGET` or `NO_MATCH`. Invalid CLI or request shape exits 2. Tests compare every scenario with both its expected result and the independent [proposal checker](../verify_wp033_proposal.py). System CTS remain `not_run`.

## Reproduce the ratings / 复算评级

| Configuration / 配置 | Endpoint / 端点 | Coding / 编程 | Reasoning / 推理 | Tier / 等级 |
|---|---|---:|---:|---|
| `local-v1` | `device:editor` | 90 | 95 | E3 |
| `a-v1-high` | `peer:workstation` | 115 | 85 | E3 |
| `a-v1-fast` | `cloud:editor` | 100 | 80 | E2 |

The following Python example checks the minima independently and replays a pinned selection. / 以下 Python 示例独立核对最低分，再复验固定配置的选择。

```python
from tools.placement import planner

for name, record in planner.load_evidence().items():
    scores = {key: min(row[key] for row in record["runs"]) for key in ("coding", "reasoning")}
    assert scores == planner.recompute(name, record, now=150) == record["rating"]["lower"]
assert planner.replay(10)["configuration"] == "a-v1-high"
assert planner.replay(10, denied_egress=["a-v1-high"])["result"] == "NO_MATCH"
assert planner.replay(10, now=200)["result"] == "NO_MATCH"
```

Under `fixture-v1`, each of the three ordered runs supplies both integer scores in 0–1000. Take the minimum separately for each dimension. Each report is valid during [100, 200). The dataset and settings identifiers are placeholders. The SHA-256 values in [planner.py](planner.py) pin each record including its endpoint, configuration inputs, report and ordered observations. To reproduce a pin, hash the UTF-8 bytes of `json.dumps(record, sort_keys=True, separators=(",", ":"), allow_nan=False)`. These checks detect fixture drift only. The E2/E3 labels describe fictional inputs.

`load_evidence()` reads a fresh copy. `recompute()` raises `ValueError` on invalid evidence. Selection excludes missing or invalid records. An unreadable, ambiguous or malformed registry stops the exercise. Each `replay()` starts from the named case. Its optional lists of configuration IDs remove ratings (`revoked`), transfer permissions (`denied_egress`) or endpoints (`offline`) for that call only. Reduced transfer policies receive a distinct simulation label. No earlier decision is reused. These Python test inputs cannot add grants and are unavailable through the CLI.

<a id="zh"></a>
## 中文 · 使用与边界

**仅用于 G3 离线模拟。** 在仓库根目录使用 Python 3.11 及以上版本和[规范依赖](../../spec/requirements.txt)，运行上方命令。场景编号从 1 开始，每次选择完整场景。命令行不接收凭据、策略文件、提示词或供应商配置。不会联网、调用模型、核验真实权限、预留资金或计费。选择结果不授予任何权限。

输出 JSON 包含 `simulation_only: true` 和 `decisions` 数组，数组内每项遵循提案结构。`p1` 代表基础策略，`-c10` 等后缀标识本快照中的场景策略变更。选中时列出原因、配置和费用上限，不输出被淘汰的候选、原始目标或用户内容。

- **WP-033A** 在模拟 Unix 时间第 150 秒，用[九轮虚构观测](evidence.json)逐维复算全部三项配置的最低分。候选的下界、标准和证据等级须与复算结果及对应报告一致。云端报告还须与共享交换示例一致。没有认证评价者身份或核实外部材料。
- **WP-033B** 先校验服务条目和请求。`open` 无需模型，`suggest` 可确定性降级，`patch` 要求两维达标，`plan` 要求 90 到 115 的整数编程目标，`hosted` 须单独评审。执行位置和策略来自固定样例。指定模型只能缩小候选范围，每个非本机端点都须有对应的模拟传输许可。
- 候选须满足标准、证据门槛和全部维度要求，最高收费须在剩余预算内。经济模式按预计总价、最高收费和配置标识的 ASCII 顺序升序选择。本机优先模式先考虑合格的本机方案，组内沿用经济排序。
- 正常返回决定时退出码为 0，包括 `INVALID_TARGET` 和 `NO_MATCH`。命令行或请求结构非法时退出码为 2。测试逐条对照预期结果和独立的[提案校验脚本](../verify_wp033_proposal.py)。系统 CTS 仍为 `not_run`。

上表和 Python 示例给出复算方法。`fixture-v1` 的三轮观测均须按顺序提供两个维度的 0–1000 整数分数，逐维取最低分。报告有效期为 [100, 200)。数据集与设置标识为占位值，E2/E3 也仅为模拟等级。[planner.py](planner.py) 中各条 SHA-256 覆盖端点、配置输入、报告及有序观测。按上方 `json.dumps` 表达式生成 UTF-8 字节并计算摘要即可复核。摘要仅用于发现样例变动。

`load_evidence()` 每次读取新副本。`recompute()` 对非法证据抛出 `ValueError`。调度时排除缺失或无效的记录，整个登记表无法读取、存在重复键或格式错误时停止。每次 `replay()` 都从指定场景重新选择，不复用旧决定。可选配置 ID 列表仅在本次模拟中撤销评级（`revoked`）、撤销外发许可（`denied_egress`）或令端点离线（`offline`）。收窄外发权限后使用独立策略标识。这些 Python 测试参数不能增加权限，命令行不开放这些参数。

## Directory time / 目录时钟

The original exchange still expires at second 200. [A separate evaluation](directory-evidence.json) supplies nine different fictional observations, a different evaluator and separate review hashes for the same three configurations. Its validity window is `[1861920000, 1861920060)` in Unix seconds. Only [the directory exercise](../service_directory/README.md) selects this input, with the exact `dev-tools / r3 / patch` binding and policy label `p1-dir`. An observation cannot move between registries by changing the time. The pins detect changes to the files and provide no issuer authentication.

原交互样例仍在第 200 秒失效。[独立评价样例](directory-evidence.json)为相同的三项配置提供另九轮虚构观测，评价者和校验摘要也各自独立。有效期为 Unix 秒 `[1861920000, 1861920060)`。只有[目录实验](../service_directory/README.md)使用这组数据，操作绑定固定为 `dev-tools / r3 / patch`，策略标记为 `p1-dir`。修改时间无法在两组样例间移用记录。摘要用于发现样例变更，无法验证签发者身份。

## Offline patch preflight / 离线补丁预留

G3 WP-033B · REQ-097/099/102–104 · ADR-027/029 · Partial Windows host demo / Windows 主机局部演示

The ledger locks each mutation. One invocation keeps its binding and ceiling.
Only an identical receipt and amount can replay settlement. Restart loses all records.

账本对每次变更加锁。同一调用绑定选择和上限，只有相同回执与金额才能重放结算。重启丢失全部记录。

Run from the repository root / 在仓库根目录运行

```text
python -B -m tools.service_directory.preflight_demo
python -B -m unittest tools.service_directory.test_preflight_demo tools.service_directory.test_preflight tools.placement.test_reservation
```

Read each pair as available and held micro-USD. Concurrent ledger calls and a
cloud retry move (12000, 0) to (6000, 6000) just once. Unknown outcome blocks
retry and keeps the hold. A synthetic 4500 receipt releases 1500. Replaying it
leaves (7500, 0). In a separate review, blocking cloud egress invalidates approval.
Fresh peer consent fails at 8999 and holds 9000 at 9000 on independent ledgers.
Expired evidence and withdrawal each leave (6000, 0). Invocation stays denied.
Zero sends and real charges. No authentication, durable intent or distributed
exactly-once guarantee. Concurrency covers only the in-memory ledger.

数值依次为可用、预留（微美元）。并发预留及云端重试只使 (12000, 0) 变为 (6000, 6000) 一次。
结果未知时拒绝重试并保留额度。模拟回执结算 4500，释放 1500，重放后仍为 (7500, 0)。
另一场景禁止云端外发后原批准失效。改选个人域并重新批准后，两个独立账本分别在预算 8999 时拒绝、
9000 时全额预留。证据过期和撤回各自保持 (6000, 0)。调用仍被拒绝，零发送、零实际扣费。
并发仅覆盖内存账本，无认证、持久意图或分布式恰好一次保证。

### Linked holds / 关联预留

In the [offline history demo](../service_directory/README.md), `hold_linked`
keeps the first link on an identical active retry. Plain holds cannot acquire
links later. `status` checks the invocation, binding, ceiling and link identity
without changing balances. Only SETTLED includes an amount, which can be zero.

[离线历史演示](../service_directory/README.md)中，`hold_linked` 在相同的有效
预留重试时保留首次关联，普通预留不能补加关联。`status` 核对调用、绑定、
上限和关联对象身份，不改变余额。仅已结算状态返回金额，金额可为零。
