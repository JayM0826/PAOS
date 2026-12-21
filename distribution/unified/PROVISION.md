# 双端状态卷离线配发 / Offline paired state volumes

## 中文

[启动器](run.py)在独占运行目录后调用 [provision.py](provision.py)。使用普通 Linux 账号、Python 3.11+、Pillow（复用已有检查模块时需要）、OpenSSL 3、e2fsprogs、util-linux、可用的 `/proc/self/fd` 和 `/dev/shm`。运行目录需位于仓库外的私有 Linux 文件系统，允许文件锁与目录同步。使用可信主机和准确时钟。以下操作均无需挂载、设备路径、网络或 `fw_cfg`。

1. `create(root)` 要求绝对规范路径、当前用户拥有的 0700 父目录及尚不存在的目标。新建 0700 目录，在匿名文件上格式化并设置属主，持久化两个 0600、各 32 MiB 的 ext4 普通文件 `desktop.img` 和 `edge.img`。成功后返回按角色区分的 SHA-256 字典。中断时保留现场，禁止覆盖、从残留镜像重算可信摘要或自动重新配发。
2. `validate(root, pins)` 仅只读检查从未启动的双卷。`open_pair(root, pins, fresh=True)` 供首次启动，已提交的后续启动使用默认 `fresh=False`。上下文管理器独占目录和卷，按角色返回可写文件描述符。先核对宿主属主、类型、权限、单链接、大小与摘要，再对密封副本执行只读文件系统、布局及凭据检查，交付前复核原文件。双端退出前不得释放锁。
3. 来宾直接写卷。外层启动器负责保护摘要与构建标识，在启动前持久化待定标记，待双端正常退出、卷同步且[离线审计](audit.py)通过后更新检查点。结果不明时保留原卷并停止派发。`enrollment(fd, role)` 为审计读取已核验的密封副本，返回域摘要和登记摘要。配发层不判定任务账本是否一致。

卷内首次启动标记为 `/PAOS-ASSIST-60`。根用户独占的 `/enroll` 为 0700，内含五个 0600 文件。分别为带换行的 `role`、`ca.crt`、`peer.crt`、`peer.key` 与 `pins.json`。`/users` 初始为空，属主和属组均为 1101，权限 0700。再启动时检查 `/PAOS-RESIDENT-90`、`/.resident-role`、`/session` 及用户目录。仅 Desktop 有 `/users/reports.json`。

沿用 [fabric](../fabric/enroll.py) 的一天期实验凭据，在私有内存目录中配发。只持久化本端私钥，Desktop 保留既有协议的 Server 公共指纹。校验双方 CA 一致、对端指纹互指、密钥与证书匹配、双向用途、角色主机名及证书链。每次启动前要求 CA 和本端证书至少还有 8 小时有效期。卷含明文密钥，禁止上传或记录内容。本实验未提供自动续期、抵御恶意宿主或整组回滚的保障。下列测试仅使用普通文件和匿名文件，不证明断电恢复或实机启动。

## English

The [launcher](run.py) acquires its exclusive run lock before using [provision.py](provision.py). Use an ordinary Linux account, Python 3.11+, Pillow (required by the shared inspection imports), OpenSSL 3, e2fsprogs, util-linux, accessible `/proc/self/fd` and `/dev/shm`, and a trusted host clock. Keep the run directory outside repositories on a private Linux filesystem supporting advisory locks and directory sync. Provisioning needs no mounts, device paths, network or `fw_cfg`.

1. `create(root)` requires a new canonical absolute path under a caller-owned 0700 parent. It creates a 0700 directory, formats anonymous files and assigns guest ownership before saving two 0600 regular ext4 images, `desktop.img` and `edge.img`, each 32 MiB. It returns a role-indexed SHA-256 dictionary. Preserve interrupted output. Never overwrite it, derive trusted pins from leftovers or automatically reissue.
2. `validate(root, pins)` checks unused seeds read-only. Use `open_pair(root, pins, fresh=True)` for the first boot and default `fresh=False` for subsequent committed boots. The context manager locks the directory and both volumes exclusively and yields writable descriptors by role. It checks host ownership, type, permissions, single links, sizes and pins, inspects sealed snapshots read-only for filesystem consistency, layout and credentials, then checks the originals again. Keep the locks until both guests exit.
3. Guests write directly. The launcher protects pins and build identity, persists a pending marker before launch and updates its checkpoint after clean guest exits, sync and [offline audit](audit.py). Preserve both images and stop dispatch on ambiguity. For audit, `enrollment(fd, role)` returns domain and enrollment digests from a verified sealed snapshot. The auditor checks task ledger agreement.

The first-boot marker is `/PAOS-ASSIST-60`. Root-only `/enroll` (0700) contains five 0600 files, a newline-terminated `role`, `ca.crt`, `peer.crt`, `peer.key` and `pins.json`. Initially empty `/users` has UID and GID 1101 and mode 0700. Resumption checks `/PAOS-RESIDENT-90`, `/.resident-role`, `/session` and user storage. Only Desktop has `/users/reports.json`.

The existing [fabric issuer](../fabric/enroll.py) creates one-day lab credentials in private memory-backed staging. Each image retains only its own private key. Desktop keeps the protocol's public Server pin. Checks include matching CAs, reciprocal peer pins, certificate and key pairing, both TLS purposes, role hostname and certification chain. Launch requires at least eight hours remaining on CA and leaf certificates. Images contain plaintext secrets. Never upload or log them. Automatic renewal, hostile-host protection and whole-set rollback detection remain open. The tests use regular and anonymous files only. They establish no physical boot or power-loss result.

## 测试 / Tests

```sh
python3 -B -W error -m unittest -v distribution.unified.test_provision
```
