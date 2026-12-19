# Lab gateway authentication / 实验网关认证

[Architecture §12](../../spec/en/PAOS-Architecture-v0.5-en.md#s12) · [架构第 12 章](../../spec/zh/PAOS-Architecture-v0.5-zh.md#s12) · REQ-022/023 · [Batch 43 / 第 43 批](https://github.com/JayM0826/PAOS/issues/224)

The host relay connects five gateways inside one trusted process. The controller is the TLS client. Each of `edge`, `server-a`, `server-b` and `micro` has its own TLS server identity. Python [SSLObject and MemoryBIO](https://docs.python.org/3/library/ssl.html#memory-bio-support) pass records in memory. There is no network listener. The host can see every frame and controls both endpoints. The serial links, guests, users and devices have no authenticated identity from this test.

宿主中继在同一个受信进程中连接五个网关。控制器作为 TLS 客户端，`edge`、`server-a`、`server-b` 和 `micro` 各有独立的 TLS 服务端身份。Python 通过内存传输 TLS 记录，不监听网络。宿主可以查看每一帧并控制两端。这项测试不证明串口、来宾、用户或设备身份。

## Exercise / 演示

Use a trusted OpenSSL CLI on the absolute search path and Python with TLS 1.3. Run from the repository root without elevated privileges. No certificate installation or persistent state is required.

使用支持 TLS 1.3 的 Python，确保 PATH 中通过绝对目录可找到受信的 OpenSSL 命令。在仓库根目录以普通用户运行，无需安装证书或持久保存状态。

```sh
python3 -B -m unittest -v distribution.mesh.test_secure
```

```python
from distribution.mesh.secure import LinkError, Links

with Links() as links:
    assert links.exchange("edge", "READ 1") == "READ 1"
    assert links.exchange("edge", "SAMPLE 1 100 20", reverse=True) == "SAMPLE 1 100 20"
    links.revoke("edge")
    try:
        links.exchange("edge", "READ 1")
    except LinkError:
        print("revoked / 已撤销")
    else:
        raise AssertionError("unexpected delivery / 意外交付")
```

These example lines are synthetic. Each `exchange` transfers one line of 1–127 printable ASCII bytes, with a single LF added and removed internally. Both endpoints must complete a fresh TLS 1.3 handshake and verify the expected identity before any application write. Setting `reverse=True` changes only the direction of the frame. Missing trust, a swapped endpoint, a wrong pin, malformed input or an incomplete or extra record fails the exchange. No plaintext fallback or automatic retry occurs.

示例行使用合成数据。每次 `exchange` 传送一行 1 至 127 字节的可打印 ASCII，内部添加并移除一个换行符。双方必须重新完成 TLS 1.3 握手并核对预期身份，之后才能写入应用数据。`reverse=True` 只改变帧的方向。缺少信任根、调换端点、证书不匹配、输入畸形、记录不完整或多余时均拒绝交付，不回退明文，也不自动重试。

## Trust and lifetime / 信任和生命周期

- Each `Links` context issues a disposable CA and five one-day certificates with distinct keys. Only this CA is loaded. Client and server [extended key usages](https://docs.openssl.org/3.0/man5/x509v3_config/#extended-key-usage) are separate. Each end checks the single expected DNS subject alternative name and exact DER certificate against the local provisioning record. Text in a frame cannot select or authenticate the sender.
- 每个 `Links` 上下文创建一次性 CA 和五份有效期一天、密钥各异的证书，仅信任本次 CA。证书用途区分客户端和服务端。双方都按本地签发记录核对唯一预期 DNS 使用者备用名称和完整的 DER 证书。帧中的文本不能选择或认证发送方。
- Generation uses an isolated temporary directory (mode 0700 on Linux). Setup removes the directory before enabling the links, including cleanup on ordinary errors. No key enters the report. Exit releases the contexts. An abrupt process or host failure can interrupt cleanup. This exercise provides no secure erasure guarantee.
- 签发在独立临时目录中完成（Linux 权限 0700）。链路可用前已移除目录，常规异常也会触发清理。报告不包含密钥，退出后释放上下文。进程或宿主突然中断可能妨碍清理，本实验不保证安全擦除。
- `revoke(peer)` removes that gateway for the rest of the context in both directions. `require(peer)` checks enrollment again immediately before serial dispatch. It cannot undo an earlier delivery. The caller still enforces message order, task grants, replay protection and deadlines. A separate run uses new credentials. Network enrollment, persistent revocation, the full wire contract and physical devices remain outside this test.
- `revoke(peer)` 在本次上下文剩余时间内双向停用该网关。串口下发前通过 `require(peer)` 再次核验登记状态，无法追回已交付数据。消息顺序、任务授权、防重放和期限仍由调用方执行。下次独立运行使用新凭据。本测试不覆盖网络入网、持久撤销、完整线上契约或实机。
