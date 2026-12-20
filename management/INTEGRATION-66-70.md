# PAOS · Batches 66–70 · Authority and recovery / 第 66–70 批授权与恢复

[Baseline / 基线](https://github.com/JayM0826/PAOS/commit/770bffd751e601274948a1d20eabd28d99c8d063) · [Previous plan / 前期计划](INTEGRATION-46-65.md) · [§22.2](../spec/en/PAOS-Architecture-v0.5-en.md#s22-continuity) · [第 22.2 节](../spec/zh/PAOS-Architecture-v0.5-zh.md#s22-continuity) · [ADR-038](../spec/adr/ADR-038-continuity.md) · [Results / 结果](../PROGRESS.md)

## Demonstration target / 演示目标

Batch 65 let the operator read committed results after a forced stop. Now distinguish a saved result from a right to run again. On Linux, change a credential and show a refusal, run one authorized calculation in a separate process and inspect history without restoring execution rights. In the booted assistant, repeat the comparison and verify its saved enrollment after a stop. Keep the existing G0–G7 and V0–V4 gates.

第 65 批中，操作者能在强停后读取已提交的结果。本轮区分已存结果与重新执行的权限。在 Linux 上更换凭据并验证拒绝，在独立进程执行一次获准计算，查看历史时不恢复执行权。在启动后的助理中复跑设备比较，停机后核查留存的登记记录。沿用 G0–G7 和 V0–V4 门槛。

| Issue · Batch / 任务与批次 | Gate · WP | Integration and refusal / 集成与拒绝路径 |
|---|---|---|
| [66](https://github.com/JayM0826/PAOS/issues/257) · Identity / 身份 | G1 · WP-012 | Extend the Core registry. Bind distinct user and device certificates, reopen, rotate, suspend and resume. Refuse stale epochs and reused fingerprints. / 扩展 Core 登记表。分别绑定用户和设备证书，重开、轮换、暂停再恢复。拒绝过时代际和指纹复用。 |
| [67](https://github.com/JayM0826/PAOS/issues/258) · Grants / 授权 | G1/G4 · WP-011/012 | Use the [lab bridge](../distribution/continuity/TRUST.md) with 66 to check both principals before granting a task. Deny a substituted device and legacy grants for bound principals. / 在 66 的基础上用实验桥接程序核验双方，再签发任务授权。拒绝设备替换和针对已绑定主体的旧式授权。 |
| [68](https://github.com/JayM0826/PAOS/issues/259) · Supervision / 进程监管 | G1/G3 · WP-012/032 | Run a [single median step](../distribution/continuity/supervisor.py) under 67. Revoke during execution or interrupt the child. Check the receipt and prevent automatic retry. / 按 67 授权，执行单步中位数计算。中途撤权或中断子进程，核对回执，防止自动重试。 |
| [69](https://github.com/JayM0826/PAOS/issues/260) · Storage / 存储 | G1/G4 · WP-012/042 | Stop all clients. Inspect v1 and upgrade explicitly to v2 with the recovery procedure from 70. Save and restore a [cold archive](../distribution/continuity/snapshot.py). Reject a wrong domain, digest or writable archive open. / 停止全部客户端。核查 v1，结合 70 的恢复流程显式升级至 v2。导出并恢复冷归档。拒绝域或摘要不符以及以读写方式打开归档。 |
| [70](https://github.com/JayM0826/PAOS/issues/261) · Restart / 重启 | G1/G6 · WP-012/060 | Recover interrupted work once, then check that a second pass changes nothing. Separately boot the [assistant](../distribution/assistant/CORE.md) normally and with a stop after commit. Reject archived state on resume. / 执行中断恢复，第二次执行应无变化。另行验证助理正常启动及提交后强停，恢复启动时拒绝归档状态。 |

## Reproduction / 复现

From the repository root use a reviewed Linux x86_64 build, a non-root account, an isolated lab and a private executable temporary directory. Set `PAOS_CORE_CLI` to the absolute path of the matching `paos` binary. The host needs Python, OpenSSL, a C compiler and a filesystem supporting anonymous temporary files. Keep all lab credentials and databases private.

从仓库根目录运行，使用已审查的 Linux x86_64 构建、非特权账户、隔离实验环境和允许执行程序的私有临时目录。将 `PAOS_CORE_CLI` 指向对应 `paos` 程序的绝对路径。宿主须具备 Python、OpenSSL、C 编译器和支持匿名临时文件的文件系统。实验凭据和数据库仅保留在私有环境中。

```sh
set -eu
umask 077
export PAOS_CORE_CLI="${PAOS_CORE_CLI:?}"
work=$(mktemp -d)
cargo test --workspace --locked -j 2
cc -std=c11 -O2 -Wall -Wextra -Werror distribution/continuity/worker.c -o "$work/worker"
python3 -B -m distribution.continuity.demo "$PAOS_CORE_CLI" "$work/worker"
python3 -B -m unittest discover -s distribution/continuity -t . -v
```

The [host demonstration](../distribution/continuity/demo.py) should report a median of 17. Terminating the CLI leaves a second task with 40 units held and 60 remaining. Expect one interrupted task, one revoked grant and one stopped service on recovery, then zero changes on the second pass. A freshly authorized task should return 3. Restore the pre-retirement snapshot and verify that it cannot override the live retirement. This simulates process loss. It does not exercise physical power loss.

[宿主演示](../distribution/continuity/demo.py)应报告中位数 17。强停命令行进程后，另一任务保留 40 单位预留额，余额为 60。首次恢复应中断一个任务、撤销一份授权并停止一项服务，再次恢复应无变化。新授权任务应返回 3。恢复退役前的快照，核验其无法覆盖活动库中的退役记录。这里模拟进程中断，未测试实机断电。

Run the [assistant image](../distribution/assistant/README.md) in QEMU separately. Compare the [normal and interrupted recordings](../distribution/assistant/EVIDENCE.md). Reuse the existing guest TLS channel and offline reader. Verify the retained CA and the state of the observed peer bindings. Offline inspection makes no peer or provider call. The Linux certificate grant and child process demonstrations stay on the host. The guest operator still grants tasks to unbound service labels.

另在 QEMU 启动[助理镜像](../distribution/assistant/README.md)，比较[正常和强停记录](../distribution/assistant/EVIDENCE.md)。复用来宾 TLS 通道和离线读取流程，核验留存的 CA 与对端证书绑定状态。离线核查不请求对端或推理服务。证书授权和子进程演示限于 Linux 宿主。来宾仍由操作者为未绑定的服务主体授权。

## Review and limits / 复核与边界

One lead integrates five packages. At most eight specialists including reviewers work concurrently on identity, TLS, worker limits, supervision, storage, restart, boot and documentation. Keep one writer per file. Review at intake, integration and before merge. Recheck fixes independently, rerun changed dependencies and verify main CI. Record the exact build, digests, timings, resource use, cache counts, failed attempts, skips and remaining gaps under the [delivery rules](BATCHES.md). Report missing measurements as unknown. Apply the [migration and rollback procedure](../spec/adr/ADR-038-continuity.md) before changing versions.

一名集成人负责五个工作包。含评审在内并发最多八名专项人员，分工覆盖身份、TLS、工作进程限制、监管、存储、重启、启动与文档。每个文件仅一人写入。立项、集成、合并前分别复核。修复由他人复验，依赖变化后重测，核对主线 CI。按[交付规则](BATCHES.md)记录精确构建、摘要、耗时、资源使用、缓存统计、失败尝试、跳过项和剩余缺口。缺失测量标为未知。版本变更遵守[迁移与回退流程](../spec/adr/ADR-038-continuity.md)。

Online inference normally requires an approved destination, permission to transfer the data and available budget. Local inference is optional and requires explicit selection and measured hardware capacity for the model, even offline. Use only isolated responders and simulated charges here. No public service, paid call, physical activation, signing or release. Physical tests are `not_run` without authorized hardware. The [CTS mapping](../docs/TRACEABILITY.md) records partial scope only. Stop at batch 70. No automatic dispatch or continuous mode.

常规线上推理须核准目的地、数据外发权限和可用预算。本机推理为可选项，须主动选用且硬件实测满足目标模型要求，断网也不例外。本轮只用隔离应答与模拟费用。不开通公共服务，不付费调用，不激活实机、不签名或发行。未获准实机测试，标为 `not_run`。[CTS 映射](../docs/TRACEABILITY.md)仅记录局部范围。本轮止于第 70 批，不启用自动派发或持续模式。
