# One offline memory report / 一次离线内存报告

[Issue 215](https://github.com/JayM0826/PAOS/issues/215) · [ADR-032](../../spec/adr/ADR-032-ui-independence.md) · REQ-003/005/006/014

Run from the repository root with Python 3.11+ and its standard library. The first command prints the selected services and a synthetic result at exactly 20% available memory. It accepts no arguments and starts no guests.

在仓库根目录使用 Python 3.11 及以上版本和标准库运行。第一条命令输出所选服务和可用内存恰好为 20% 时的模拟结果，不接受参数，也不启动访客。

```sh
python -B -m distribution.forge.policy
python -B -m unittest -v distribution.forge.test_policy
```

## Fixed route / 固定路径

| Profile / 规格 | Endpoint / 端点 | Target / 目标 | Role / 分工 | Image / 镜像 | Local capability / 实验能力 |
| --- | --- | --- | --- | --- | --- |
| Full | desktop | qemu-x86_64 | desktop | desktop.gz | REQUEST@1 |
| Edge | edge | qemu-x86_64 | collector | edge.gz | READ@1 |
| Full | server | qemu-x86_64 | server | server.gz | SAMPLE/route-standard@1 |
| Micro | micro | mps2-an385 | indicator | indicator.elf | SHOW@1 |

The trusted host fixes the requester, lab domain, task 1, policy epoch 1, authority term 1 and one report per session. It checks all four permissions and matches each endpoint, target, role, image name and capability revision. Profile labels describe the builds and grant no access. The revision suffix is local to this exercise. A missing match or ambiguous endpoint stops the exchange without fallback.

可信宿主固定请求方、实验域、任务 1、策略代次 1、授权任期 1 和每会话一份报告的额度。宿主检查四项权限，逐一核对端点、目标、分工、镜像名与能力版本。运行规格仅描述构建，不授予权限。版本后缀只用于本实验。匹配失败或端点有歧义时立即停止，不改走其他路径。

## Delivery / 交付

Use one `Session` in this order. Call each `authorize` after the [relay](../constellation/machines.py) finishes waiting, immediately before sending. The classifier sees only its preset question.

同一 `Session` 按下表顺序执行。每次都在[中继](../constellation/machines.py)完成等待后、实际发送前调用 `authorize`。分类器只接收预置问题。

| Call / 调用 | Action / 操作 |
| --- | --- |
| `start()` | Preflight all permissions before sampling. / 采样前预检全部权限。 |
| `authorize("edge")` | Request one sample with `READ 1`. / 请求采样一次。 |
| `authorize("server")` | Send the sample to the designated Server. / 转交样本至指定服务器。 |
| `decide(total, available, status)` | Verify the result. Require integer KiB values with `1 ≤ total ≤ 786432`, `0 ≤ available ≤ total`. / 核验结果及 KiB 整数范围。 |
| `authorize("micro")` | Send only the returned `SHOW 1 LOW` below 20% available or `SHOW 1 NORMAL` otherwise. / 可用比例低于 20% 发 LOW，其余发 NORMAL，仅发返回的指令。 |
| `confirm(line)` | Match the exact reply without line ending. Hold the receipt. / 严格匹配去掉行结束符的应答，暂存回执。 |
| `authorize("desktop")` | Send the full report to Desktop. / 发送完整报告至桌面。 |
| `authorize("restore")` | Request readback with key `r`. / 通过按键恢复面板并回读。 |
| `delivered()` | Finish after checking readback, shutdown and trailing data. / 核验回读、关机和尾随数据后完成。 |

For example, `ACK 1 LOW` yields `{"task": 1, "status": "LOW", "ack": "ACK 1 LOW"}`. Publish only after `delivered()` succeeds. The session expires 240 seconds after construction. An invalid or repeated step raises `ValueError` and closes it. Use `revoke()` to block further steps and `abort()` on disconnect or uncertain delivery. Discard pending commands and never retry. Revocation cannot recall bytes already sent.

例如 `ACK 1 LOW` 返回 `{"task": 1, "status": "LOW", "ack": "ACK 1 LOW"}`，仅在 `delivered()` 成功后发布。会话自创建起 240 秒到期。步骤无效或重复时抛出 `ValueError` 并终止会话。撤权调用 `revoke()`，断连或投递结果不明时调用 `abort()`，丢弃待发指令，不得重试。已发数据无法撤回。

The session holds only transient state. This simulation provides no peer authentication, image verification, durable replay protection, general RPC or CTS verdict. The host remains responsible for binding actual images and serial streams.

会话只保留临时状态。本模拟不提供对端认证、镜像核验、持久防重放或通用 RPC，也不判定 CTS。宿主负责绑定实际镜像和串口流。
