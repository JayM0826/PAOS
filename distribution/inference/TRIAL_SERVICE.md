# One public status sample / 单条公开状态样本

[Operator workflow / 操作者流程](README.md) · [Ledger / 账本](BUDGET.md) · [Provider / 供应方](PROVIDER.md)

From the checkout, preview the fixed messages, positive rates in micro-USD per 1,000 tokens, token limits, configuration digest and maximum local reservation. Example values are synthetic. The preview makes zero requests, reads no credential and opens no ledger.

在仓库根目录预览固定消息、正费率（每千 token 微美元）、token 限制、配置摘要和本地最高预留额。示例数值为虚构数据。预览不发请求，不读凭据，不打开账本。

```sh
python -B -m distribution.inference.trial_service --endpoint https://api.example.org/v1/chat/completions --model sample --revision v1 --input-rate 1000 --output-rate 2000
python -W error -B -m unittest distribution.inference.test_trial_service
```

A trusted host calls `run_trial(target)` for a quote and may pass an `Approval` as the second argument only after independent authorization. The CLI requires all of `--online --approve-transfer --approve-spend --calls 1`, the reviewed digest in `--approve-config`, a positive account ceiling in `--cap` (micro-USD), a unique `--invocation`, and absolute local paths in `--ledger` and `--key-file`. Keep the private ledger directory separate from credential storage. Use a destination-specific credential. Supply paths only. Check provider rates, token accounting, transfer scope and actual spending controls independently. The local ceiling cannot enforce provider billing. Arguments record operator decisions and cannot authenticate anyone.

可信宿主调用 `run_trial(target)` 报价，仅在另行授权后才可传入第二参数 `Approval`。命令行须同时指定 `--online --approve-transfer --approve-spend --calls 1`，用 `--approve-config` 指定已复核摘要，`--cap` 指定正数账户上限（微美元），`--invocation` 指定唯一调用编号，`--ledger` 和 `--key-file` 指定本机绝对路径。私有账本目录与凭据分开存放。凭据专用于获批目的地，仅传路径。另行确认供应方费率、token 计量、外发范围与实际支出限制。本地预留不能限制供应方账单。参数记录操作者决定，无法鉴权。

Both entry points share the original single-case operator, `runtime.observe`, HTTPS classifier and ledger suffix `.eval.1`. Only the first public sample is eligible. No user input, local fallback, rating or action follows. Preserve the same account and invocation across entry points. Never retry after a failure. Reconcile uncertain outcomes manually. Exit 0 means preview or settled, 1 means denied or uncertain, 2 means stopped and requires checking the ledger. Tests substitute both credential reader and classifier.

两个入口共享原单样本流程、`runtime.observe`、HTTPS 分类客户端及账本编号后缀 `.eval.1`。仅允许第一条公开样本，不接收用户内容，不回退本机，不生成评级或执行动作。跨入口保留同一账户和调用编号。失败后禁止重试，结果不明时人工对账。退出码 0 表示预览或已结算，1 表示拒绝或结果不明，2 表示已停止并需核对账本。测试替换了凭据读取和分类客户端。
