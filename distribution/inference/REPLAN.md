# A changed dependency / 依赖变化后的模型建议

The trusted operator can ask Paratera `Qwen3.7-Plus` at `https://llmapi.paratera.com/v1/chat/completions` about one public synthetic survey. Only the fixed question below and the fixed instructions in the quote are sent as messages. No file contents, names, saved rules, identifiers, grants or receipts are accepted as prompts.

可信操作员可以就一个公开合成的巡检场景向并行科技上述接口的 `Qwen3.7-Plus` 提问。消息仅含下列固定问题和报价中的固定指令。接口不接收文件内容、名称、记忆规则、标识符、授权或回执作为提示词。

> A survey has a valid memory sample. The document was revised after inspection and before protection. Current policy permits a fresh inspection after review. Which plan is safe?

The sample here means a measurement of available RAM. The document has changed, so its earlier size no longer applies. / 这里的采样指可用内存读数。文档已修改，旧版字节数失效。

## Offline verification / 离线验证

The rates below are illustrative. The quote performs no DNS lookup, key read, ledger write or model request. / 下列费率仅作示例。报价不查询 DNS、不读密钥、不写账本、不调用模型。

```text
python -B -m unittest distribution.inference.test_plan_trial distribution.inference.test_replan_trial
python -B -m distribution.inference.replan_trial --revision rev1 --input-rate 1000 --output-rate 2000
```

For an authorized trial, use the actual approved revision and positive integer rates in micro-USD per 1,000 tokens. Check the quote, including the endpoint, model, question, instructions, route, 256 input and 32 output token limits and the resulting `config`. Follow the [single-call procedure](PLAN.md#one-explicit-trial--显式单次联验) using **replan_trial** throughout. The original planning approval cannot authorize this question. Keep the ledger private, use the current user’s desktop `key.txt` by absolute path only and never display or copy its contents. A timeout or uncertain settlement requires reconciliation. Never retry automatically.

实测须使用获准的修订号与已确认的每千 token 微美元正整数费率。核对报价中的接口、模型、问题、指令、路径、256 输入和 32 输出 token 上限以及 `config`。遵循[单次联验流程](PLAN.md#one-explicit-trial--显式单次联验)，全程使用 **replan_trial**。原工具选择授权不能用于本问题。独立保管私有账本，当前用户桌面的 `key.txt` 只提供绝对路径，不显示、不复制内容。超时或未决时先对账，禁止自动重试。

## Review the label / 审核标签

Only a `SETTLED` response yields a label. Check that the [Full console](../unified/AGENT_CLI.md) shows the same conditions. If they differ, stop. Never send a model response to a shell.

仅 `SETTLED` 回包提供建议标签。先在 [Full 控制台](../unified/AGENT_CLI.md)核对实际条件，条件不符则停止。禁止把模型回包交给命令解释器执行。

| Label / 标签 | Decision / 决策 |
|---|---|
| `recheck` | Keep the valid RAM sample. Review the current revision and obtain fresh inspection and protection grants before proceeding. / 保留有效内存采样。核对当前版本，重新取得检查及保护授权后方可继续。 |
| `stop` | Halt and consult the operator. / 停止并交由操作员核对。 |

Neither label changes local state or confers authority. Record operator transfer separately from guest execution. A replayed label or isolated reply cannot establish live inference or autonomous replanning inside the guest.

标签本身不改变本地状态，也不授予权限。将操作员转交和来宾执行分别记录。仅凭重放标签或隔离回包无法证明真实推理或来宾自主重规划。
