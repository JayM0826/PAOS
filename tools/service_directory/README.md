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
| Expiry / 有效期 | The directory snapshot is dated 2029-01-01 UTC. The fixture ratings expire at Unix second 200. At directory time the planner returns `NO_MATCH`. The separate planning fixture at second 150 can reproduce the reviewed choice. / 目录快照时间为 2029 年 1 月 1 日 UTC。示例评级在 Unix 时间第 200 秒失效。按目录时间调度返回 `NO_MATCH`，只有单独回放第 150 秒的调度样例才能复现原决定。 |

Before deployment, review authenticated publisher ownership, effective grants, independent provider evidence, durable publication, withdrawal and settlement. This exercise cannot issue approvals or enable a service.

上线前仍需评审发布者归属认证、有效授权、独立的提供方证据、持久发布、撤回及结算。实验无法签发批准或启用真实服务。
