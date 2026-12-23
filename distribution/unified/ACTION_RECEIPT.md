# Reopen a simulated indicator receipt / 重开模拟指示回执

Run as an ordinary Linux user from the repository root. The demo uses a disposable directory. It reopens a matched receipt, checks three responses and denies a second attempt. The tests run a separate Python process for completion, revocation and abrupt exit during delivery.

在仓库根目录以 Linux 普通用户运行。演示在临时目录中重开已匹配的回执，核对三条响应并拒绝第二次交付。测试另起 Python 进程，分别验证完成、撤销和交付中途突然退出。

```sh
python3 -B -m distribution.unified.action_receipt
python3 -W error -B -m unittest distribution.unified.test_action_receipt distribution.unified.test_advice
```

## Host contract / 宿主约定

The trusted host assigns one stable journal directory per domain, desktop enrollment and Edge device. Call `initialize` once with an absent directory under a private 0700 parent. All cooperating processes must use that same directory. The report number identifies one simulated `memory.indicate` task within this binding. Only increasing numbers are eligible, even across sessions. A later number retires any skipped numbers. The journal retains at most 512 observations within 1 MiB. It stores identifiers, sample times, digests, measured flags and receipts. Keep it private.

可信宿主为每组域、桌面登记和 Edge 设备指定一个固定账本目录。在权限为 0700 的私有父目录下，首次用尚不存在的目录调用一次 `initialize`。所有协作进程须使用同一目录。绑定范围内，报告序号标识一次模拟的 `memory.indicate` 任务。即使会话更替，也只接受递增序号，跳过的旧序号同时失效。账本最多保存 512 条观测，总量不超过 1 MiB。内容包括标识符、采样时间、摘要、观测标志和回执，须私有保存。

Use the [offline review](ADVICE.md) with a trusted current observation, verified report history and separate indicator approval. Route every simulated delivery through `deliver(root, scope, review)`. A saved receipt never restores a grant. Call `revoke(root, scope)` before delivery to retire the task across processes. The host must also invalidate any live review on loss of access. The nonblocking directory lock serializes decisions. A busy lock means the requested operation failed, including a request to revoke. It cannot cancel a delivery already in progress.

沿用[离线审核](ADVICE.md)，要求可信的当前观测、已核验的报告历史和独立指示批准。所有模拟交付都须经 `deliver(root, scope, review)`。已保存的回执不能恢复授权。交付前调用 `revoke(root, scope)` 可跨进程作废任务。访问权限失效时，宿主还须使活跃审核失效。非阻塞目录锁串行处理决定。锁忙表示操作未成功，撤销请求也一样，无法取消已经开始的交付。

## Recovery / 恢复

The journal syncs a private staging file, replaces the active file and syncs the directory. Before calling the indicator double it records `uncertain`. The review checks freshness and revocation again. Only matching ACK, STATE and HEALTH for the same session, ordinal and measured status allow publication of `matched`. Use `inspect(root, scope)` to read an exact observation after reopening.

账本先同步私有暂存文件，替换正式文件并同步目录。调用指示替身前先记录 `uncertain`，审核流程再次核对时效和撤销情况。只有 ACK、STATE 和 HEALTH 的会话、序号和观测状态均匹配，才可发布 `matched`。重新打开后用 `inspect(root, scope)` 核对原始观测。

| State / 状态 | Next step / 处理方式 |
| --- | --- |
| `matched`, `revoked` | Preserve the result. Reject replay. / 保留结果，拒绝重放。 |
| `uncertain` | Block all further deliveries and preserve for diagnosis. / 阻止后续所有交付，保留现场诊断。 |
| Missing, malformed or staged files, I/O errors / 缺失、格式异常、暂存残留或读写错误 | Stop. Never rebuild, delete or retry automatically. / 停止，禁止自动重建、删除或重试。 |

This exercise uses synthetic observations and in-process doubles only. It tests process interruption on one trusted local filesystem. The checksum detects accidental changes. It cannot authenticate the writer or detect restoration of an older valid journal. No physical power failure, UART traffic, external inference, distributed exactly-once guarantee or real device action is covered.

本实验仅使用合成观测和进程内替身，验证可信本地文件系统上的进程中断。校验和可发现意外改动，不能认证写入者或识别回滚到旧版有效账本。未验证真实断电、串口通信、外部推理、分布式恰好一次保证或实机操作。
