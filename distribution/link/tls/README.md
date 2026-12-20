# Full ↔ Edge · TLS 1.3

## 中文

[来宾程序](../guest/init.c)用 [tls.h](tls.h) 在已连接的 Linux 流套接字上双向认证。Full 是客户端，Edge 是服务端。两端仅信任[身份工具](../identity/README.md)导出的直接签发 CA。握手检查证书链、来宾时钟下的有效期、唯一 DNS SAN、唯一扩展密钥用途及对端叶证书 DER 的 SHA-256 指纹。禁用系统信任库回退和会话复用。

| 持证端 / Holder | DNS SAN | EKU |
| --- | --- | --- |
| Full | `full.paos.invalid` | `clientAuth` |
| Edge | `edge.paos.invalid` | `serverAuth` |

- 身份目录权限为 0700 或 0500。目录内的 `ca.pem`、`cert.pem`、`key.pem`、`peer.sha256` 必须为单链接普通文件，权限为 0600 或 0400。目录及文件均归运行进程的有效用户所有。指纹为 64 位小写十六进制加 LF。轮换后须重新导出、部署并重连，旧镜像和已有连接不会自动撤销。
- 调用方独占套接字，忽略 SIGPIPE，设置非零收发超时（建议 30 秒）。握手取两者较小值，每帧有独立的单调时钟截止时间。Full 须收到 Edge 加密的 `READY 1` 后再发请求，确保 Edge 已接受客户端。握手失败时，`channel_peer_rejected()` 只报告本线程此次本地证书验证是否拒绝了对端。
- 每行含 1 至 128 个可打印 ASCII 字节。通道处理 LF，接收缓冲区预留一个 NUL 字节。收发失败后只可关闭通道。调用方始终负责关闭文件描述符。传输层认证不授权具体的设备操作。
- 在 Linux 仓库根目录使用下方命令验证。依赖 Python 3、C11 编译器、OpenSSL 3 命令行与开发库。来宾可用 `-lssl -lcrypto -ldl -pthread` 链接。测试使用临时身份和本机套接字，覆盖双向传输、轮换、角色、证书链、指纹、超时、文件权限和异常帧。实机网络与时钟仍需独立验证。

```sh
python3 -B -m unittest -v distribution.link.tls.test_tls
```

## English

The [guest](../guest/init.c) uses [tls.h](tls.h) to authenticate both ends of a connected Linux stream socket. Full is the client and Edge the server. Only the direct issuing CA exported by the [identity tool](../identity/README.md) is trusted. Each handshake checks the chain, validity against the guest clock, the sole DNS SAN and EKU in the table above, and the SHA-256 pin of the peer's DER leaf certificate. System trust fallback and session reuse are disabled.

- The identity directory requires mode 0700 or 0500. Its `ca.pem`, `cert.pem`, `key.pem` and `peer.sha256` must be single-link regular files with mode 0600 or 0400. The effective user must own the directory and files. The pin is 64 lowercase hex digits followed by LF. After rotation, export again, redeploy and reconnect. Older images and established channels do not receive live revocation.
- The caller exclusively owns the socket, ignores SIGPIPE and sets nonzero send and receive timeouts (30 seconds recommended). The handshake uses the shorter timeout. Each line has its own monotonic deadline. Full waits for encrypted `READY 1` before issuing requests so Edge has accepted the client. On handshake failure, `channel_peer_rejected()` reports local peer certificate verification rejection for the current thread's last attempt.
- Each line contains 1 to 128 printable ASCII bytes. The channel handles LF. Allow one extra byte for NUL on receive. Close the channel after any send or receive failure. The caller always closes the descriptor. Device operations require separate authorization.
- Run the command above from the Linux repository root with Python 3, a C11 compiler, OpenSSL 3 CLI and development libraries. Guests can link with `-lssl -lcrypto -ldl -pthread`. The suite uses ephemeral identities and local sockets to exercise bidirectional transfer, rotation, roles, chains, pins, deadlines, permissions and malformed frames. Physical networking and clock behavior require separate validation.
