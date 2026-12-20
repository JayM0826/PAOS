# HTTPS protocol check / HTTPS 协议联验

Run in a trusted Linux lab as a regular user with Python 3.11+, TLS 1.3, OpenSSL 3 at `/usr/bin/openssl` and writable `/dev/shm`. The command runs from the repository root. No provider credentials or Internet access are needed.

在可信 Linux 实验环境中，以普通账户从仓库根目录运行。需要 Python 3.11 以上版本、TLS 1.3、`/usr/bin/openssl` 下的 OpenSSL 3 和可写的 `/dev/shm`。无需供应商凭据或外网。

```bash
python3 -B -m unittest -v distribution.inference.test_fixture
```

The [fixture](fixture.py) checks the [adapter](provider.py) over real loopback HTTPS. Each `with Fixture() as lab` binds only `127.0.0.1` on a fresh port. Use `lab.endpoint`, `lab.api_key` and `context=lab.context` together. The client verifies the IP address and trusts only this temporary certificate. The fixture removes its certificate and key files before listening. A forced stop during generation can leave files in the private temporary directory. Do not retain or publish them.

[模拟服务](fixture.py)通过真实回环 HTTPS 检查[适配器](provider.py)。每次进入 `with Fixture() as lab` 仅在 `127.0.0.1` 绑定系统分配的端口。配套使用 `lab.endpoint`、`lab.api_key` 和 `context=lab.context`。客户端核验 IP 地址，仅信任本轮临时证书。服务监听前已移除证书和密钥文件。生成时强制中断可能在私有临时目录留下文件，不应保留或发布。

One worker accepts a single length-framed POST per connection to `/v1/chat/completions`. It limits headers to 8 KiB, body to 16 KiB and the whole connection to three seconds. `lab.calls` counts complete request frames, including denied bearer tokens. Failed handshakes and incomplete frames do not count. The server does not log requests.

单线程服务每条连接只接受一次到 `/v1/chat/completions` 的定长 POST 请求。首部最多 8 KiB，正文最多 16 KiB，整个连接限时三秒。`lab.calls` 统计完整请求帧，包含令牌被拒的请求，不计握手失败或报文不完整。服务不记录请求内容。

Replies look up the six public [status-v1 cases](ratings.py). The extra public query `compare device memory` returns `system` and does not enter the rating set. All other inputs return `unknown`. Usage is fixed at 48 input tokens and one output token. This tests protocol handling and accounting with synthetic data. It cannot measure model quality, provider availability, actual token use or spending.

响应按六条公开的 [status-v1 样例](ratings.py)查表。另一个公开问题 `compare device memory` 返回 `system`，不进入评分集。其余输入返回 `unknown`。用量固定为 48 个输入词元和 1 个输出词元。本实验用模拟数据验证协议处理与记账，不能据此评定模型能力、供应商可用性、实际用量或支出。

For model IDs ending in the exact name `qwen3.7-plus` (case-insensitive, optional slash-separated namespace), the fixture requires `enable_thinking` set to JSON `false` and simulates an empty tool list and null reasoning field. All other IDs must omit the option. This checks the selected wire format only.

若模型标识最后一段为 `qwen3.7-plus`（忽略大小写，允许用斜杠分隔的命名空间），测试服务要求 `enable_thinking` 为 JSON 布尔值 `false`，并模拟空工具调用列表和空值思考字段。其他模型须省略该选项。此处仅检查约定的报文格式。
