# Direct inference transport / 直连推理传输

[Credential lease / 凭据租约](credential.py) · [Worker / 工作进程](event_process.py) · [Transport / 传输](native_transport.py) · [Offline tests / 离线测试](test_native_transport.py)

## Scope / 范围

The isolated classifier has an optional Linux API for a single direct TLS request. It requires a trusted launcher, an independently approved network path and a one-use credential source. The standard boot path never enables it. Existing QEMU forwarding and fixture tests remain separate. A passing loopback test proves neither public connectivity nor provider acceptance.

隔离分类进程提供一个可选 Linux 接口，用于单次直连 TLS 请求。启用前需要受信启动器、独立核准的网络路径和一次性凭据来源。默认启动不启用该接口。既有 QEMU 转发和替身测试单独验证。回环测试通过不能证明公网可达或真实服务接收成功。

## Provisioning boundary / 供应边界

1. Keep the desktop in its disconnected network namespace. Only the isolated service (UID/GID 1102, no supplementary groups) may use the approved route. Require egress controls limited to the reviewed public IPv4 address and TCP port 443. Enforce these controls before provisioning. The client has no DNS lookup, proxy selection, address rotation, redirect, retry or relay fallback. The API does not create routes or enforce firewall policy.
2. A trusted caller may pass the read end of a fresh anonymous Linux pipe to `service_launch._launch(native_fd=fd)`. The bootstrap passes only that descriptor and its decimal number to the supervisor, never to the desktop. The supervisor consumes the opportunity with its first worker. Close all other read ends. No runtime argument or environment variable may contain key bytes. Keep them out of the image, filesystem, logs, crash reports, artifacts and handover.
3. Use an ASCII JSON object on one line (up to 65,536 bytes before LF), with exactly three string fields. `ip` is the approved canonical public IPv4 literal, `pin` the independently reviewed leaf DER SHA-256 in 64 lowercase hex digits and `ca_pem` the reviewed CA certificates with JSON-escaped newlines. Then supply one ASCII credential line (1–512 bytes before LF) and close the writer immediately. Reject CRLF, extra data, named pipes and files. Size the private delivery appropriately and bound writer lifetime. Do not block boot by synchronously filling a pipe larger than its capacity.
4. After durable task admission the child verifies the certificate chain, hostname `llmapi.paratera.com` and exact leaf pin before reading the credential line. The caller-bound lease lasts 25 seconds from creation in the child and allows at most one release. This is a release deadline. It does not expire bytes waiting in a pipe before admission, rotate the upstream key or guarantee memory erasure. A trusted source must enforce provisioning lifetime. The only allowed request is the fixed public `show memory` classification using `Qwen3.7-Plus`, 32 output tokens maximum. On any failure, preserve the consumed attempt and do not retry.

1. 桌面保留在断网的独立网络命名空间。只有隔离服务（用户和组编号均为 1102，无附加组）可使用核准路径。供应前应在网络层将出站访问限制到核准的单一公网 IPv4 地址和 TCP 443 端口。客户端不执行 DNS 解析、代理选择、地址切换、重定向、重试或中继回退。此接口不创建路由，也不代替防火墙。
2. 受信调用方可将新建 Linux 匿名管道的只读端交给 `service_launch._launch(native_fd=fd)`。启动器仅向监管进程传入这个描述符及其十进制编号，不交给桌面。监管进程的首个工作进程即消耗这次机会。关闭其他读端。密钥字节不得出现在参数、环境、镜像、文件、日志、崩溃报告、交付物或交接记录中。
3. 首行为 ASCII JSON 对象，LF 前最多 65,536 字节，严格限定三个字符串字段。核准的规范公网 IPv4 地址为 `ip`，独立核对的叶证书 DER SHA-256 小写 64 位十六进制摘要为 `pin`，独立核准且换行经 JSON 转义的 CA 证书为 `ca_pem`。下一行是 ASCII 凭据，LF 前 1–512 字节，写完立即关闭写端。拒绝 CRLF、额外内容、命名管道和普通文件。限制写端寿命并考虑容量，避免同步写入过多数据阻塞启动。
4. 持久化准入后，子进程先核验信任链、主机名 `llmapi.paratera.com` 和叶证书摘要，再读取凭据行。租约由子进程创建并绑定调用者，限 25 秒内供应一次。该限制不涵盖准入前留在管道中的字节，不轮换上游密钥，也不保证内存擦除。供应寿命由受信来源另行控制。仅允许使用 `Qwen3.7-Plus` 对固定公开样本 `show memory` 分类，最多输出 32 个令牌。失败时保留已消耗的记录，不重试。

## Reproduce / 复验

On an unprivileged Linux lab with OpenSSL and writable private temporary space in `/dev/shm`, run the following from the repository root. The test socket connects only to a disposable loopback listener, uses synthetic values and verifies that the credential remains unread on chain, name or pin failure.

在具备 OpenSSL 和可写私有临时空间 `/dev/shm` 的 Linux 台架，以普通用户在仓库根目录运行以下命令。测试套接字只连接一次性回环监听器，使用合成样本，并核验信任链、主机名或摘要错误时凭据仍未被读取。

```bash
python3 -B -W error -m unittest -v distribution.unified.test_native_transport
```
