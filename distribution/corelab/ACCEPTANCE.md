# General Core command checks / 通用 Core 命令行验收

[Architecture §22.1](../../spec/en/PAOS-Architecture-v0.5-en.md#s22-core-phase-one) · [架构规范 §22.1](../../spec/zh/PAOS-Architecture-v0.5-zh.md#s22-core-phase-one) · [ADR-037](../../spec/adr/ADR-037-general-core.md)

## Reproduce / 复验

From the repository root on Linux, use an ordinary account, a reviewed build
and a local Linux filesystem. The example needs cached Cargo dependencies,
Python 3, util-linux and unprivileged user and network namespaces. If namespaces
are unavailable, use an offline Linux VM. The checker does not disconnect the
host. Its argument must be the canonical absolute path to a trusted 64-bit
little-endian ELF named `paos`. Passing the file checks alone cannot establish trust.

在 Linux 仓库根目录使用普通账号、审核过的构建和 Linux 本地文件系统。示例需要
已缓存的 Cargo 依赖、Python 3、util-linux，以及允许普通用户创建用户和网络命名空间的环境。
若无法创建命名空间，请在断网的 Linux 虚拟机中运行验证。脚本不会改变宿主机网络。
参数须为可信的 64 位小端 ELF 文件 `paos` 的规范绝对路径。文件检查不能替代构建审核。

```sh
set -eu
cargo build -p paos-cli --locked --no-default-features --offline
lab=$(mktemp -d)
install -m 0700 "${CARGO_TARGET_DIR:-target}/debug/paos" "$lab/paos"
python3 -B -W error -m unittest distribution.corelab.test_check
unshare --user --map-current-user --keep-caps --net -- \
  setpriv --no-new-privs --bounding-set=-all --inh-caps=-all --ambient-caps=-all \
  python3 -B -W error -m distribution.corelab.check "$lab/paos"
```

Only the last command exercises the actual Core. The unit tests check the
harness itself. Require exit zero and one JSON report with scope
`trusted-local-core`. The run uses a temporary database. It never reads database
tables directly and never sends a provider request.

最后一条命令才运行真实 Core，单元测试只验证测试工具本身。通过条件为退出码 0，
并且仅输出一份范围为 `trusted-local-core` 的 JSON 报告。测试使用临时数据库，
不直接查询数据库表，也不向模型服务商发送请求。

## Evidence / 验证内容

| §22.1 | English | 中文 |
| --- | --- | --- |
| 1–2 | Reopen an empty store, enroll two users and two devices and discover two registered services. Refuse reinitialization, identity reuse and deployment to a retired device. | 重开空库，登记两名用户与两台设备，发现两个新注册服务。拒绝重复初始化、复用身份和向已退役设备部署。 |
| 3–5 | Check priority and FIFO. Release two CLI processes at a barrier to claim the same step. Exactly one succeeds. Verify two live claims, ordered receipts, actor mismatch, revocation and refusal to replay. | 验证优先级和同级先入先出。两个 CLI 进程同步抢占同一步骤，仅允许一次成功。验证两个同时在执行的任务、有序回执、主体不匹配、撤权和拒绝重放。 |
| 6 | Two processes each request 80 of 100 test units. Exactly one succeeds. Settle 30 twice, debit once, reject a changed amount. Across restart retain 60 unresolved and 10 available. | 两个进程各申请 80 个测试单位，共用 100 个单位，仅允许一次成功。重复结算 30 只扣一次，拒绝变更金额。重启后保留 60 待核对，剩余 10 可用。 |
| 7–8 | Check event pagination, partial acknowledgment, replay and cursor boundaries. Exercise service failure, recovery under new authority, stop and removal. Read old receipts after removal. | 检查事件分页、部分确认、重放与游标边界。验证服务故障、重新授权后恢复、停用、卸载和卸载后读取历史回执。 |
| 9–10 | Kill the CLI after it confirms `STARTED`. Reopen, block cancellation and repeat dispatch, explicitly mark the task `UNKNOWN`, then verify read-only recovery and wrong-domain refusal. | 在 CLI 确认 `STARTED` 后强制终止进程。重开后拒绝取消预留和重复派发，显式标记任务为 `UNKNOWN`，再验证只读恢复和跨域拒绝。 |

The seven task records end in three `DONE`, two `CANCELLED` and two `UNKNOWN`.
The caller supplies deterministic step results. This checks the trusted local
command boundary and process loss. It does not simulate power failure,
authenticate remote users, run service packages or establish hardware support.
See the [scheduler checks](../../docs/CORE-SCHEDULER.md) for worker overlap and
the [profile checks](PROFILES.md) for separate guest and firmware evidence
under criteria 11–12. This report alone cannot establish phase-one acceptance.

七条任务记录最终为三条 `DONE`、两条 `CANCELLED`、两条 `UNKNOWN`。
调用方提供确定性步骤结果。验证范围为受信本地命令边界和进程中断，
不覆盖断电、远程用户认证、实际服务包执行或硬件适配。工作线程的执行重叠见
[调度验证](../../docs/CORE-SCHEDULER.md)。第 11–12 项涉及的访客系统和固件
另见[运行规格验证](PROFILES.md)。仅凭本报告无法判定第一阶段全部通过。
