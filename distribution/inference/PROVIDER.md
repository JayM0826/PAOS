# Status-query adapter / 状态查询适配器

[ADR-035](../../spec/adr/ADR-035-online-inference.md) · G3 · WP-031 · REQ-015/031 · [Implementation / 实现](provider.py) · [Offline tests / 离线测试](test_provider.py)

### Before calling / 调用前

The trusted pilot must authorize execution, transfer to the configured provider and spending, then reserve the budget. The adapter performs one HTTPS Chat Completions POST. It sends the model ID, fixed instruction, separate user text, output limit, zero temperature and streaming disabled. When the final slash-separated model segment is `qwen3.7-plus` (case-insensitive), the request also sets `enable_thinking` to JSON `false`. This is a tested request template. Live provider support and pricing remain unverified.

可信试验程序须先核验执行权限、指定提供方的数据外发权限及支出许可，完成预算预留。适配器只发送一次 HTTPS Chat Completions POST。请求包含模型标识、固定指令、单独的用户文本、输出上限、零采样温度及关闭流式输出的设置。若模型标识最后一个斜杠分隔段为 `qwen3.7-plus`（忽略大小写），另将 `enable_thinking` 设为 JSON `false`。已验证请求模板，未验证线上提供方支持情况或实际计费。

| Boundary / 边界 | Accepted profile / 接受范围 |
|---|---|
| Target / 目标 | HTTPS, lowercase ASCII DNS name, optional port, exact path ending in `/chat/completions`. No user information, query, escape sequences or fragment. / HTTPS、小写 ASCII 域名、可选端口、以 `/chat/completions` 结尾的确切路径，禁止用户信息、查询串、转义及片段。 |
| Network / 网络 | Check all DNS answers, connect to one public address, verify the original hostname and chain with TLS 1.2 or newer. No proxy, redirect, address fallback or automatic retry. Only the isolated [fixture](FIXTURE.md) uses a custom verified context and `127.0.0.1`. / 检查全部 DNS 结果，只连接一个公网地址，使用 TLS 1.2 或更高版本核验原始主机名及证书链。不使用代理、重定向、备用地址或自动重试。仅隔离回环实验使用经验证的自定义上下文。 |
| Input / 输入 | Model ID up to 64 ASCII characters, bearer token up to 512, nonblank user text up to 4,096 UTF-8 bytes, JSON up to 16 KiB. / 模型标识最多 64 个 ASCII 字符，令牌最多 512 个，非空白用户文本最多 4,096 个 UTF-8 字节，JSON 最多 16 KiB。 |
| Limits / 上限 | 1–256 output tokens, default 32. Elapsed deadline 10 seconds by default, at most 30. At most four concurrent DNS lookups, which can outlive a caller but never send the request. / 输出 1–256 个词元，默认 32。共用截止时间默认 10 秒，最长 30 秒。最多并发四个 DNS 查询，超时后可能继续解析，但不能派发请求。 |
| Reply / 响应 | HTTP 200, uncompressed JSON, length-framed or chunked. Up to 64 KiB including headers and framing. One completed assistant label from `system`, `service`, `task`, `unknown`. Reject actions, nonempty reasoning, malformed JSON and duplicate fields. / HTTP 200，未压缩 JSON，定长或分块编码。含首部和分块开销最多 64 KiB。仅接受一个完整的助手分类标签，拒绝动作、非空推理文本、错误 JSON 或重复字段。 |
| Usage / 用量 | Exact integers. Input 1–1,000,000, output 1 through the requested limit. A supplied total must match their sum. / 仅接受整数。输入 1–1,000,000，输出 1 至请求上限。若给出总量，必须与两者之和一致。 |

A `Reply` contains only the label and usage. It confers no permission. Treat `ProviderError` after dispatch as uncertain and keep the reservation. The adapter does not retain query or raw response logs. Remote retention and deletion depend on the configured provider.

`Reply` 仅含标签和用量，不授予权限。派发后出现 `ProviderError` 时结果未知，应保留费用预留。适配器不记录查询和原始响应。远端保留与删除行为取决于所选服务。

The following checks use synthetic data, mocked transport and isolated loopback TLS on Linux. / 以下检查仅使用合成数据、模拟传输和 Linux 隔离回环 TLS。

```sh
python3 -B -m unittest distribution.inference.test_provider distribution.inference.test_fixture
```
