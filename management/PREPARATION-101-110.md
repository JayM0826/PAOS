# 101–110 · Local preparation / 本地准备

[Plan / 计划](INTEGRATION-101-110.md) · [Architecture / 架构](../spec/adr/ADR-044-unified.md) · [Boundaries / 边界](../distribution/unified/AGREEMENT.md)

This is a historical checkpoint for the isolated work only. The [integration record](INTEGRATION-101-110.md) and [results](../PROGRESS.md) supersede its next steps. / 本文仅归档隔离预研阶段。后续执行以[集成记录](INTEGRATION-101-110.md)和[实测进度](../PROGRESS.md)为准。

## Snapshot / 快照

Independent development began on 2026-12-21 UTC in a separate repository from `d4d4dd1`. The baseline for revalidation is `51a11cce92533a610d37ca4426bf4434848c2d3b`. Keep this branch local. The previous artifacts, timed trial and private volumes were left intact. No continuous mode, paid call, write to a device or new guest boot.

2026-12-21 UTC 在 `d4d4dd1` 的独立仓库提前启动。复验基线为 `51a11cce92533a610d37ca4426bf4434848c2d3b`。此分支保留在本地。原制品、长测和私有卷保持独立。未使用持续模式、付费调用、设备写入或新来宾启动。

| Batch / 批次 | Current evidence / 已有证据 | Review / 复核 |
|---|---|---|
| 101 | [Assistant / 助理](../distribution/unified/STARTUP.md) · Sanitize balance errors, classify pre-ready faults on host / 余额异常脱敏及启动故障分类 | guest80 |
| 102 | [Interrupted state / 中断状态](../distribution/unified/RECONCILE.md) · Detect leftover launch and conflicting roots / 识别遗留启动目录及冲突路径 | trust80 |
| 103 | [Credential lifetime / 凭据时限](../distribution/unified/LIFETIME.md) · 29,880 s policy for endurance / 长测预留策略 | guest80 |
| 104 | [Files / 制品](../distribution/unified/PC_PREFLIGHT.md) · Reject malformed and changed synthetic inputs / 拒绝畸形与变化的合成输入 | journal80 |
| 105 | [Edge](../distribution/unified/LINK_STATE.md) · Refuse stale authorization, including callback reentry / 拒绝旧授权与重入 | micro80 |
| 106 | [Micro](../distribution/unified/MICRO_RECOVERY.md) · Require explicit handshake and fresh action / 恢复须重新握手及新动作 | relay80 |
| 107 | [History / 历史](../distribution/unified/HISTORY.md) · Read-only view, no sampling / 只读视图，无采样 | pc80 |
| 108 | [Continuity / 连续性](../cts/CONTINUITY.md) · Reject duplicate build pins and malformed records / 拒绝重复摘要参数及畸形记录 | trust80 |
| 109 | [Agreement / 联合预检](../distribution/unified/AGREEMENT.md) · Require Micro, both PCs, both trial sequences / 两份电脑镜像、固件和双序列均必需 | arm80 |
| 110 | [Host checks / 宿主检查](../distribution/unified/host_checks.py) · Reject missing, failed or skipped modules / 遗漏、失败或跳过均拒绝 | Coordinator / 主进程 |

## Repeat / 复验

Run as an unprivileged Linux user with Python 3.11+, OpenSSL and the [PC builder dependencies](../distribution/pc/Dockerfile). Use a private native temporary directory. The host suite uses test data and loopback only. Its JSON output counts tests per batch. It grants no permission to start an operation.

在 Linux 使用普通账户、Python 3.11 及以上版本、OpenSSL 和 PC 构建依赖。临时目录应为私有原生文件系统。宿主检查只用合成数据及回环通信，JSON 输出按批次统计检查数，不授予任何操作权限。

```bash
python3 -B -W error -m distribution.unified.host_checks
```

Revalidated against the merged baseline after its [developer](https://github.com/JayM0826/PAOS/actions/runs/50786438060) and [boot](https://github.com/JayM0826/PAOS/actions/runs/50786438190) CI passed. The Linux run on 2026-12-21 11:20:26–11:20:38 UTC passed 126/126 with no skips. The counts for 101 through 109 were 34, 15, 10, 12, 20, 11, 8, 9 and 7. They include prior regression cases. This run exercised synthetic files and local fixtures. The guest and hardware verdicts remain untested for this branch.

合并基线的两项 CI 工作流成功后，于 2026-12-21 11:20:26–11:20:38 UTC 在 Linux 复验，通过 126/126，未跳过。101–109 依次为 34、15、10、12、20、11、8、9、7 项，含既有回归。仅使用合成文件和本地测试替身。此分支未启动新的来宾或实机。

Eight parallel assignments were confirmed during 10:47:04–10:48:57 UTC. This is an overlap of assignments, not CPU utilization. Reviews corrected error redaction, stale authority after callbacks, incomplete profile acceptance, interrupted volume classification and rejection of conflicting evidence. The trial results for 96–100 remain separate.

UTC 10:47:04–10:48:57 确认有八项并行派工，重叠时间不代表 CPU 利用率。复核已修正异常脱敏、回调后过期权限、缺少固件的清单准入、未决卷分类和冲突证据拒绝问题。第 96–100 批记录独立保存。

## Remaining / 后续

1. Build from the new sources and verify that the startup error crosses the guest boundary. Establish phase-specific evidence before adjusting timeouts. / 从新源码重建，确认启动错误可跨来宾边界诊断。查明耗时所在阶段后方可考虑调整时限。
2. Connect lifetime checks to the launcher and validate certificate rotation separately. The current helper cannot renew credentials. / 将时限预检接入启动器，另行验证凭据轮换。当前模块不续签。
3. Connect report navigation to the desktop. Invalidate the Edge session before Micro recovery. Keep the claim boundary and uncertain state authoritative. / 接入桌面翻页，Micro 恢复前作废旧连接。坚持领取和未决阻断规则。
4. Check the new images on disposable virtual media, then independently review the new evidence. Nothing here certifies hardware or advances the formal CTS catalog. / 在可丢弃虚拟介质上联验新镜像，独立审核新证据。实机及正式 CTS 结论均未推进。
