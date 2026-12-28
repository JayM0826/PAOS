# One public model proposal / 单次公开样本模型提案

This operator adapter asks Paratera `Qwen3.7-Plus` at `https://llmapi.paratera.com/v1/chat/completions` one fixed question, `How many bytes are in this document?`. The only other message is the quoted tool-selection instruction. The adapter never accepts a document, filename, private inventory or free-form prompt. It proposes one label and cannot grant access or execute a resource operation.

操作员适配器只向并行科技上述接口的 `Qwen3.7-Plus` 提交固定公开问题和报价中列明的工具选择指令。不接收文档、文件名、私有清单或自定义提示词。模型只能提出一个标签，无法授权或执行资源操作。

## Offline first / 先离线核算

Run in a trusted checkout. These rates are synthetic test inputs. They carry no pricing or spending authority. / 在可信检出目录运行。以下为合成测试费率，不代表实际价格或支出授权。

```text
python -B -m unittest distribution.inference.test_plan_trial
python -B -m distribution.inference.plan_trial --revision rev1 --input-rate 1000 --output-rate 2000
```

Replace both rates with verified positive integer micro-USD per 1,000 tokens and the revision with the operator's approved revision before reviewing the real quote. Check the endpoint, model, instructions, sample, limits and `config`. The local ceiling covers 256 input and 32 output tokens. Only the provider can enforce the invoice. The default performs no DNS, credential read, ledger creation or model call.

核对实际报价前，先将两项费率换成已确认的每千 token 微美元正整数单价，修订号换成操作员认可的版本。核对接口、模型、指令、样本、限额和 `config`。本地按 256 个输入、32 个输出 token 计算预留上限，实际账单由服务商控制。默认不查询 DNS、不读凭据、不建账本、不调用模型。

## One explicit trial / 显式单次联验

With separate consent for this exact transfer and cost, repeat the reviewed quote command **once** with all of the following arguments. Use a private ledger outside the checkout and an approved absolute path to the current user's desktop `key.txt`. Supply only its path. Never print, log or copy the key. Keep the same ledger and unique invocation ID for reconciliation.

另行确认本次外发内容与费用后，给已核对的报价命令追加以下全部参数，**只执行一次**。账本置于仓库外私有目录，密钥文件位于当前用户桌面的 `key.txt`，只传已批准的绝对路径。禁止打印、记录或复制密钥。保存原账本及本次唯一调用编号以供对账。

```text
--online --approve-config DIGEST --approve-transfer --approve-spend --calls 1 --cap CAP --invocation ID --ledger ABS_LEDGER --key-file ABS_KEY_PATH
```

`CAP` is the approved ledger total in micro-USD. For a previously verified local CONNECT route, include `--proxy-port PORT --pin CERT_SHA256` in **both** commands. The lowercase SHA-256 pin must match the verified TLS leaf certificate before reading the key. No route fallback or automatic retry. A denied or uncertain result carries no label. Preserve the ledger and reconcile any interrupted or uncertain trial.

`CAP` 为已批准的账本总额，单位微美元。若使用已核验的本地 CONNECT 通道，报价和实测均须包含 `--proxy-port PORT --pin CERT_SHA256`。验证 TLS 叶证书摘要与小写 SHA-256 固定值一致后才读取密钥。禁止自动切换路径和重试。拒绝或未决均无标签，遇中断或未决保留账本并对账。

## Check the proposal / 核对提案

In the [Full domain console](../unified/AGENT_CLI.md), use a synthetic file and `plan ask alpha note How many bytes are in this document?`. For the same request only, inspect a `SETTLED` result and compare its `label` with the current plan and inventory. The expected choice is `inspect`. Reject `protect` or `memory` for this question even if billing settled. Treat `unsupported` as no action. Never pipe model output to a shell. The operator may enter `plan select P inspect` using the observed plan ID, review the selected revision and independently authorize execution as in the console guide. A manual label or isolated test alone provides no online evidence.

在 [Full 域控制台](../unified/AGENT_CLI.md)使用合成文件，输入 `plan ask alpha note How many bytes are in this document?`。只对相同问题核对 `SETTLED` 回包中的 `label`、当前计划及资源清单。本例期望 `inspect`，即使结算成功也应拒绝不符意图的 `protect` 或 `memory`。`unsupported` 表示不执行。禁止将模型输出直接管道传给命令解释器。操作员可用实际计划号输入 `plan select P inspect`，核对所选版本后按控制台指南独立授权执行。仅凭手工标签或隔离测试无法证明线上调用。
