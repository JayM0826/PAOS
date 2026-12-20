# Resident assistant / 常驻助理

The Desktop supervises a separate Python process for one public memory command.
It accepts the exact phrase `compare device memory` from the
[image declaration](../assistant/intelligence.py). The child receives a
single operation byte over a private pipe. A verified `system` result maps
to `compare` only for that operation. The Desktop must claim a task in the
[resident Core](core.py) and check peer permissions separately. Classification
has no device authority.

桌面进程监管一个独立的 Python 工作进程，只接受[镜像声明](../assistant/intelligence.py)
中的完整公开指令 `compare device memory`。子进程通过私有管道接收单字节操作码。
仅对该操作，将通过核验的 `system` 结果映射为 `compare`。桌面仍需通过
[常驻 Core](core.py) 领取任务，另行核验对端权限。意图分类不授予设备操作权。

## Route and scope / 路由与范围

Each worker starts a [temporary HTTPS fixture](../inference/FIXTURE.md) at
`127.0.0.1`. Its six bilingual `status-v1` examples must score 100% in
English, Chinese and overall. The [scheduler](../inference/runtime.py)
rechecks the rating, one-hour validity, destination and budget per decision.
The policy uses `online-first`. The fixture supplies fixed labels to exercise
that protocol. No external service, API credential, personal data, device
sample or real payment is involved. The worker starts with an empty
environment. Its ephemeral fixture token stays inside the process.

每个工作进程在 `127.0.0.1` 启动[临时 HTTPS 测试服务](../inference/FIXTURE.md)。
六条 `status-v1` 双语样例的英文、中文和总分都必须达到 100%。
[调度器](../inference/runtime.py)对每次决策复核评级、一小时有效期、
目的地和预算。路由策略为 `online-first`。测试服务用固定标签验证协议流程。
整个过程不访问外部服务，不使用外部 API 凭据、个人数据或设备采样，不产生实际费用。
子进程以空环境启动，临时测试令牌仅在该进程内使用。

PAOS normally uses authorized online models. Optional local inference
requires explicit opt-in and a qualified target device. This exercise
registers no local candidate. Loss of connectivity cannot enable one.
A failed rating, unexpected usage, expired report or unavailable service
blocks the decision.

PAOS 通常调用获准的线上模型。可选本地推理要求明确选择且目标硬件达标。
本次联验未登记本地候选，断网也不会启用本地推理。评级不合格、用量不符、
报告过期或服务不可用都会阻止决策。

## Budget and recovery / 预算与恢复

The parent owns a private SQLite inference account in `/dev/shm` for one
`Worker` context. Each invocation reserves 320 simulated micro-USD before
credential lookup. The fixture uses 48 input tokens and one output token,
settling 50 per call. These amounts are separate from persistent Core task
credits. Worker restart preserves this account, including uncertain holds,
and runs six new evaluation calls under a fresh generation. The supervisor
waits up to 90 seconds for readiness and 35 seconds per decision. Failure
never replays the request. Closing the context removes its temporary
account. This account does not survive Desktop or guest restart.

父进程为每个 `Worker` 上下文在 `/dev/shm` 管理一个私有 SQLite 推理账户。
每次调用在取凭据前预留 320 模拟微美元。测试服务按 48 个输入词元和 1 个输出词元
结算，每次扣减 50。此账户与 Core 的持久任务额度分开核算。子进程重启后沿用原账户，
保留结果不明的预留额，并以新的调用标识重新评测六次。监管进程最多等待 90 秒就绪，
每次决策最多等待 35 秒。请求失败后禁止重发。关闭上下文会移除临时账户，桌面进程
或来宾重启后该账户不延续。

| Checkpoint / 检查点 | Balance / 余额 |
| --- | ---: |
| Session starts / 会话初始 | 10,000 |
| Six evaluations / 六次评测 | 9,700 |
| 100 consecutive comparisons / 连续比较 100 次 | 4,700 |
| SIGKILL, restart and re-evaluate / 强制终止、重启并重新评测 | 4,400 |
| One new comparison / 再次比较 | 4,350 |

## Linux verification / Linux 验证

Use a non-root user with Python 3.11+, SQLite 3.37+, OpenSSL 3 at
`/usr/bin/openssl` and writable `/dev/shm`. The tests use a live subprocess
and loopback listener. Device actions and guest boot are covered separately.

使用非特权账户，需 Python 3.11 以上、SQLite 3.37 以上、位于 `/usr/bin/openssl` 的
OpenSSL 3 和可写的 `/dev/shm`。测试使用真实子进程与回环服务。
设备动作和来宾启动另行验证。

```sh
python3 -B -W error -m unittest -v distribution.resident.test_assistant distribution.inference.test_local_route
```
