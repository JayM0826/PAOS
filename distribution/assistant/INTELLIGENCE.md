# One guest memory query / 来宾中的一次内存查询

After keyboard confirmation the Desktop claims the [Rust Core](CORE.md) task’s `infer` step and calls [`route`](intelligence.py) with the Core ledger. The image declares two required `status-v1` operations. Only the exact public phrases below are accepted. The transient HTTPS service listens on the guest's loopback. Neither a device sample nor a user document enters the request.

键盘确认后，桌面来宾领取 [Rust Core](CORE.md) 任务的 `infer` 步骤，向 [`route`](intelligence.py) 传入 Core 账本。镜像声明两个操作，均要求使用 `status-v1`，只接受下列完整公开短句。临时 HTTPS 服务仅监听来宾回环地址。设备采样与用户文档均不进入请求。

| Public phrase / 公开问题 | Invocation / 调用标识 | Rating set / 评分集 |
| --- | --- | --- |
| `compare device memory` | `assistant.compare` | Outside / 不计入 |
| `show memory usage` | `assistant.show` | First public example / 第一条公开样例 |

The [batch 55 runtime](../inference/runtime.py) evaluates the six public examples under separate reservations. English, Chinese and overall scores must each reach 100%. It then dispatches the approved question under an explicit `online-first` policy with one permitted destination. The [fixture](../inference/FIXTURE.md) returns fixed labels. This exercise measures protocol and policy behavior only. No external provider, local model fallback or real payment is enabled.

[第 55 批运行时](../inference/runtime.py)逐笔预留费用并评测六条公开样例。英文、中文与总分均须达到 100%。随后按显式 `online-first` 策略向唯一获准的地址派发经确认的问题。[测试服务](../inference/FIXTURE.md)按表返回固定标签。此处只验证协议和策略行为，未启用外部模型服务、本机模型回退或真实支付。

The account starts with 1,000 simulated micro-USD. Each reservation holds 320. The expected usage of 48 input and one output token costs 50. Seven settled calls consume 350 and leave 650. A successful task requires the exact `system` response and a fresh approval check. The caller still checks peer permissions before sampling. Revocation, a changed quote, an unexpected result or an existing invocation stops progress. Keep uncertain holds for reconciliation. Recovery reads the saved receipt without calling this module.

账户初始额度为模拟的 1,000 微美元，每次预留 320。按预期的 48 个输入词元和 1 个输出词元，每次扣减 50。七次结算共消耗 350，余 650。任务必须准确返回 `system` 且通过最新授权复核。调用方在采样前还须核对各设备的操作权限。撤权、报价变化、意外结果或已有调用均使流程停止。结果不明时保留预留额以便对账。恢复过程只读取已保存的回执，不调用本模块。

Only the Desktop holds the inference account. Server and Edge run separate local authorization checks for the [post-inference steps](../corelab/PROFILES.md). Micro receives a display status. The [earlier Python ledger path](STATE.md) remains a standalone regression exercise. Run the [Core integration checks](CORE.md) with `PAOS_CORE_CLI` set to the reviewed executable to test the current adapter.

只有桌面端持有推理账户。服务器和 Edge 在本地独立核验[推理后的操作](../corelab/PROFILES.md)，Micro 接收显示状态。[旧 Python 账本路径](STATE.md)仅用于独立回归。验证当前适配器时，将 `PAOS_CORE_CLI` 设为已审核的可执行文件路径并运行 [Core 集成检查](CORE.md)。

## Linux checks / Linux 检查

Use an unprivileged account with Python 3.11+, SQLite 3.37+, OpenSSL 3 and writable `/dev/shm`. Run from the repository root. / 在仓库根目录用普通账户执行，需要 Python 3.11 以上、SQLite 3.37 以上、OpenSSL 3 及可写的 `/dev/shm`。

```sh
python3 -W error -B -m unittest distribution.assistant.test_intelligence
python3 -W error -B -m unittest discover -s distribution/inference -t .
```
