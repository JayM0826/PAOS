# PAOS Assistant · UEFI lab image / UEFI 实验镜像

Use an ordinary account in the trusted Debian 13 x86_64 [PC build environment](../pc/Dockerfile). Use Python 3.13, one matching kernel and module tree, a private Linux filesystem and the reviewed headless CLI. The builder inspects the executable with `ldd`. Run offline from the repository root.

使用可信的 Debian 13 x86_64 [PC 构建环境](../pc/Dockerfile)，准备 Python 3.13、唯一的内核及对应模块、私有 Linux 文件系统和已审核的无屏命令行程序。构建器用 `ldd` 检查可执行文件。请以普通账户在仓库根目录离线运行。

```bash
set -eu
out=$(mktemp -d /tmp/paos-assistant.XXXXXXXX)
bash distribution/pc/build.sh --self-test
python3 -B -m unittest distribution.assistant.test_image distribution.fabric.test_image
bash distribution/assistant/image.sh "$out" /inputs/paos
(cd "$out" && sha256sum -c image.sha256)
```

[Build option](../pc/build.sh) `--assistant` produces a 192 MiB read-only USB candidate. Use the same `paos-live-x86_64.img` with the [private runner](RUN.md) for Desktop, Server, Edge and the recovery boot. Build the [Micro firmware](../indicator/README.md) separately. Omit the option for the original offline PC image. The volatile Fabric lab retains `--fabric`.

[构建选项](../pc/build.sh) `--assistant` 生成 192 MiB 只读 U 盘候选镜像。[隔离运行器](RUN.md)让桌面、服务、边缘和恢复启动共用同一份 `paos-live-x86_64.img`。[Micro 固件](../indicator/README.md)独立构建。默认构建仍是离线 PC 镜像，原有的内存实验仍用 `--fabric`。

## Guest boundary / 来宾边界

The [packer](../fabric/image_pack.py) installs an explicit list of guest modules, SQLite, OpenSSL, the routing helper and panel assets. The image carries no enrollment. The [initial process](init.sh) checks the role and receives bounded temporary enrollment through QEMU configuration files. It seals that interface and runs the service once as UID/GID 1101 with no supplementary groups, no capability bounding set and no privilege gain. The keyboard, panel and services share the same guest account. This lab assumes a trusted hypervisor.

[打包器](../fabric/image_pack.py)按清单安装来宾模块、SQLite、OpenSSL、路由工具和画面资源。镜像不含登记材料。[初始进程](init.sh)核对角色，从 QEMU 配置文件获取有长度限制的临时登记材料，封闭配置入口，再以 UID/GID 1101 启动一次服务。附加组与能力边界集均清空，禁止获取新特权。键盘、面板与服务共用一个来宾账号，实验依赖可信虚拟机管理器。

| Boot / 启动 | Network / 网络 | Granted devices and storage / 授予的设备与存储 |
|---|---|---|
| Desktop | 10.77.0.11/24 | Framebuffer, one USB input, private session / 帧缓冲、单个 USB 输入、私有会话目录 |
| Server | 10.77.0.12/24 | RAM only / 仅内存 |
| Edge | 10.77.0.13/24 | Dedicated Micro port / 专用 Micro 端口 |
| Resume | No NIC, loopback down / 无网卡且回环关闭 | Framebuffer, previous session / 帧缓冲、原会话目录 |

The [Core adapter](CORE.md) calls the same headless `/bin/paos` in all three guests. Desktop and Server exercise Full roles. Server and Edge each use a private, volatile `/state/core/peer.db`. Edge rechecks authorization before a UART write. Micro runs its own [C firmware](../indicator/session.h). See the [profile check](../corelab/PROFILES.md) for the exact scope.

三台来宾的 [Core 适配器](CORE.md)均调用无界面的 `/bin/paos`。桌面和服务器承担 Full 角色。服务器与 Edge 各使用私有易失库 `/state/core/peer.db`。Edge 在写串口前复核授权。Micro 独立运行 [C 固件](../indicator/session.h)。具体验证范围见[运行规格比对](../corelab/PROFILES.md)。

No default gateway. Inference uses a loopback HTTPS fixture with temporary material in private memory. Desktop alone accepts the optional `cut=1` test marker. Resume receives only the original public CA and its role. It has no peer credentials.

不设置默认网关。推理使用回环 HTTPS 测试服务，临时材料保存在私有内存中。仅桌面可接收可选的 `cut=1` 断电测试标志。恢复启动仅需原有公开 CA 和角色，不接收对端凭据。

## Session disk / 会话盘

The runner formats a new anonymous 32 MiB RAM file. PID 1 never formats storage. It checks a single virtio disk at `/dev/vda`, serial `paos-assist-60`, size, writable status, ext4 type and label `PAOSSTATE`. A read-only mount with journal replay disabled checks the root and exact `PAOS-ASSIST-60` marker before a writable mount can replay the journal. Desktop requires a fresh root. Desktop stores the task and budget together in `core.db` under `/persist/session` (1101:1101, mode 0700). The [older two-file store](STATE.md) is excluded.

运行器为新建的匿名 32 MiB 内存文件创建文件系统。初始进程不格式化设备，只检查唯一的 virtio 盘 `/dev/vda`、序列号 `paos-assist-60`、容量、可写状态、ext4 类型及卷标 `PAOSSTATE`。先禁用日志回放并只读挂载，核对根目录和 `PAOS-ASSIST-60` 标记，再允许可写挂载与日志恢复。桌面要求全新目录，任务和预算共存于私有目录 `/persist/session`（1101:1101，权限 0700）下的 `core.db`。镜像不包含[旧双文件存储](STATE.md)。

On resume, ext4 recovery can write metadata. PID 1 then remounts the session disk read-only and checks the kernel's mount flags before starting the reader. The volume survives a guest power cut within one run. Closing the runner loses the volume. The lab identifiers guard against selecting the wrong test disk. Physical boot, media integrity, rollback protection and long-term identity remain unverified.

恢复启动时，ext4 日志回放可能写入元数据。随后初始进程将会话盘重新挂载为只读，核对内核挂载标志后才启动读取程序。状态只跨同一轮实验中的来宾断电，运行器退出后内存盘消失。实验标识用于防止选错测试盘。实机启动、介质完整性、防回滚和长期身份均未验收。
