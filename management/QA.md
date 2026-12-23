# PAOS engineering verification / 研发验证

[Batch rules / 批次规则](BATCHES.md) · [Review / 评审](README.md) · [Unified lab / 统一台架](../distribution/unified/README.md) · [Decision / 决策](../spec/adr/ADR-045-verification.md)

## One coordinator / 统一管理

For each proposed merge the main coordinator records the base, candidate SHA, scope, affected profiles, authorized time and resources, assigned reviews and required checks on the PR. Only the coordinator dispatches work, resolves findings, decides whether to merge and verifies the resulting tree and CI. Never count an unavailable reviewer, draft environment, skipped case or old job as a pass. Record an explicit replacement reviewer if Dot is unavailable. Unresolved blockers stop integration. A changed candidate requires a new review and affected checks. Reuse unchanged evidence only with a documented comparison. Keep existing branch protections.

每次拟合并时，主进程在 PR 记录基线、候选提交、变更范围、受影响规格、获准时长与资源、审核人和必测项。统一由主进程派单、处理问题、决定合并并核验合并后的文件树与 CI。审核缺席、环境草稿、跳过用例及历史作业均不能算作通过。Dot 不可用时明确记录独立替补审核人。阻塞问题未解决不得合并。候选变化后重新审核并复验受影响项，复用未变化证据须提供比对依据。遵守既有分支保护。

### Independent architecture review / 独立架构评审

From batch 201, the coordinator names a reviewer independent of the design and implementation, records whether the reviewer is human or an agent, and supplies the scope, baseline, applicable contracts, ADRs and target evidence levels. If the reviewer is unavailable, record the gap and assign an independent replacement. Keep the architecture finding separate from the Dot diff review and CI results.

第 201 批起，主协调者指定未参与设计与实现的架构评审人，标明真人或 Agent，提供范围、基线、适用契约、ADR 和目标证据等级。评审人缺席时记录缺口并安排独立替补。架构结论与 Dot 差异审核及 CI 结果分列。

1. **Before implementation / 实施前** · Trace a user operation through the target image, owning service, authorization and data boundaries. Compare alternatives and identify host dependencies, profile omissions, failure paths, revocation, migration and rollback. Record disagreements and the checks needed to resolve them. / 从用户操作追踪到目标镜像、归属服务、授权及数据边界。比较备选方案，指出宿主依赖、规格裁剪、失败路径、撤权、迁移与回退。记录分歧及解决分歧所需的验证。
2. **On the final candidate / 最终候选** · Compare the actual diff and executable path with the reviewed design. Check at least one failure path for each affected boundary, inspect the supporting evidence and identify any claim beyond the tested environment. Recheck changed dependencies after fixes. / 将实际差异和执行路径与已审设计比较。针对每个受影响边界至少核对一条失败路径，检查支撑证据，指出超出受测环境的结论。修复后复核变更涉及的依赖。
3. **Decision / 结论** · Record the base and head, reviewer, UTC interval, affected boundaries, findings with file references, residual risks and verdict on the PR. Assign each blocker an owner and an independent recheck. Preserve the original finding and link the correction. Hold integration while a required review or blocking conflict remains open. Document architectural departures and their migration in an ADR. / 在 PR 记录基线与候选提交、评审人、UTC 区间、受影响边界、含文件定位的发现、剩余风险及结论。每项阻塞指定修复人和独立复核，保留原始发现并链接修复。必需评审未完成或阻塞冲突未解决时暂缓集成。架构偏离及迁移写入 ADR。

### Checking evidence maturity / 核验证据成熟度

Apply [L0–L5](BATCHES.md) to each capability on Full, Edge and Micro separately. A review record should let another reviewer reproduce the claim using the following fields.

按[证据成熟度 L0–L5](BATCHES.md)逐项核对 Full、Edge、Micro 的能力。评审记录应使另一名评审人能依据下列字段复验结论。

| Record / 记录 | Required detail / 核验内容 |
|---|---|
| Scope / 范围 | Capability, profile, target and achieved level, linked requirement, Gate, verification stage and relevant CTS cases. Explain excluded profiles. / 能力、规格、目标与实证等级、关联需求、Gate、验证阶段及相关 CTS。说明不涉及的规格。 |
| Reproduction / 复验 | Tested SHA, artifact digest where applicable, environment, actual caller, inputs, commands, expected and observed results, sanitized evidence link. / 受测提交、适用的制品摘要、环境、实际调用方、输入、命令、预期与实测结果、脱敏证据链接。 |
| Limits / 限制 | Record failures, skips, interruptions, unverified dependencies and the next missing check. For stress tests include load, duration, thresholds and observed failures. / 记录失败、跳过、中断、未验证依赖及下一项缺失检查。压力测试须列负载、持续时间、阈值与实测故障。 |

A passing host module suite supports L2. To claim L3, show the named capability running after PAOS boots. QEMU prelaunch checks alone leave that step open. An L3 guest trial with a live provider still needs independent application, fault and stress evidence for L4. Keep L5 open if either formal acceptance or target hardware evidence is missing. Evidence maturity neither replaces G0–G7 or V0–V4 nor changes a formal CTS verdict.

宿主模块测试通过可支持 L2。申报 L3 须证明 PAOS 启动后实际执行了指定能力，仅有 QEMU 启动准备检查仍缺这一步。即便 L3 来宾试验接入真实服务，L4 仍需独立应用、异常及压力测试证据。正式验收与目标硬件证据缺少任一项，L5 均未达成。证据成熟度不替代 G0–G7 或 V0–V4，也不改变正式 CTS 结论。

### Dot · Independent review / 独立审核

Generate the ticket in a clean checkout. Send Dot the repository, base and exact head, review scope, ticket and budget. Ask it to inspect the diff independently, check tests and documentation in both languages and identify missed failures. Dot must review the four files before execution, fetch exact bytes from the pinned GitHub commit into an empty temporary directory preserving relative paths, and compare the ticket. A digest detects input drift and does not grant trust. Do not execute untrusted changes. Return findings in the review conversation. No writes to the project, PR approval, other task creation, local access, CI dispatch, secret access, paid inference or long runs. Default maximum five minutes for the light test.

主进程在干净检出生成任务单，发送仓库、基线、候选完整提交号、审核范围、任务单与预算。Dot 独立阅读差异、审核测试和双语说明，检查遗漏的失败场景。先审四份源码，确认可信后从 GitHub 固定提交按相对路径将原始字节放入空临时目录，核对任务单。摘要仅检测输入变化，不能代替信任判断。不执行不可信修改。仅在审核会话回报。不得写项目、批准 PR、另开任务、访问本机或秘密、触发 CI、付费推理或启动长测。轻测默认最多五分钟。

```bash
# Coordinator / 主进程
python3 -I -B tools/qa_review.py ticket
# Dot in a reviewed snapshot / Dot 在已审快照中
timeout 30s python3 -I -B tools/qa_review.py light "$DIGEST"
```

Record commit, digest, environment, commands, counts including skips, wall time, findings by severity with file references, unresolved risks and verdict. A clean test run alone cannot approve a change. Preserve original failures and identify the independent recheck after fixes.

记录提交、摘要、环境、命令、各项计数含跳过、真实耗时、按严重程度排序并标明文件的发现、剩余风险及结论。测试成功不能替代审核。保留最初失败与修复后的独立复核记录。

### Codex Cloud · Short checks / 云端短测

Use a private environment for this repository only. During preparation use official packages, the pinned Rust toolchain with rustfmt and Clippy, Cargo's locked cache, Python 3.11+ with [requirements](../spec/requirements.txt), GCC, Clang, LLD, QEMU x86/ARM, qemu-img and OVMF. No secrets, inbound services or unrestricted network. Record setup, publication and a new instance check separately. On a restored machine verify the checkout and dependencies again. Source the prepared activation file if tools are installed outside system paths. Use absolute firmware and QEMU data paths if needed.

使用本仓库专用私有环境。准备阶段使用官方软件源，安装仓库固定的 Rust 工具链、rustfmt、Clippy、Cargo 锁定缓存、Python 3.11 以上及规范依赖、GCC、Clang、LLD、x86 和 ARM 版 QEMU、qemu-img 与 OVMF。不配置密钥、入站服务或无限制联网。设置实例、保存发布、新实例复验分别记录。恢复后再次核对检出与依赖。工具位于非系统路径时先加载激活脚本，必要时指定固件与 QEMU 数据目录的绝对路径。

```bash
# Prepared user-space installation / 用户目录安装示例
source /workspace/.paos-dev/activate.sh
D=/workspace/.paos-dev
test -d "$D/sys/usr/share/qemu" || exit 1
export PAOS_OVMF_CODE="$D/sys/usr/share/OVMF/OVMF_CODE_4M.fd"
export PAOS_QEMU_DATA="$D/sys/usr/share/qemu"
bash tools/qa_cloud.sh "$REVIEWED_SHA" portable
# Full suite on a compatible prepared host / 兼容环境全量检查
bash tools/qa_cloud.sh "$REVIEWED_SHA" full
```

Run only reviewed code in a dedicated secret-free Linux environment with trusted tools, package cache and libseccomp.so.2. Allow up to 5 s for supervisor comparison, 275 s for the clean-environment process and up to 10 s for Linux subreaper cleanup. Stage timeouts use foreground mode to keep reviewed, non-detaching commands in a single process group. Treat external interruption as inconclusive. Keep scratch on supervision failure. It exports the commit into fresh storage, uses an empty Cargo target, and denies IPv4/IPv6 socket creation to test children. This supplements host isolation and does not sandbox untrusted code. Missing controls stop the run. Exit 124 or 137 requires timeout or termination review. Inspect the JSON counts. Ignored tests, filtered tests, incomplete counts and excluded crates yield PARTIAL even with exit zero. The seven required Python IDs are pinned by the review tool.

仅在无密钥的专用 Linux 环境运行受审代码，使用可信工具链、依赖缓存及 libseccomp.so.2。监管脚本比对限时 5 秒，清理环境变量后的进程限时 275 秒，另留最多 10 秒由 Linux 子进程托管机制回收后代。各阶段超时工具使用前台模式，受审命令不得脱离统一进程组。外部中断视为结果未定，监管失败保留临时目录。新目录导出固定提交，使用空 Cargo 构建目录，限制测试子进程创建 IPv4 和 IPv6 套接字。该限制补充宿主隔离，不能用于执行不可信代码。控制条件缺失时停止。退出码 124 或 137 须复核超时或终止原因。检查 JSON 计数，存在忽略项、过滤项、计数不全或排除的包时即使退出码为零也标为 PARTIAL。审核工具固定七个必测 Python 用例标识。

Portable explicitly excludes the paos-local crate. Require a full workspace run on compatible Linux for that coverage. When cloud root ownership fails [ancestor checks](../crates/paos-local/src/linux.rs), retain the failure and never relax checks or change ownership. The QMP probes verify TCG prelaunch on three machine types and check a disposable qcow2. They cannot establish guest boot or uptime.

portable 明确排除 paos-local，必须在兼容 Linux 上运行完整工作区测试补足覆盖。云端根目录属主不满足祖先目录检查时保留失败，禁止修改属主或放松校验。QMP 探测只验证三种机器的 TCG 启动准备状态，并检查一次性 qcow2 文件。来宾启动和运行时长另验。

The first [restored instance](https://github.com/JayM0826/PAOS/issues/300) had a working toolchain and a stale checkout. Confirm the reviewed SHA in a separate clean checkout before testing. Record the Rust summary including the pass count even if the exit code is zero.

首个[恢复实例](https://github.com/JayM0826/PAOS/issues/300)保留了工具链，但检出版本较旧。先在独立干净目录核对受审提交，再启动短测。即使退出码为零，也要保存含通过数的 Rust 计数摘要。

### Linux · Virtual endurance / Linux 虚拟长测

Use the [builder prerequisites](../distribution/pc/Dockerfile) and a non-root account on x86-64 Linux with native ext4, XFS or Btrfs storage, a clean checkout, trusted toolchain and offline Cargo cache. Reserve at least 3 GiB free before each run and check physical backing space on WSL. Keep the host awake, use one foreground process and prevent competing workloads. The launcher locks the lab, exports the reviewed commit, builds a headless Core and all three images and verifies the manifest. Each invocation uses fresh virtual volumes. Choose **one** mode for the authorized trial.

在 x86-64 Linux 上按构建依赖配置普通账号、原生 ext4、XFS 或 Btrfs 存储、干净检出、可信工具链与离线 Cargo 缓存。每次至少预留 3 GiB，WSL 还须检查外层磁盘空间。宿主保持唤醒，单个前台进程运行，避免争抢资源。入口锁定台架，从受审提交导出源码，构建无界面 Core 和三规格制品并核验清单。每次使用新虚拟卷。按授权任选一种模式。

```bash
bash tools/qa_linux.sh --virtual-only "$REVIEWED_SHA" smoke
bash tools/qa_linux.sh --virtual-only "$REVIEWED_SHA" reconnect
# Only for an authorized eight-hour run / 仅限获准的八小时长测
bash tools/qa_linux.sh --virtual-only "$REVIEWED_SHA" endurance-8h
```

Check Pillow before building. Each build or verification step has a 900 s timeout independent of the guest clock. Smoke checks five history frames. Before crediting the atomic PASS marker require exit zero, matching final output, evidence and checkpoint, and a read-only check of both stopped volumes under lock. Reject leftover pending or next entries. Never rely on a marker alone.

构建前检查 Pillow。每个构建或校验阶段独立限时 900 秒，不占用来宾长测计时。冒烟试验检查五帧历史画面。必须核对退出码为零、最终输出与证据和检查点相符，并在锁定状态下只读复核两端停机卷。残留 pending 或 next 条目均须拒绝。不能只看原子写入的 PASS 标记。

Inspect the private run under `~/qa-lab/runs`. Check commit, pin, mode, final evidence, checkpoint and PASS. Missing PASS or a pending marker requires investigation. Preserve both volumes. Never replay automatically or publish raw volumes, identities, screenshots or logs. Share only reviewed counts, durations, digests and sanitized failure classes.

在私有运行目录核对提交、清单摘要、模式、最终证据、检查点和 PASS。缺少 PASS 或存在未决标记须停下调查，保留两卷，不得自动重放。禁止公开原始卷、身份、截图或日志。仅分享已审核的计数、耗时、摘要与脱敏错误类别。

Require 49 tasks in one uninterrupted guest run spanning at least 28,800 seconds, no gap over 720 seconds. No segmented totals. Verify credential renewal, budget and recovery before extending to 24 or 72 hours. A 50-reboot campaign needs a reviewed change to the current 32-launch limit per pair. Keep hardware activation, production data and live inference outside this workflow.

连续运行须在同一次无中断的来宾会话完成 49 项任务，首末至少间隔 28,800 秒，相邻不超过 720 秒。禁止拼接。扩展到 24 或 72 小时前先验证凭据续期、预算和恢复。50 次冷重启须先正式评审每对卷 32 次启动限制的变更。本流程不涉及实机激活、生产数据或真实模型推理。
