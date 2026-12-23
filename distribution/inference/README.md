# PAOS · Model routing for status queries / 状态查询的模型调度

[Architecture / 架构](../../spec/adr/ADR-035-online-inference.md) · [Checks / 验收](ACCEPTANCE.md) · [Host and boot boundary / 启动边界](BRIDGE.md) · [Results / 实测](https://github.com/JayM0826/PAOS/issues/243)

For a status query, an operator can prioritize a remote service within approved destinations. A device without local inference capacity can still use that path. The optional Rust classifier needs separate consent and hardware admission. Returning a label cannot authorize the operation. This is a trusted operator pilot, separate from the offline PC boot image.

状态查询可在操作者许可的目的地中优先使用线上服务。设备缺少本地推理算力时，仍可走这条路径。可选的 Rust 分类器需单独同意，并通过硬件准入。返回分类标签不能授权执行操作。本实验面向可信操作者，与离线 PC 启动镜像分开运行。

[Explicit local proxy trial / 显式本机代理联验](TUNNEL_TRIAL.md) · [Evidence / 实测](../../PROGRESS.md)

## Reproduce without internet / 无外网复验

Use a regular Linux account, Python 3.11+, SQLite 3.37+, OpenSSL 3, GCC and writable private temporary storage including `/dev/shm`. From the repository root, run the first two commands. The last two require the [reviewed Rust build](../../README.md) with its locked dependencies.

使用普通 Linux 账户，准备 Python 3.11+、SQLite 3.37+、OpenSSL 3、GCC 和可用的私有临时存储（含 `/dev/shm`）。在仓库根目录运行前两条。后两条需要按[构建说明](../../README.zh-CN.md)准备使用锁定依赖的 Rust CLI。

```sh
python3 -B -m distribution.inference demo
python3 -W error -B -m unittest discover -s distribution/inference -t .
python3 -B -m distribution.inference demo --local-cli "$PWD/target/debug/paos"
python3 -B -m distribution.inference.test_boot_bridge --local-cli "$PWD/target/debug/paos"
```

The [loopback fixture](FIXTURE.md) responds from a fixed table. Its six evaluations and one dispatch use seven HTTPS requests. With the example rates, the ledger starts at 1,000 simulated micro-USD and ends at 650. Denied and duplicate attempts add zero calls. The optional second backend can be `NOT_ADMITTED` when hardware is insufficient or unmeasurable. A perfect fixture score measures wiring only. Check the separate Rust result for actual CPU classification.

[回环测试服务](FIXTURE.md)使用固定回复。六条评级样本和一次派发共七次 HTTPS 请求。按示例价格，本地模拟余额从 1,000 微美元降至 650，拒绝和重复请求不增加调用。硬件不足或无法测量时，可选本机后端会显示 `NOT_ADMITTED`。回环满分只验证流程，实际 CPU 分类结果单独记录。

## Component boundaries / 组件边界

| Batch / 批次 | Input and outcome / 输入与结果 |
|---|---|
| [51 · HTTPS](PROVIDER.md) | One configured endpoint and fixed classification instructions. Require a bounded reply and explicit usage. / 一个指定端点，固定分类指令，限制响应并核验用量。 |
| [52 · CPU](HARDWARE.md) | Admit the reviewed `context` classifier on measured Linux x86_64 or aarch64 with one available CPU equivalent and 64 MiB available. No local LLM installation. / 只对内置分类器使用此阈值，限 Linux 双架构、至少一个可用整核等效和 64 MiB 可用内存。无本地大模型安装。 |
| [53 · Ratings](RATINGS.md) | Recompute three dimensions from six public bilingual labels. Expire evidence after one hour. / 六条公开双语样本复算中英与总分，一小时失效。 |
| [54 · Ledger](BUDGET.md) | Reserve a ceiling before each sample or task. Keep unresolved amounts unavailable. / 样本和任务逐笔预留，未确认款项不可再次使用。 |
| [55 · Selection](SCHEDULE.md) | Check authority, evidence, availability and budget before applying an explicit `online-first` policy. Recheck around durable start. / 先检查授权、评级、可用性和预算，再执行明示的线上优先策略。在持久化开始记录前后复查。 |

## External service / 外部服务

The command below computes an **offline** example. It performs no DNS lookup and reads no key. The rates are illustrative. Replace them with a reviewed quote and specify the complete HTTPS Chat Completions URL, exact model ID, and immutable deployment revision. The configuration digest includes the target, fixed instruction and limits. Update the revision whenever the deployment changes.

以下命令只做**离线**报价计算，不解析域名，不读取凭据。示例价格仅用于演算。真实使用时应先核定报价并填写完整 HTTPS 地址、精确模型 ID 和固定部署版本。配置摘要绑定目标、固定指令和限额。部署变化时须更新版本。

```sh
python3 -B -m distribution.inference quote \
  --endpoint https://api.example.org/v1/chat/completions --model sample \
  --revision v1 --input-rate 1000 --output-rate 2000
```

Both rates are integer micro-USD per 1,000 tokens. The defaults allow 256 input tokens for local accounting and request at most 32 output tokens. This example reserves 320 per call. Usage is rounded up once per call. The ledger enforces a local estimate. Only the provider can enforce an actual invoice limit. A receipt over the declared limit is uncertain.

两项价格均为每千词元的整数微美元。默认以 256 个输入词元作本地记账上限，请求最多 32 个输出词元。示例每次预留 320，按实际报告的用量逐次向上取整。本地账本控制估算额度，真实账单上限须由服务商控制。超限回执进入待核对状态。

**Live calls require separate informed approval.** Change `quote` to `online` only for an authorized test with the same reviewed settings. Supply all the following options. The command activates the chosen online policy for this invocation only. Do not place secrets on the command line, in the repository, or in CI.

**真实调用须单独确认。** 获准后才将 `quote` 改为 `online`，保持已审核配置，补齐下列参数。线上策略仅在本次调用中生效。不要将密钥写入命令行、仓库或 CI。

| Option / 参数 | Meaning / 说明 |
|---|---|
| `--approve-config` | Exact digest approved for this service. / 本次同意外发的服务配置摘要。 |
| `--case single` or `--case rated` | One public probe, or six separately authorized samples and at most one additional status query. The latter requires overall ≥80 and each language ≥66. / 单次公开探测，或六条逐笔评测加至多一条新状态查询。后者要求总分至少 80，各语言至少 66。 |
| `--cap` | Ledger cap in micro-USD. Require remaining headroom for one or seven ceilings. / 账本总额，分别要求余量至少覆盖一次或七次上限。 |
| `--ledger`, `--invocation` | Absolute path in a private directory, stable run ID. Reuse the ledger. Keep it across restarts. / 私有目录中的绝对路径与稳定调用编号。跨重启保留同一账本。 |
| `--key-file` | Absolute path to a single private regular file outside the checkout. Use mode 0600 on POSIX. Verify ACLs yourself on Windows. / 仓库外单独私有文件的绝对路径，POSIX 使用 0600，Windows 由操作者核对访问权限。 |

The operator supplies grants and evidence provenance. This trial has no public listener, service publication, general conversation, real payment integration, in-flight recall or automatic recovery of a provider charge. A failed command can leave earlier samples settled or an uncertain hold. Inspect and reconcile the same ledger before further action. Never change the ID or discard the ledger to force a retry.

授权和证据来源由受信操作者负责。本轮不开放公网监听、不发布服务，未覆盖通用对话、真实支付、在途撤回或外部扣费自动恢复。命令失败时，已完成样本可能已结算，结果未知的预留可能仍冻结。继续前须核对原账本，禁止改编号或丢弃账本强行重发。
