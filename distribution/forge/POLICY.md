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

1. Create `s = Session()` and call `s.start()` before sending `READ 1`. Only the designated Server receives the Edge sample for analysis. Its local classifier sees the preset question alone. Desktop can receive the complete report.
2. Give `decide(total, available, status)` the validated [relay](../constellation/machines.py) result in KiB. Require integers, `1 ≤ total ≤ 786432` and `0 ≤ available ≤ total`. Below 20% available is `LOW`. Otherwise require `NORMAL`. Forward only the returned `SHOW 1 LOW` or `SHOW 1 NORMAL` to Micro.
3. Call `confirm(line)` with the single exact reply after the relay removes the line ending. For example, `ACK 1 LOW` yields `{"task": 1, "status": "LOW", "ack": "ACK 1 LOW"}`. The relay still checks message order, guest shutdown and trailing data.

1. 保留同一个 `Session` 实例，在发送 `READ 1` 前调用 `start()`。仅指定服务器可接收 Edge 样本做分析。服务器的本地分类器只接收预置问题。桌面可接收完整报告。
2. 将[中继](../constellation/machines.py)核验过的结果传给 `decide(total, available, status)`。容量以 KiB 计，必须是整数，满足 `1 ≤ total ≤ 786432` 和 `0 ≤ available ≤ total`。可用比例低于 20% 为 `LOW`，其余应为 `NORMAL`。向 Micro 仅转发返回的 `SHOW 1 LOW` 或 `SHOW 1 NORMAL`。
3. 中继去掉行结束符后，调用 `confirm(line)` 严格匹配唯一应答。例如 `ACK 1 LOW` 返回 `{"task": 1, "status": "LOW", "ack": "ACK 1 LOW"}`。中继仍须检查报文顺序、访客关机和尾随数据。

All three calls share a 240-second deadline from construction. An invalid or repeated step raises `ValueError` and closes the session. Use `revoke()` to block further steps and `abort()` on disconnect or uncertain delivery. Discard pending commands and never retry. A revocation cannot recall bytes already sent.

三步共用从实例创建起算的 240 秒时限。步骤无效或重复时抛出 `ValueError` 并终止会话。撤权调用 `revoke()`，断连或投递结果不明时调用 `abort()`，丢弃待发指令，不得重试。已发数据无法撤回。

The session holds only transient state. This simulation provides no peer authentication, image verification, durable replay protection, general RPC or CTS verdict. The host remains responsible for binding actual images and serial streams.

会话只保留临时状态。本模拟不提供对端认证、镜像核验、持久防重放或通用 RPC，也不判定 CTS。宿主负责绑定实际镜像和串口流。
