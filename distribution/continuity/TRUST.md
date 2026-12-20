# Batch 67 · Local certificate proof / 第 67 批 · 本地证书验证

[Core boundary / Core 边界](../../spec/adr/ADR-037-general-core.md) · [Guest TLS / 来宾 TLS](../fabric/trust.py) · REQ-001, REQ-026 · CTS-001 partial / 局部证据，正式状态 `not_run`

A trusted Linux operator can repeat a proof after restarting Python and pass the newly observed certificate fingerprint to Core. The operator controls both ends. This tests key possession inside one process. It cannot establish a person's presence, physical device identity, remote attestation or consent.

受信 Linux 操作者可在重启 Python 后重新验证，将本次观察到的证书指纹交给 Core。操作者控制两端。本实验在进程内验证密钥持有情况，无法证明真人在场、实机身份、远程可信状态或用户同意。

## Reproduce / 复现

Use Python 3.11+ with TLS 1.3 and OpenSSL 3 at `/usr/bin/openssl` in an isolated Linux lab. From the repository root, run the following tests in a new network namespace. The tests use temporary private directories.

在隔离 Linux 实验环境中使用支持 TLS 1.3 的 Python 3.11 及以上版本和位于 `/usr/bin/openssl` 的 OpenSSL 3。以下命令从仓库根目录启动独立网络命名空间，测试使用私有临时目录。

```sh
unshare -Urn -- python3 -B -m unittest -v distribution.continuity.test_trust
```

Expect four distinct leaf fingerprints that match across fresh processes. Reject a missing client certificate, a swapped client under the same issuer, a foreign client or server, an insecure file, an incomplete handshake and a TLS 1.2 downgrade. A failed issuance must leave no published credentials.

四个叶证书的指纹应各不相同，重启进程后各自保持一致。缺失客户端证书、替换成同一签发者下的另一客户端、混入外域客户端或服务端、文件权限不安全、握手未完成和降级至 TLS 1.2 均须拒绝。签发失败不得发布凭据。

## Operator contract / 操作约定

1. Call `provision(root)` once per test domain. Supply a new or empty private directory under a trusted parent. The operator must control the path and prevent concurrent changes. OpenSSL creates a one-day issuer, a bridge server and four clients with separate keys. Only the public CA certificate and the five leaf pairs remain under `root/pki`. Directories use 0700 and files use 0600. Keep them outside the repository, logs, images and Core backups.
2. Call `prove(root, name)` for each fresh proof. The four fixture names are `user`, `user2`, `device` and `device2`. The second certificate of each kind lets the operator exercise rotation. Each call opens an unnamed Unix socket pair, requires both TLS 1.3 handshakes to finish, checks the local issuer and exact DNS subject alternative names, and returns the lowercase SHA-256 hex digest of the client leaf DER seen by the server. No DNS lookup, listener, session reuse or application traffic is needed.
3. Only the trusted operator maps a fixture to a Core principal. Check the observed fingerprint against the current binding, epoch and status in Core before granting access. An old certificate may still pass TLS after rotation. Core must reject the stale binding. A selector or a supplied digest alone authenticates nobody. On `RuntimeError`, stop without using a cached result. To retire this lab, remove the disposable credentials after testing and retire the associated test identities in Core. No guest enrollment or network protocol changes are required.

1. 每个测试域调用一次 `provision(root)`，在可信父目录下提供新目录或空的私有目录。操作者应控制整个路径并防止并发修改。OpenSSL 签发有效期一天的 CA 证书、桥接服务端证书及四张客户端证书，各有独立密钥。`root/pki` 下仅保留 CA 公共证书和五组叶证书与私钥。目录权限 0700，文件权限 0600。凭据不得进入仓库、日志、镜像或 Core 备份。
2. 每次验证均调用 `prove(root, name)`。测试名称限定为 `user`、`user2`、`device`、`device2`，每类的第二张证书供轮换实验使用。每次调用新建一对匿名 Unix 套接字，要求 TLS 1.3 双端握手完成，核验本域签发者与精确的 DNS 主题备用名称，返回服务端观察到的客户端叶证书 DER 的 SHA-256 小写十六进制摘要。无须 DNS 查询、监听、会话复用或应用层通信。
3. 仅由受信操作者将测试凭据映射至 Core 主体。授权前须在 Core 核验本次观察到的指纹、当前绑定代次与状态。轮换后的旧证书仍可能通过 TLS，Core 必须拒绝过期绑定。名称或外部提供的摘要均不能单独认证身份。遇到 `RuntimeError` 立即停止，禁止使用缓存结果。退出本实验时，在测试后移除临时凭据并在 Core 退役相关测试身份。无须变更来宾登记方式或网络协议。
