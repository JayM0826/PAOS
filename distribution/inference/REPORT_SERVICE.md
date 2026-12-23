# One memory observation / 单条内存观测

A trusted host selects a report and passes only its available-memory flag, `low` or `normal`, to `run_report(target, pressure)`. The host is responsible for the source and freshness of that flag. The service accepts no report file, note, identifier, raw measurement or free-form prompt. Run the synthetic example from the repository root.

可信宿主选择报告，仅向 `run_report(target, pressure)` 传入可用内存标志 `low`（偏低）或 `normal`（正常）。宿主负责确认来源和时效。服务不接收报告文件、便签、标识符、原始数值或自由文本。以下合成示例在仓库根目录运行。

```sh
python -B -m distribution.inference.report_service --pressure low --endpoint https://api.example.org/v1/chat/completions --model sample --revision v1 --input-rate 1000 --output-rate 2000
python -W error -B -m unittest distribution.inference.test_report_service
```

The offline preview shows the exact message contents, destination, model, revision, rates in micro-USD per thousand tokens and the maximum local reservation (320 micro-USD here). Its digest binds those inputs, the token limits and the reply vocabulary. A changed proposal needs fresh approval. Preview performs no credential lookup or network access.

离线预览展示两条消息的准确内容、目的地、模型、版本、每千 token 微美元费率与本地预留上限（示例为 320 微美元）。摘要绑定以上输入、token 限制及回复词表。提案变化后须重新批准。预览不读取凭据，不联网。

For an independently authorized call, use the [single-call approval fields](TRIAL_SERVICE.md) with this module and this preview's digest, or pass a `trial_service.Approval` as the third argument. Use the reviewed destination's dedicated credential and a private ledger in a separate directory. Operator arguments cannot authenticate consent. Verify provider billing and transfer scope separately. The local reservation cannot enforce provider charges.

仅在另行获准后，使用本模块、本次预览摘要和[单次批准参数](TRIAL_SERVICE.md)，或将 `trial_service.Approval` 作为第三参数传入。使用获批目的地的专用凭据，在独立目录保存私有账本。命令行参数无法鉴权。须另行核实供应方计费和外发范围，本地预留无法强制限制供应方收费。

The [ledger](BUDGET.md) uses the exact invocation ID. Before sending, it reserves the ceiling and records STARTED. A settled reply yields only a suggestion, `review_memory` or `monitor`. It grants no device or task authority. A disconnect or rejected response after start leaves the outcome UNCERTAIN and advice unavailable. Preserve the ledger and reconcile manually. Never retry, switch models or infer success. The isolated tests substitute the credential reader and HTTP transport. They verify neither live service behavior nor real fees.

[账本](BUDGET.md)使用原调用编号。发送前预留额度并记录 STARTED。结算后只返回建议 `review_memory`（复查内存）或 `monitor`（继续观察），不授权设备或任务操作。开始后若断连或回复被拒，结果为 UNCERTAIN，建议不可用。保留账本，人工对账。禁止重试、切换模型或推断成功。隔离测试替换凭据读取与 HTTP 传输，未验证真实服务或费用。

## Select a saved Edge observation / 选择已存 Edge 观测

Use an ordinary Linux account and the private stopped pair from the [unified lab](../unified/README.md). Supply the absolute bundle directory, manifest digest, absolute Core reader path, absolute pair directory and one-based report number. The example previews the first report with a synthetic tariff and no external call.

以 Linux 普通用户使用[统一实验环境](../unified/README.md)的私有停机卷对。依次传入制品目录绝对路径、清单摘要、Core 读取器绝对路径、卷对目录绝对路径及从一开始的报告编号。示例按合成费率预览第一份报告，不对外调用。

```sh
python3 -B -m distribution.unified.report_preview "$bundle" "$pin" "$cli" "$root" 1 \
  --endpoint https://api.example.org/v1/chat/completions --model sample --revision v1 \
  --input-rate 1000 --output-rate 2000
python3 -W error -B -m unittest distribution.unified.test_report_preview
```

The host holds the pair lock, requires revoked access and verifies the checkpoint, both volume digests, identities and Core histories. It reads the selected row from a sealed desktop copy. Only the saved Edge low-memory flag selects the outgoing message. This is a historical observation. The host never polls a device. Direct pressure overrides are rejected.

宿主持有卷对锁，要求已撤销访问权，核对检查点、双卷摘要、身份与 Core 历史，从桌面卷密封副本读取所选行。仅已存的 Edge 低内存标志决定外发消息。该值属于历史观测，不会再次查询设备，也不能从命令行覆盖。

For a separately approved call, retain this entry point and use its own preview digest for the single-call options above. The local digest includes the report number and checkpoint with both volume pins. Selecting another report or replacing a volume requires fresh approval even when the flag is unchanged. Keep the ledger and credential outside both directories. The host holds the lock through the call. The automated selection tests use synthetic volumes and provider doubles.

另行获准后，仍使用本入口，以本入口返回的预览摘要填写上文单次批准参数。本地摘要绑定报告编号和包含双卷摘要的检查点。更换报告或卷后，即使标志相同也须重新批准。账本和凭据须放在制品与卷对目录之外。宿主持锁至调用结束。自动选择测试使用合成卷和服务替身。
