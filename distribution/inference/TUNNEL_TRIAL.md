# Operator tunnel trial / 操作者代理联验

[Implementation / 实现](tunnel_trial.py) · [Offline tests / 离线测试](test_tunnel_trial.py) · [Direct provider / 直连客户端](PROVIDER.md) · [#357](https://github.com/JayM0826/PAOS/issues/357)

## Scope / 范围

Use a trusted host and an independently approved endpoint. Direct mode still rejects non-public DNS answers. When a known local proxy handles synthetic DNS, an operator can explicitly select a separate CONNECT route. There is no discovery, automatic fallback, redirect handling, proxy authentication or change to OS settings. This trial does not enable guest networking.

仅在可信宿主上使用已独立批准的端点。直连继续拒绝非公网解析。已知的本机代理接管合成地址时，操作者可以单独选择 CONNECT 通道。不自动发现、回退、跟随重定向、向代理认证或修改系统设置。此联验不启用来宾网络。

## Runbook / 复验流程

1. Check ownership and policy of the loopback listener. Restrict proxy egress to the approved public service. The client cannot check the upstream numeric address selected by the proxy. Keep the operating system trust store under operator control. / 核对回环监听者归属与策略，限制代理只访问获准的公网服务。客户端无法验证代理最终选用的上游 IP。系统信任库须受控。
2. A trusted launcher constructs `Route(endpoint, proxy_port)` from private configuration. Only IPv4 loopback, ports 1024–65535 and the target HTTPS port 443 with path `/v1/chat/completions` are supported. `inspect_route(route)` performs DNS and TLS checks without reading a key or sending a prompt. CONNECT reveals the host and port to the proxy. Verify the leaf digest independently. A digest observed through the same route only detects a change between connections. / 可信启动器从私有配置建立路由。只支持 IPv4 回环、1024–65535 端口及目标 HTTPS 443 和上述路径。预检只查 DNS 与 TLS，不读取密钥或发送提示。代理可见目标域名与端口。证书摘要应独立核对，同路径预检只能检测两次连接间的变化。
3. Review the exact endpoint, model, leaf digest, absolute new directory under a private parent and case. `approval_digest(route, model, pin, root, pressure)` binds these and the fixed action. The digest represents configuration, not authentication. Never automatically approve its output. Check outbound authority, pricing and spending separately. This operator experiment caps one request and 32 output tokens per new directory. It has no monetary ledger. Use the [rated service](TRIAL_SERVICE.md) for budgeted operation. / 核对端点、模型、证书摘要、私有父目录下的新绝对路径、样本与动作。配置摘要不认证身份，禁止自动批准。外发权限与计费须另核。每个新目录只允许一次请求，输出上限 32 个 token，无金额账本。预算运行使用原有计价服务。
4. For a separately approved trial, the trusted launcher calls `run_once(route, model, pin, root, read_key, approval=reviewed_digest, pressure=case)`. Bind the credential reader to the approved destination. Read only after TLS hostname, chain and pin checks. Use synthetic data only. No arbitrary prompt or model command is accepted. The parser validates the exact model, one finished assistant choice, control fields, label and token counts. Unused vendor metadata is discarded. / 单独批准后由可信启动器调用。凭据读取函数须绑定获准目标，证书链、主机名和摘要均通过后方可读取。只使用合成输入，禁止任意提示或模型命令。核验精确模型、唯一完整回复、控制字段、动作标签与用量，丢弃无关扩展元数据。
5. Keep the directory and any incomplete files. Never automatically retry. Missing results after start or UNCERTAIN require independent reconciliation. A new directory is a new authorization decision. / 保留目录与未完成文件，禁止自动重试。已开始但缺结果或状态未决时单独对账，新目录须另行授权。

| Case / 样本 | Permitted action / 唯一允许的操作 |
|---|---|
| status | Classify a fixed storage question as system. Test locally for at least 512 MiB available on the evidence volume. Only ready or low is recorded. / 固定存储问题分类为 system，在本地检查证据卷是否至少有 512 MiB 可用，只记就绪或不足。 |
| low, normal | Match review_memory or monitor respectively and compute a synthetic memory reserve. / 分别匹配 review_memory 或 monitor，计算合成内存余量。 |

Run without provider access on unprivileged Linux with OpenSSL 3. / 在具备 OpenSSL 3 的 Linux 普通用户环境执行隔离测试。

~~~bash
python3 -B -W error -m unittest distribution.inference.test_tunnel_trial distribution.inference.test_provider distribution.inference.test_report_tls
~~~
