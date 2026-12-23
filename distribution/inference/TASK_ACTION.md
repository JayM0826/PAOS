# Local memory to-do / 本机内存待办

Run the isolated demonstration from the repository root on Linux with Python 3.11+ and SQLite 3.37+. The tests replace credential lookup and HTTP transport, block DNS and socket connections, and use temporary SQLite files. They exercise the real request builder, response parser, cost settlement and local action. No live provider or guest is needed.

在 Linux 仓库根目录使用 Python 3.11 及以上版本和 SQLite 3.37 及以上版本运行隔离演示。测试替换凭据读取和 HTTP 传输，阻断 DNS 和套接字连接，使用临时 SQLite 文件。实际执行请求构造、响应解析、费用结算及本地操作，无需线上服务或来宾。

```sh
python3 -W error -B -m unittest -v distribution.inference.test_task_action
```

The first test creates one OPEN entry, reopens it, rejects an invalid cancellation, marks it VOID and denies replay. The synthetic balance falls from 1,000 to 948 micro-USD after one request. Further tests reject late confirmation, unapproved calls, fabricated receipts, disconnects and contradictory advice.

首项测试创建一条 OPEN 待办，重新打开，拒绝无效作废操作，再标记为 VOID 并阻断重放。一次模拟请求后余额从 1,000 降至 948 微美元。其他测试覆盖确认过期、未获批准、伪造回执、断连以及建议与观测矛盾。

## Trusted host API / 可信宿主接口

1. Preview through [run_report](REPORT_SERVICE.md). The host verifies the observation source and supplies the normalized flag. For a separately approved request, pass the same target and flag to `task_action.run_task(target, pressure, approval, review)`. Keep the ledger in its own operator-owned directory with mode 0700. Store credentials outside it. The function calls the adapter directly and accepts no imported receipt.
2. The trusted `review` callback presents the proposed local effect, task ID, configuration digest and action. Only after separate operator approval may it return the exact `confirm` value within five minutes. Refusal leaves the settled charge intact. Never let the model or untrusted UI supply that decision.
3. Inspect `list_tasks(ledger_path)` and explicitly cancel with `void_task(ledger_path, task_id, approve=True)`. The sibling database with suffix `.tasks` retains up to 512 entries including void records. Preserve both files. After any interruption check both records manually. No automatic retry or reconstruction from past charges.

1. 通过 [run_report](REPORT_SERVICE.md) 预览。宿主核验观测来源并提供规范化标志。请求另行获准后，使用同一目标和标志调用 `task_action.run_task(target, pressure, approval, review)`。账本使用操作者独占、权限为 0700 的专用目录，凭据另存。函数直接调用适配器，拒绝导入回执。
2. 可信回调 `review` 展示本地操作、待办编号、配置摘要和建议。操作者单独同意后方可在五分钟内原样返回 `confirm`。拒绝创建不撤销已结算费用。不得由模型或不可信界面决定。
3. 通过 `list_tasks(ledger_path)` 查看，使用 `void_task(ledger_path, task_id, approve=True)` 主动作废。同目录后缀为 `.tasks` 的数据库最多保留 512 条记录，含作废项。保留两份文件，中断后人工核对两边的记录。禁止自动重试或根据历史费用重建待办。

The only effect is a local reminder to review low memory or monitor normal memory. No device change, background monitoring or Core dispatch occurs. The ledger confirms settlement. Advice comes from the in-process call. This trusted local pilot provides no authentication of arbitrary callers, rollback protection or atomic commit across databases.

唯一效果是生成本地提醒，内存偏低时建议复查，正常时建议观察。不改变设备、不启动后台监控、不派发 Core 任务。账本核对结算，建议来自进程内直接调用。此可信本地试验不提供任意调用者鉴权、回滚防护或跨库原子提交。

## Paired storage / 配套存储

Start with both paths absent. The inbox stores the ledger generation and checks it before reservation, again before transmission, and when listing, voiding or adding tasks. An existing standalone budget ledger cannot initialize an inbox. A missing half, interrupted setup, legacy inbox without a generation, or mismatched pair blocks use. Stop and reconcile both original files under exclusive operator control. Never delete the surviving file to restart. Loss or rollback of both files together cannot be detected locally.

首次使用时两个路径都应不存在。待办库保存账本代次，在预留前、发送前及列出、作废、添加待办时核对。已有的独立预算账本不能初始化待办库。单库缺失、初始化中断、旧待办库缺少代次或两库不匹配均阻止使用。请停止操作，由操作者独占核对两份原始文件。禁止删除幸存文件来重新开始。仅凭本地文件无法检测两库同时丢失或一同回滚。
