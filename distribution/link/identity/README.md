# Full and Edge lab credentials / Full 与 Edge 实验身份

An offline Linux operator creates an isolated CA and two leaf certificates with OpenSSL 3. Full connects as the client (`full.paos.invalid`, clientAuth). Edge listens as the server (`edge.paos.invalid`, serverAuth). Both use P-256, digital signatures and an exact DNS subject alternative name. The CA expires after 365 days and leaves after 30 days. Certificate checks use the local clock. The Micro UART is outside this trust domain.

Linux 操作者离线使用 OpenSSL 3 创建隔离 CA 和两张叶证书。Full 作为客户端（`full.paos.invalid`、clientAuth），Edge 作为服务端（`edge.paos.invalid`、serverAuth）。两端使用 P-256 签名和明确的 DNS 使用者备用名称。CA 有效期 365 天，叶证书有效期 30 天。证书验证依赖本地时钟。Micro 串口不在该信任域内。

## Lifecycle / 生命周期

Use a trusted, unprivileged Linux account, Python 3.11+ and `/usr/bin/openssl` 3.x. Run from the repository root in a private lab. This example demonstrates a reopen, replacement and terminal denial. All files disappear when the temporary directory closes. For a multi-session test keep the same private store outside the checkout.

在私有实验环境中用可信 Linux 普通账户、Python 3.11 以上版本和 `/usr/bin/openssl` 3.x，从仓库根目录运行。示例演示重开、替换及终止授权。临时目录关闭后清除示例文件。跨会话测试须在仓库外保留同一个私有库。

```sh
python3 -B - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
from distribution.link import identity

with TemporaryDirectory() as tmp:
    lab = Path(tmp)
    root = lab / "identities"
    identity.create(root)
    initial = identity.reopen(root)
    identity.rotate(root, "edge")
    current = identity.reopen(root)
    assert current["full"] == initial["full"]
    assert current["edge"] != initial["edge"]
    for role in ("full", "edge"):
        identity.export(root, role, lab / role)
    identity.revoke(root, "edge")
    try:
        identity.reopen(root)
    except identity.RevokedError:
        print("Pair blocked / 双端已阻断")
    else:
        raise SystemExit("Unexpected reopen / 意外重开")
PY
python3 -B -m unittest -v distribution.link.identity.test_identity
```

| API | Behavior / 行为 |
|---|---|
| `create(root)` | Publish one new store. Never replace an existing path. / 只发布全新身份库，不覆盖旧路径。 |
| `reopen(root)` | Verify anchor, state, certificate validity and key pairs before returning public DER certificate fingerprints. Never repair or re-enroll on failure. / 核对锚点、状态、证书有效性和密钥匹配，再返回证书 DER 的公共摘要。失败不修复、不自动重新登记。 |
| `rotate(root, role)` | Replace only the selected key and leaf. Re-export **both** roles to fresh private directories and retire the previous deployments. / 只替换指定端的私钥和叶证书。向全新私有目录重新导出**双方**，退役旧部署。 |
| `export(root, role, dest)` | Create only `ca.pem`, `cert.pem`, `key.pem` and `peer.sha256`. The pin is lowercase SHA-256 hex over the other leaf's DER bytes followed by LF. The CA key stays in the store. / 仅生成 CA 证书、本端证书与私钥、对端摘要四份文件。摘要为对端叶证书 DER 的 SHA-256 小写十六进制文本，末尾加 LF。CA 私钥不导出。 |
| `revoke(root, role)` | Block further opens, exports and rotations for the whole pair. Recovery requires explicit new enrollment. / 撤销任一端后，整个身份对不能继续重开、导出或轮换。恢复需显式重新登记。 |

## Operator limits / 操作边界

- Use owner-only directories (0700) for the root, destinations and their immediate parents. Both the store and exports need fresh, distinct paths without symlinks or parent traversal. Keep other writers out. Regular files require one link and mode 0600. A nonblocking directory lock serializes access. Identity updates use one file replacement plus directory synchronization. Never nest stores or exports. Keep their file names reserved within the parent directory. A validated revocation raises `RevokedError`. A failed directory sync or cleanup after rename raises `PublicationUncertainError` and the new state can be visible. Other denials use `RuntimeError`. Stop deployment and inspect the store before retrying.
- 身份库、导出目录和各自的直接父目录须由当前用户独占（0700）。库和导出目录须使用不同的新路径，禁止符号链接和上级跳转。排除其他写入者。普通文件只允许一个硬链接，权限 0600。用非阻塞目录锁串行化访问，身份更新采用单文件替换并同步目录。身份库和导出目录禁止相互嵌套，内部文件名在直接父目录中也保留。核验确认撤销时抛出 `RevokedError`。重命名后若同步或清理失败则抛出 `PublicationUncertainError`，新状态仍可能已可见。其他拒绝报告 `RuntimeError`。操作失败须先停止部署、核对状态再重试。
- Treat the whole directory and every exported image as secret. Storage is plaintext. The checksum detects accidental damage only. The operator controls the trust anchor, state and clock. Anyone controlling the account can replace or roll back those files. Never publish, log or upload them. Hardware key protection and rollback resistance remain open.
- 整个目录和每份导出镜像都含敏感凭据。文件明文存储，校验和只能发现意外损坏。信任锚、状态和时钟均由操作者控制。能控制该账户的人能替换或回滚文件。禁止发布、记录或上传这些材料。硬件密钥保护和防回滚仍待实现。
- The tests perform a real local TLS 1.3 handshake with strict certificate checks and compare both pins. Old and new peers fail to pair after rotation. Existing old pairs can still talk to each other. Revocation blocks local provisioning and does not push a revocation list to a running guest. Stop and retire all prior images and sessions independently. A verified transport alone grants no task permission. Formal CTS remain unrun.
- 测试在本地执行真实的 TLS 1.3 双向握手，严格核验证书和双方摘要。轮换后新旧端无法配对，但两台旧端仍可能互通。撤销在本机阻断配发，不向正在运行的来宾推送吊销列表。旧镜像与会话须另行停止并退役。传输通过认证不能授予任务权限。正式 CTS 仍未运行。
