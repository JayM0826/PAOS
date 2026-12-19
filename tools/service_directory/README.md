# Offline service declarations and discovery / 离线服务声明与发现

[G5 · WP-053A](../../spec/adr/ADR-027-service-discovery.md) · [WP-033](../../spec/adr/ADR-029-intelligence.md) · [Mapping / 引用映射](../../docs/WP-033-DIRECTORY-BINDING.md) · [Partial evidence / 局部证据](../../cts/README.md)

Use Python 3.11+ with the [spec dependencies](../../spec/requirements.txt) from the repository root. / 在仓库根目录使用 Python 3.11 及以上版本和[规范依赖](../../spec/requirements.txt)运行。

```sh
python -B -m unittest discover -s tools/service_directory
python -B cts/run.py intelligence
```

The in-memory exercise uses three fictional entries. Its test harness supplies the publisher, clients, snapshot, clock and fixed permissions. Nothing accepts an identity or a grant from a search or listing body. No network, device lookup, model call, storage write or transaction is involved.

实验使用内存中的三个虚构条目。测试环境提供发布者、客户端、快照、时钟与固定权限。查询或条目正文不能自报身份和授权。实验不联网、不查找真实设备、不调用模型、不写入业务数据、不发起交易。

| Check / 检查 | Behavior / 行为 |
|---|---|
| Whole revision / 整版审核 | The editor declares `none`, `optional`, `required`, `dynamic` and `embedded` on separate operations. All must validate. Any change to its reviewed body, including audience or a single threshold, requires fresh approval. Other services may declare fewer operations. / 编辑器按操作声明以上五种依赖，整版必须有效。更改受众或任何单项阈值等内容后须重新审核。其他服务无需涵盖全部模式。 |
| Equal permissions / 同权访问 | Two clients can search the same directory and describe the same two revisions. The third entry stays hidden. Each provider remains `unverified`. A cursor is scoped to one client and query. Revocation blocks further pages, details and mapping for that client. / 两个客户端可查询同一目录、查看相同两条记录的详情。第三项保持隐藏，提供方仍未认证。游标绑定单一客户端与查询。撤权后该客户端无法继续翻页、查看详情或取得映射。 |
| Separate rights / 权限分离 | Neither client can invoke. Only the approved editor `patch` mapping can form a planning request. A directory revision number is never cast to a planner revision string. / 两个客户端都没有调用权限。只有已审核的编辑器 `patch` 映射可以生成规划请求。不会把数字目录修订号强转为调度版本字符串。 |
| Original exchange / 原交互样例 | At 2029-01-01 UTC, the original ratings have expired and return `NO_MATCH`. Replaying second 150 separately still yields the original choice. / 按 2029 年 1 月 1 日 UTC 的目录时间，原评级已过期，结果为 `NO_MATCH`。单独回放第 150 秒仍可复现原决定。 |

## Recheck a decision / 复核选型

[PlacementReview](selection.py) uses another [fictional set of ratings](../placement/directory-evidence.json) valid for the first minute of the directory exercise. Each call checks the current client's visibility, full revision, operation, clock, observations and restrictions again. A new client in the same exercise cannot rewind the clock or recover withdrawn ratings, offline nodes or transfer permissions. Revoking discovery access affects just that client. A new exercise starts with fresh fictional state.

[选型实验](selection.py)使用一组[独立模拟评级](../placement/directory-evidence.json)，仅在目录实验的第一分钟内有效。每次选择都重新核验当前客户端的可见范围、完整修订、操作、时钟、观测和限制。同一次实验中，切换客户端无法回拨时钟、恢复撤销的评级、重新启用离线节点或恢复外发权限。撤销目录访问权只影响对应客户端。新实验从独立的模拟状态开始。

```python
from tools.service_directory import Client, START
from tools.service_directory.selection import PlacementReview

review = PlacementReview()
assert review.select(Client.BUILTIN, now=START)["configuration"] == "a-v1-fast"
review.narrow(denied_egress=["a-v1-fast"])
assert review.select(Client.THIRD_PARTY, now=START)["configuration"] == "a-v1-high"
review.narrow(offline=["a-v1-high"])
assert review.select(Client.BUILTIN, now=START + 1)["result"] == "NO_MATCH"
```

These Python calls are test inputs. Neither client gains permission to invoke the service. / 上述 Python 调用只提供测试输入，两个客户端都没有获得服务调用权限。

Before deployment, review authenticated publisher ownership, effective grants, independent provider evidence, durable publication, withdrawal and settlement. This exercise cannot issue approvals or enable a service.

上线前仍需评审发布者归属认证、有效授权、独立的提供方证据、持久发布、撤回及结算。实验无法签发批准或启用真实服务。

## Batch 9 · Rating expiry / 第九批 · 评级到期

G3/G5 · WP-053A/033B · REQ-009/033/034/101/102 · ADR-027 SD-01/06 · ADR-029

Run from the repository root on the Windows host. / 在 Windows 主机的仓库根目录运行。

```console
python -B -m tools.service_directory
python -B -m unittest discover -s tools/service_directory
```

In `expiry`, both clients share one unrestricted review. Both choices return
`SELECTED` at +59. At +60 the required operation returns `NO_MATCH` and the
optional comparison returns `NO_MODEL`. The editor remains visible until
withdrawal that same second. Both old cursors, rechecks, descriptions,
invocation checks and mappings then fail. The reader remains visible. Zero sends.

在 `expiry` 中，两个客户端共用一次未附加限制的评审。第 59 秒两种选择均为
`SELECTED`。第 60 秒必需操作返回 `NO_MATCH`，可选对照返回 `NO_MODEL`。
编辑器仍可见，直到同秒撤回。此后双方的旧游标、复核、详情、调用检查和映射均被拒绝。
阅读器仍可见，发送次数为零。

Previously lookup and withdrawal could rewind after selection. Both now reject
rewind. Invalid withdrawals preserve time and pages. Omitted time uses the
review clock or the standalone snapshot start. Host fixture only, with no
grant, dispatch, durable recovery, emulator, hardware or system CTS evidence.

此前选择后可回退查询和撤回时间，现均拒绝回退。无效撤回不改变时间和分页。
省略时间时使用当前评审时间，独立目录沿用快照起点。仅演示主机离线样例，
不授权、不派发，未验证持久恢复、模拟器、实机或系统 CTS。

## Patch history / 补丁决策历史

From the repository root / 在仓库根目录运行

```text
python -B -m tools.service_directory.audit_demo
python -B -m unittest tools.service_directory.test_audit_demo
```

For both fictional clients the economy rule selects cloud `a-v1-fast` (ceiling 6000).
Blocking cloud egress at the same instant leaves personal-domain `a-v1-high` (9000).
After withdrawal both records replay as `MATCH`. The other viewer and current lookup
remain denied. Changed egress or a missing fixture reference yields `UNVERIFIABLE`.
Zero sends. The combined test report simulates separate views without authenticating users.

两个虚构客户端按经济策略选择云端 `a-v1-fast`（上限 6000），同一时刻禁止向云端外发后
改选个人域 `a-v1-high`（9000）。撤回后两条记录复核均为 `MATCH`，跨客户端查看和当前
查询均被拒绝。外发限制变更或样例引用缺失时返回 `UNVERIFIABLE`。零发送。
汇总报告模拟独立视图，不认证用户。

## Offline patch preflight / 离线补丁预留

G3 WP-033B · REQ-097/099/102–104 · ADR-027/029 · Partial Windows host demo / Windows 主机局部演示

The fixture supplies independent use and spend consent. Reserve rechecks the
directory and placement. Losing either consent or revoking access blocks a hold.

样例分别提供使用和支出同意。预留前复核目录与选址，缺少任一同意或撤销访问权均拒绝预留。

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

### Restricted settlement history / 受限结算历史

G3 WP-033B · REQ-097/099/103–105 · ADR-027/029 · Partial offline demo / 局部离线演示

`python -B -m tools.service_directory.settlement_demo`

For editor patch `patch-1`, a later HELD retry returns the first handle and preserves
the original decision. Only the same fixture client, invocation, ledger and handle
can display it. A changed binding fails. Withdrawal blocks reuse while leaving
history readable. UNKNOWN retains 6000 of 12000 micro-USD. SETTLED(4500) and
receipt replay both leave 7500 available and 0 held. Views omit receipts.
Single-threaded, in memory only. No authentication, grant, dispatch or payment.

编辑器补丁 `patch-1` 在预留期间稍后重试，返回首次句柄并保留原决策。
仅原模拟客户端使用同一调用、账本和句柄可查看。绑定变更被拒绝。撤回后
不可复用，历史仍可读。结果未知时保留 12000 微美元中的 6000。结算 4500
及回执重放后均可用 7500、预留 0。视图不含回执。仅限单线程内存模拟，
无认证、授权、派发或付款。

## Batch 24 · Built-in intent discovery / 第 24 批 · 内置意图服务发现

v0.6 Alpha · G5 · WP-053A / WP-033A/B · REQ-004/009/100–102 · [Local routing / 本地路由](../../docs/V06-ROUTING.md)

Run the caller demo and regressions from the repository root. / 在仓库根目录运行调用方演示和回归测试。

```sh
python -B -m tools.service_directory.operations
python -B -m unittest discover -s tools/service_directory -t .
```

The trusted local harness constructs [OperationDirectory](operations.py) with a reviewed
`intent-manifest` body and a separate score snapshot. It supplies the client and time.
Search `dir:offline` for `intent.classify`, then pass the returned reference and integer
revision to `describe`. Both clients see the same unverified provider. Both invocation
checks fail. After `revoke_intent(Client.BUILTIN, "standard")`, only `precise` and
its context profile remain visible to that client. The other client keeps both
operations. Removing the last operation hides the listing, so the demo prints
visible counts 0 and 1. Other listings remain available. Calling `revoke_intent`
without an operation hides the whole intent listing. Full `revoke` blocks lookup for that client.
`remove_deployment()` hides the listing and scores from everyone.

可信本地测试程序提供已审核的 `intent-manifest`、独立评分快照、客户端和时间。
在 `dir:offline` 查询 `intent.classify`，将返回的引用和整数修订号传给 `describe`。
两端看到同一未经认证的提供方，调用检查均被拒绝。执行
`revoke_intent(Client.BUILTIN, "standard")` 后，内置客户端仅可查看 `precise` 及其
上下文配置，另一客户端仍可查看两项操作。撤销最后一项后条目隐藏，两端可见数量
分别为 0 和 1，其他条目仍可查询。`revoke_intent` 不带操作名时隐藏整个意图条目。
`revoke` 撤销该客户端的全部查询权。
`remove_deployment()` 对所有客户端隐藏该条目及评分。

| Operation / 操作 | Minimum / 最低分 | Profiles in priority order / 按优先级排列的配置 |
| --- | ---: | --- |
| standard | 50 | compact 4096 KiB, context 8192 KiB |
| precise | 66 | context 8192 KiB only / 仅支持上下文配置 |

Both operations use embedded local classification on supplied UTF-8 text at zero
charge. No qualifying profile within budget means `NO_MATCH`. No remote fallback or
retry. The demo uses synthetic scores 50 and 66. The harness checks both whole
percentages against six-probe `status-v1` rounding and pins service, version and
fixture deployment. Changing the manifest or deployment requires a new review.
A threshold match says nothing about available memory, caller authority or score
freshness. Routing must measure again. Listing revision 1 and service version
`1.0.0` are separate. This in-memory detail view is internal to the demo.

两项操作都只在本地对输入的 UTF-8 文本做内嵌分类，费用为零。预算内无合格配置时
返回 `NO_MATCH`，不转远程、不重试。演示使用模拟分数 50 和 66。测试程序按
`status-v1` 六次探测向下取整的规则检查两项百分比，并核对服务、版本和模拟部署。
更换清单或部署须重新审核。达标不能证明内存充足、调用方有权或评分仍然有效，
路由时须重新测量。条目修订号 1 与服务版本 `1.0.0` 分开处理。内存详情仅供内部演示。

These host checks include filtering per caller and operation, revocation and
rejection of a mismatched deployment. Manifest comparison reads the Rust CLI test
fixture. The checks do not execute Rust or verify authenticated identity, dispatch,
payment, guest, emulator or physical hardware. No gate or CTS status changes.

这些主机检查覆盖按调用者和操作过滤、撤权及部署不匹配时拒绝。
清单对照读取 Rust CLI 测试样例。该检查不运行 Rust，不验证真实认证、派发、支付、
来宾、模拟器或实机。门禁和 CTS 状态不变。
