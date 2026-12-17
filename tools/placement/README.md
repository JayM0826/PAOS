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

- **WP-033A** recomputes per-dimension minima for the one fictional report from three fixed observations at simulated Unix second 150. It checks the configuration inputs and the half-open validity interval. The other two profiles use the supplied lower bounds and evidence labels. No evaluator identities or artifacts have been authenticated.
- **WP-033B** validates the listing and request before considering candidates. `open` needs no model, `suggest` permits a deterministic fallback, `patch` requires both dimensions, `plan` requires an integer coding target from 90 through 115, and `hosted` needs separate review. The reviewed scenarios fix policy and endpoint locations. Pins only narrow the set. Each nonlocal endpoint needs its own fictional transfer permission.
- Eligible plans must meet the standard, evidence floor, every threshold and the maximum charge under the remaining budget. Economy sorts by expected total, ceiling and ASCII configuration ID. Local-first places eligible local plans first, then applies that ordering within each group.
- Exit 0 includes ordinary decision outcomes such as `INVALID_TARGET` or `NO_MATCH`. Invalid CLI or request shape exits 2. Tests compare every scenario with both its expected result and the independent [proposal checker](../verify_wp033_proposal.py). System CTS remain `not_run`.

<a id="zh"></a>
## 中文 · 使用与边界

**仅用于 G3 离线模拟。** 在仓库根目录使用 Python 3.11 及以上版本和[规范依赖](../../spec/requirements.txt)，运行上方命令。场景编号从 1 开始，每次选择完整场景。命令行不接收凭据、策略文件、提示词或供应商配置。不会联网、调用模型、核验真实权限、预留资金或计费。选择结果不授予任何权限。

输出 JSON 包含 `simulation_only: true` 和 `decisions` 数组，数组内每项遵循提案结构。`p1` 代表基础策略，`-c10` 等后缀标识本快照中的场景策略变更。选中时列出原因、配置和费用上限，不输出被淘汰的候选、原始目标或用户内容。

- **WP-033A** 在模拟 Unix 时间第 150 秒，用三轮固定观测值逐维复算唯一一份虚构报告的最低分，核对配置输入和左闭右开的有效期。另外两项配置沿用示例给出的下界和证据等级。没有认证评价者身份或核实外部材料。
- **WP-033B** 先校验服务条目和请求。`open` 无需模型，`suggest` 可确定性降级，`patch` 要求两维达标，`plan` 要求 90 到 115 的整数编程目标，`hosted` 须单独评审。执行位置和策略来自固定样例。指定模型只能缩小候选范围，每个非本机端点都须有对应的模拟传输许可。
- 候选须满足标准、证据门槛和全部维度要求，最高收费须在剩余预算内。经济模式按预计总价、最高收费和配置标识的 ASCII 顺序升序选择。本机优先模式先考虑合格的本机方案，组内沿用经济排序。
- 正常返回决定时退出码为 0，包括 `INVALID_TARGET` 和 `NO_MATCH`。命令行或请求结构非法时退出码为 2。测试逐条对照预期结果和独立的[提案校验脚本](../verify_wp033_proposal.py)。系统 CTS 仍为 `not_run`。
