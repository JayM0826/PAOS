# Full · v0.8 Alpha · Virtual lab / 虚拟台架

[Architecture / 架构](../../spec/adr/ADR-052-guest-boundaries.md) · [Plan / 计划](../../management/PLAN-171-200.md) · [Evidence / 实测](../../PROGRESS.md)

Use an ordinary user in the prepared Debian Linux lab. Review the image digest independently. Run from the matching source directory. Supply an absolute path to the Full USB image and its trusted SHA-256. Use a fresh private directory outside your checkout. The tests do not write physical media.

使用已配置的 Debian Linux 台架普通用户。在对应源码目录中，传入 Full USB 镜像的绝对路径和独立核对的 SHA-256。使用仓库之外的新私有目录。测试不写实体介质。

```bash
set -eu
umask 077
lab=$(mktemp -d "$HOME/alpha.XXXXXXXX")
echo "$lab"
python3 -B -m distribution.standalone.alpha_lab "$image" "$lab/status" --sha256 "$sha"
python3 -B -m distribution.standalone.beta_probe "$image" "$lab/files" --sha256 "$sha"
```

1. The first boot uses a disposable TLS server and synthetic token. Look for successful exit and a DONE result with action system. The VM report alone does not prove relay completion. The guest checks only whether temporary /state has at least 8 MiB free. No document volume, public route or live credential is available. Host callbacks must be trusted and enforce deadlines. Cancellation cannot interrupt arbitrary Python code.
2. The next two boots save and reopen a synthetic document on a separate virtual disk. Inspect files/open/003-desk.png. Expect 8 characters, 2 words, 1 line and 2 digits. The child is trusted to calculate counts. The parent checks framing and ranges. Same UID, no third-party sandbox.
3. Preserve failures and incomplete directories. Never replay a live attempt. A private operator can separately approve a single fixed endpoint, model, certificate pin and sample. The guest handles TLS, HTTP, model validation and local execution. The host supplies a private control channel and relays encrypted traffic. The local credential channel is plaintext inside the trusted lab. Never expose it to a LAN. Neither the live launcher nor credentials ship in this kit.

1. 第一次启动使用临时 TLS 替身和合成令牌。核对退出成功及 DONE、system 回执。单独的 VM 报告不能证明中继完成。来宾只判断临时 /state 是否至少有 8 MiB 可用。无文档盘、公网路由或真实凭据。受信宿主回调必须自行限时，取消操作无法中断任意 Python 代码。
2. 后两次启动在另一块虚拟盘保存、重开合成文档。查看 files/open/003-desk.png，应显示 8 字符、2 词、1 行、2 数字。子进程负责计算，父进程核对格式与范围。共享 UID，未隔离第三方代码。
3. 保留失败现场与未决目录，禁止重放真实调用。另行授权的私有台架限单一目的地、模型、证书指纹与样本。来宾负责 TLS、HTTP、模型校验及本地执行，宿主提供私有控制通道并转发密文。控制通道在可信台架内明文传递凭据，禁止暴露到局域网。交付包不含真实启动器或凭据。
