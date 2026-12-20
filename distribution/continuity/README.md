# PAOS · Identity, service isolation and recovery / 身份、服务隔离与恢复

[Plan / 计划](../../management/INTEGRATION-66-70.md) · [Decision / 决策](../../spec/adr/ADR-038-continuity.md) · [Upgrade / 升级](../../docs/CORE-UPGRADE.md) · [Restore an archive / 归档恢复](ARCHIVE.md) · [Guest / 来宾](../assistant/CORE.md)

## Reproduce / 复验

Use a trusted Linux x86-64 machine as a regular user. Run from the source root with cached Cargo dependencies, a C11 compiler, recent Linux headers, OpenSSL, Python 3.13 and SQLite with deserialize support. Use a private Linux filesystem supporting executable temporary files, `O_TMPFILE` and `/proc/self/fd`. The [CI builder](../pc/Dockerfile) runs the checks without external networking or capabilities. If unprivileged namespaces are disabled use a disconnected VM.

使用受信的 Linux x86-64 环境和普通账户，从源码根目录运行。准备离线 Cargo 依赖、C11 编译器、较新 Linux 头文件、OpenSSL、Python 3.13、支持反序列化的 SQLite。选择允许临时程序执行、支持 `O_TMPFILE` 与 `/proc/self/fd` 的 Linux 私有存储。[CI 构建环境](../pc/Dockerfile)中无外部网络和额外系统能力。若无法创建普通用户命名空间，可使用断网虚拟机。

```sh
set -eu
umask 077
lab=$(mktemp -d)
mkdir "$lab/bin"
python3 -B tools/verify_core_headless.py --build "$lab/bin"
chmod 0500 "$lab/bin/paos"
cc -std=c11 -O2 -Wall -Wextra -Werror distribution/continuity/worker.c -o "$lab/bin/worker"
export PAOS_CORE_CLI="$lab/bin/paos"
python3 -B -W error -m unittest discover -s distribution/continuity -t . -v
python3 -B -W error -m distribution.continuity.demo "$PAOS_CORE_CLI" "$lab/bin/worker"
```

## What to check / 如何判断结果

| Stage / 阶段 | Evidence / 观测 |
|---|---|
| [Enroll and rotate / 登记与轮换](../../docs/IDENTITY.md) | A user and a device present separate certificates through [mutual TLS](TRUST.md) on local socket pairs. Reopen the domain, suspend and resume the device, then rotate both certificates. The old grant and old credentials fail. / 用户与设备分别通过本地套接字双向 TLS 提交不同证书。重开域，暂停再恢复设备，轮换双方凭证，旧授权及旧证书均被拒绝。 |
| [Authorize / 授权](SUPERVISOR.md) | The operator submits the observed certificates to Core. The [restricted child](WORKER.md) gets three integers and sends one result, 17. It never receives credentials or the database. / 操作者将实际观察到的证书摘要交给核心。受限子进程只接收三个整数并返回 17，不持有凭证或数据库。 |
| [Interrupt / 中断](../../docs/RESTART.md) | Kill the private CLI process after recording a started reservation. With dispatch stopped, run recovery twice. The first pass interrupts one task, revokes one grant and stops one service. The second does nothing. 40 units stay reserved and 60 are available. A newly authorized task returns 3. / 预留进入已开始状态后终止私有命令进程。停止派发后恢复两次。首次中断一个任务、撤销一份授权、停止一个服务，第二次无变更。40 单位保留、60 可用，新授权的任务返回 3。 |
| [Recover / 恢复](STORAGE.md) | Save before retirement, retire the device in the live database, then recover the older archive. A receipt remains readable. Neither the archived device nor the retired live device can authorize execution. / 先保存归档，再在活动库退役设备，随后恢复较早的归档。历史回执仍可读，归档设备与活动库内已退役设备均不能授权执行。 |

The demo removes its temporary keys and data on exit. The operator controls both TLS endpoints. No external identity provider, hardware-backed key storage, general plugin sandbox, remote model, automatic failover or whole-volume rollback defense is assumed. The persistent APIs work on an operator-managed private disk. Archives are plaintext and need a separately protected digest. The optional QEMU image tests recorded peer evidence and offline recovery separately.

演示退出时清除临时密钥和数据。操作者控制 TLS 两端。未验证外部身份提供方、硬件密钥、通用插件沙箱、远端模型、自动故障切换或整盘回滚防护。持久化接口可用于操作者管理的私有磁盘。归档为明文，校验摘要需另行保护。选配 QEMU 镜像单独验证对端证书记录与离线恢复。
