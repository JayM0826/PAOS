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
