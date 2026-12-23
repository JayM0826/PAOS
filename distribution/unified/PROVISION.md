# 双端状态卷离线配发 / Offline paired state volumes

## 中文

[启动器](run.py)在独占运行目录后调用 [provision.py](provision.py)。使用普通 Linux 账号、Python 3.11+、Pillow（复用已有检查模块时需要）、OpenSSL 3、e2fsprogs、util-linux、可用的 `/proc/self/fd` 和 `/dev/shm`。运行目录需位于仓库外的私有 Linux 文件系统，允许文件锁与目录同步。使用可信主机和准确时钟。以下操作均无需挂载、设备路径、网络或 `fw_cfg`。

1. `create(root)` 要求绝对规范路径、当前用户拥有的 0700 父目录及尚不存在的目标。新建 0700 目录，在匿名文件上格式化并设置属主，持久化两个 0600、各 32 MiB 的 ext4 普通文件 `desktop.img` 和 `edge.img`。成功后返回按角色区分的 SHA-256 字典。中断时保留现场，禁止覆盖、从残留镜像重算可信摘要或自动重新配发。
2. `validate(root, pins)` 仅只读检查从未启动的双卷。`open_pair(root, pins, fresh=True)` 供首次启动，已提交的后续启动使用默认 `fresh=False`。上下文管理器独占目录和卷，按角色返回可写文件描述符。先核对宿主属主、类型、权限、单链接、大小与摘要，再对密封副本执行只读文件系统、布局及凭据检查，交付前复核原文件。双端退出前不得释放锁。
3. 来宾直接写卷。外层启动器负责保护摘要与构建标识，在启动前持久化待定标记，待双端正常退出、卷同步且[离线审计](audit.py)通过后更新检查点。结果不明时保留原卷并停止派发。`enrollment(fd, role)` 为审计读取已核验的密封副本，返回域摘要和登记摘要。配发层不判定任务账本是否一致。

卷内首次启动标记为 `/PAOS-ASSIST-60`。根用户独占的 `/enroll` 为 0700，内含五个 0600 文件。分别为带换行的 `role`、`ca.crt`、`peer.crt`、`peer.key` 与 `pins.json`。`/users` 初始为空，属主和属组均为 1101，权限 0700。再启动时检查 `/PAOS-RESIDENT-90`、`/.resident-role`、`/session` 及用户目录。仅 Desktop 有 `/users/reports.json`。

沿用 [fabric](../fabric/enroll.py) 的一天期实验凭据，在私有内存目录中配发。每卷只持久化本端私钥，Desktop 另保留既有协议的 Server 公共指纹。核验密钥与证书匹配、双向用途、角色主机名、证书链和互指的对端指纹。卷含明文密钥，禁止上传或记录内容。

### 启动期限

[启动器](run.py)在运行目录持锁时创建一个 `LaunchWindow(mode)`，通过 `window=` 传给首次配发的 `create` 和每次启动的 `open_pair`。`create` 将它传给 `validate`。独立调用这些接口时，省略该参数按 `once` 核验。保留 OpenSSL 的 8 小时检查，再从已核验的密封快照读取 UTC 起止时间，要求两卷的 CA 摘要和期限一致。共同 CA、Desktop 与 Edge 证书必须都已生效，最早到期时间须严格晚于[启动预算](LIFETIME.md)终点。

- `once`、`smoke` 和 `reconnect` 须剩余 **超过 28,800 秒**。
- `endurance` 只允许全新配发，须剩余 **超过 29,880 秒**，含 120 秒启动、28,800 秒任务跨度、900 秒采集余量和 60 秒关机。

宿主 UTC 采样不得早于本次已有采样或两卷最近写入时间。持双卷锁时，在创建启动目录前、同步 `pending` 后即将启动来宾时分别复核。任一失败即停，保留已有目录、卷和标记，按[中断处理](FAULTS.md)进行[只读诊断](RECONCILE.md)。离线审计仍检查现有证书，不要求覆盖下一次启动。这里不续签、轮换或自动补发凭据，无法防御恶意宿主或整组回滚。文件测试不证明断电恢复或实机启动。

## English

The [launcher](run.py) acquires its exclusive run lock before using [provision.py](provision.py). Use an ordinary Linux account, Python 3.11+, Pillow (required by the shared inspection imports), OpenSSL 3, e2fsprogs, util-linux, accessible `/proc/self/fd` and `/dev/shm`, and a trusted host clock. Keep the run directory outside repositories on a private Linux filesystem supporting advisory locks and directory sync. Provisioning needs no mounts, device paths, network or `fw_cfg`.

1. `create(root)` requires a new canonical absolute path under a caller-owned 0700 parent. It creates a 0700 directory, formats anonymous files and assigns guest ownership before saving two 0600 regular ext4 images, `desktop.img` and `edge.img`, each 32 MiB. It returns a role-indexed SHA-256 dictionary. Preserve interrupted output. Never overwrite it, derive trusted pins from leftovers or automatically reissue.
2. `validate(root, pins)` checks unused seeds read-only. Use `open_pair(root, pins, fresh=True)` for the first boot and default `fresh=False` for subsequent committed boots. The context manager locks the directory and both volumes exclusively and yields writable descriptors by role. It checks host ownership, type, permissions, single links, sizes and pins, inspects sealed snapshots read-only for filesystem consistency, layout and credentials, then checks the originals again. Keep the locks until both guests exit.
3. Guests write directly. The launcher protects pins and build identity, persists a pending marker before launch and updates its checkpoint after clean guest exits, sync and [offline audit](audit.py). Preserve both images and stop dispatch on ambiguity. For audit, `enrollment(fd, role)` returns domain and enrollment digests from a verified sealed snapshot. The auditor checks task ledger agreement.

The first-boot marker is `/PAOS-ASSIST-60`. Root-only `/enroll` (0700) contains five 0600 files, a newline-terminated `role`, `ca.crt`, `peer.crt`, `peer.key` and `pins.json`. Initially empty `/users` has UID and GID 1101 and mode 0700. Resumption checks `/PAOS-RESIDENT-90`, `/.resident-role`, `/session` and user storage. Only Desktop has `/users/reports.json`.

The existing [fabric issuer](../fabric/enroll.py) creates one-day lab credentials in private memory-backed staging. Each image retains only its own private key. Desktop keeps the protocol's public Server pin. Checks include certificate and key pairing, both TLS purposes, role hostname, certification chain and reciprocal peer pins. Images contain plaintext secrets. Never upload or log them.

### Launch lifetime

Under the run lock the [launcher](run.py) creates one `LaunchWindow(mode)` and passes it via `window=` to `create` on first use and `open_pair` on every launch. The initial `create` passes it to `validate`. Standalone calls without this argument use `once`. The host keeps the eight-hour OpenSSL check and reads UTC intervals from the verified sealed snapshots. Both CA digests and intervals must agree. The shared CA and both Desktop and Edge certificates must already be valid. The earliest expiry must be strictly later than the [budget deadline](LIFETIME.md).

- `once`, `smoke` and `reconnect` require **more than 28,800 seconds** remaining.
- `endurance` requires fresh provisioning and **more than 29,880 seconds** remaining, including 120 seconds for startup, 28,800 for scheduled work, 900 for collector margin and 60 for shutdown.

Host UTC samples must never precede earlier samples in this run or the latest write to either image. With both volumes locked, recheck before creating the launch directory and again after syncing `pending`, immediately before boot. On failure stop, preserve all existing directories, volumes and markers, and follow [interruption handling](FAULTS.md) for [read-only diagnosis](RECONCILE.md). Offline audit still checks current credentials without requiring coverage for another launch. The launcher never renews, rotates or automatically reissues credentials. A hostile host and whole-set rollback remain outside its protection. File tests establish no physical boot or power-loss result.

## 测试 / Tests

```sh
python3 -B -W error -m unittest -v distribution.unified.test_lifetime distribution.unified.test_provision
```
