# Codex CLI adapter / Codex CLI 适配器

This development-only check uses the official Windows CLI with an existing
ChatGPT login. It does not ship in PAOS images, listen for requests, or
authorize system actions. The model receives the fixed public exercise in
[cases.py](cases.py) and a response schema. Its answers are test observations.
The application and the guest scheduler never delegate permissions to them.

此检查仅供 Windows 开发机使用，依赖已通过 ChatGPT 登录的官方 CLI。
适配器不随 PAOS 镜像分发，不开放服务，不授予系统操作权限。
应用只提交 [cases.py](cases.py) 中的固定公开题组和回答格式。
模型答案只用于评测，应用和来宾调度器均不据此授权。

## Offline checks / 离线检查

Use Python 3.11 or newer at the repository root. The first command tests
synthetic events and short-lived Python subprocesses. The second checks the
installed binary, CLI options and login status without submitting a prompt.
Neither command starts an inference turn.

在仓库根目录使用 Python 3.11 或更高版本。第一条命令使用合成事件和短时
Python 子进程测试。第二条命令核验 CLI 文件、命令选项和登录方式，不提交提示。
两条命令都不启动推理轮次。

```powershell
python -B -W error -m unittest tools.codex_lab.test_adapter
python -B -c "from tools.codex_lab.adapter import preflight; print(preflight())"
```

The adapter accepts the reviewed Windows installation of `codex-cli 0.179.0`
under the local OpenAI program directory. Its SHA-256 is pinned in
[adapter.py](adapter.py). Upgrades require verification of the OpenAI
Authenticode signature, a new digest and a review of command options,
feature names and JSONL events. Preflight checks the command with
`--help`, effective switches with `features list` in a temporary Codex
home, and the exact ChatGPT result of `login status`. The CLI owns
authentication. The adapter never opens credential files or forwards API
key variables.

适配器接受本地 OpenAI 程序目录内经核验的 Windows 版 `codex-cli 0.179.0`。
[adapter.py](adapter.py) 固定其 SHA-256 摘要。升级时须核验 OpenAI
Authenticode 签名，更新摘要，并复核命令选项、功能名称和 JSONL 事件。
预检通过 `--help` 检查命令，在临时 Codex 主目录使用 `features list`
核对开关，并严格匹配 `login status` 返回的 ChatGPT 登录方式。
凭据由 CLI 自行处理。适配器不打开凭据文件，不传递 API 密钥环境变量。

## Boundaries of a live run / 实测边界

- The caller must first obtain explicit consent and durably claim the
  single allowed run. The adapter checks `consent is True` per invocation.
  It has no cross-process quota store. A failure after dispatch may already
  have consumed quota. Never automatically retry it.
- The working directory starts empty. The schema sits outside it. The
  request uses stdin, the default CLI model, low reasoning effort,
  ephemeral mode and read-only sandboxing. The run skips user configuration,
  rules and repository checks, requests no project trust and disables
  shell commands, subagents, apps, plugins, hooks, browsing, image generation
  and web search. The MCP server map is empty.
- The adapter permits one `exec` process with a 120-second deadline.
  Each output pipe is bounded to 128 KiB. The public prompt must be under
  3 KiB and the answer under 1 KiB. The parser rejects unexpected events,
  tool use, repeated turns, duplicate keys and invalid schema values.
  Only the validated answer, reported usage, warning count and elapsed
  milliseconds reach the caller. Cached input is a subset of reported input. Missing
  reasoning counts remain unknown.
- CLI options and event rejection do not establish OS-level isolation.
  The CLI can add its own instructions and environment metadata. It
  controls authentication, service transport and any internal retries.
  The adapter cannot enforce a provider token or price ceiling. The
  adapter does not save raw CLI messages or diagnostics.

- 调用方必须先获得明确同意，并持久记录唯一一次实测的领取状态。
  适配器每次要求 `consent is True`，不独立维护跨进程配额。
  派发后的失败也可能消耗额度，禁止自动重试。
- 工作目录初始为空，格式文件存放在目录外。通过标准输入提交题组，
  使用 CLI 默认模型、低推理强度、临时会话和只读沙箱。运行时跳过用户配置、
  规则与仓库检查，不授予项目信任。关闭命令执行、子代理、应用、插件、
  钩子、浏览器、图像生成和网页搜索，MCP 服务表为空。
- 适配器只启动一个推理用 `exec` 进程，限时 120 秒。每条输出管道上限
  128 KiB，公开提示小于 3 KiB，答案小于 1 KiB。解析器拒绝异常事件、
  工具调用、重复轮次、重复字段和不符合格式的值。仅返回核验后的答案、
  CLI 上报用量、警告总数和耗时毫秒数。缓存输入已包含在输入总数中。
  未提供的推理词元数保留为未知。
- 命令选项和事件校验无法证明操作系统级隔离。CLI 可能附加自身指令及环境元数据，
  并自行管理认证、服务传输和内部重试。适配器无法强制供应商端的词元或价格上限，
  不保存 CLI 原始消息或诊断信息。

See the official [non-interactive guide](https://developers.openai.com/codex/noninteractive/)
and [configuration reference](https://developers.openai.com/codex/config-reference/)
for CLI behavior. / CLI 行为见上述官方非交互指南和配置参考。

## Offline receipt inspection / 离线回执检查

`extract(raw)` accepts in-memory JSONL bytes, performs no I/O and never
scores a result. It returns a fixed reason code, counts of known event
categories, usage where available, and at most the 20 validated enum
fields. It does not return messages or identifiers. Only `ok` denotes a
complete receipt. `usage` means the fields passed validation but usage
could not be verified. Do not score incomplete receipts. A tool event
rejects the answer. The stream must start with `thread.started`, contain
one turn and one final message, and end with `turn.completed`.

`extract(raw)` 接收内存中的 JSONL 字节，不读写文件，不评分。返回值限于固定
原因码、已知事件类别的计数、可核验的用量，以及最多 20 个通过校验的枚举字段。
不返回消息或标识符。仅 `ok` 表示回执完整。`usage` 表示枚举字段通过校验，
但用量无法核验。不完整的回执不得计分。出现工具事件即拒绝答案。
事件流必须以 `thread.started` 开始，只能有一轮和一个最终答案，
并以 `turn.completed` 结束。

The [0.179.0 event definitions](https://github.com/openai/codex/blob/rust-v0.179.0/codex-rs/exec/src/exec_events.rs)
include cache writes. The [JSONL processor](https://github.com/openai/codex/blob/rust-v0.179.0/codex-rs/exec/src/event_processor_with_jsonl_output.rs#L599-L629)
emits nonfatal warnings as completed error items with explicit warning severity.
The adapter accepts only that warning envelope and discards its text.
This compatibility change does not recover previously discarded output.

上述 0.179.0 事件定义包含缓存写入数。官方 JSONL 处理器将非致命警告编码为
已完成的错误条目，且明确标注警告级别。适配器仅放行这一警告结构，并丢弃原文。
此兼容性修改无法找回先前已丢弃的输出。
