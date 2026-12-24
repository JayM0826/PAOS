# PAOS · Unified operation / 统一系统与持久运行

[Save, renew and reopen / 保存、续期与重开](PERSISTENCE.md)

[Desktop, keyboard preview and scripted demo / 交互桌面、键盘预览与自动演示](INTERACTIVE.md) · [Decision / 决策](../../spec/adr/ADR-047-workspace.md)

[Build / 构建](BUILD.md) · [Boot / 启动](IMAGE.md) · [Provision / 配发](PROVISION.md) · [Reports / 报告](REPORTS.md) · [Display / 显示](PANEL.md) · [Link / 组网](NETWORK.md) · [Micro](micro/README.md) · [Audit / 核验](AUDIT.md) · [Faults / 故障](FAULTS.md) · [Decision / 决策](../../spec/adr/ADR-044-unified.md)

[Full Home · Local tasks, Chinese composition and restart / 本地任务、中文组句与重启](HOME.md)

## Build once and retain the pin / 一次构建并独立保管摘要

Use Bash from a clean checkout on a native Linux filesystem as an ordinary user with the [PC builder tools](../pc/Dockerfile). Set `PAOS_CORE_CLI` to the trusted Core executable's absolute path. Keep the private lab outside the checkout. Run the following stages in the same shell, only within the approved trial scope. Use synthetic data, isolated virtual devices and loopback inference only.

以普通用户在 Linux 原生文件系统上的干净检出目录中使用 Bash 和 [PC 构建工具](../pc/Dockerfile)。将 `PAOS_CORE_CLI` 设为可信核心程序的绝对路径，私有实验目录放在源码树外。在同一终端按获准范围分阶段执行。仅用合成数据、隔离虚拟设备和回环推理。

```bash
set -eu
umask 077
: "${PAOS_CORE_CLI:?}"
python3 -B -W error -m distribution.unified.host_checks
D=$(mktemp -d "$HOME/paos-alpha.XXXXXXXX")
install -m755 "$PAOS_CORE_CLI" "$D/paos"
pin=$(python3 -B -m distribution.unified.build --profile all --target all --out "$D/images" --cli "$D/paos")
printf '%s\n' "$pin"
python3 -B -m distribution.unified.pc_preflight "$D/images" "$pin"
base=(python3 -B -m distribution.unified.run "$D/images" "$pin" "$D/paos")
```

Retain the printed manifest SHA-256 separately. [PC preflight](PC_PREFLIGHT.md) checks the Full and Edge image files without booting. Every launch also requires the complete Full, Edge and Micro bundle under that pin and matches the Core executable to both images. With no extra work, the CA and both peer certificates must each have **more than 28,800 seconds** left, or **more than 29,880 seconds** for endurance. The [launch window](LIFETIME.md) includes shutdown reserves and rejects clock rollback. No automatic renewal.

独立保管输出的清单 SHA-256。[PC 预检](PC_PREFLIGHT.md)离线检查 Full 与 Edge 镜像文件。每次启动还要求同一摘要对应的 Full、Edge、Micro 完整制品，并核对核心程序与两份镜像一致。无额外任务时，CA 和双端证书各自的剩余有效期均须**大于 28,800 秒**，耐久模式须**大于 29,880 秒**。[启动时限检查](LIFETIME.md)预留停机时间、拒绝时钟回拨，不自动续期。

## Consent and history / 授权与历史

```bash
"${base[@]}" "$D/smoke" --approve --fresh --mode smoke
python3 -B -m distribution.unified.test_panel "$D/smoke" --history
```

Use `--approve` only on a disposable virtual pair. The harness simulates USB keyboard input without injecting peer credentials or roles at boot. Full without a state device runs a RAM desktop. On persistent Full, **9** opens the latest [report](HISTORY.md). **O N N** should show `1 / 2`, `2 / 2`, `2 / 2` with no new sampling or inference. Check five frames and exactly two completed tasks. In the consent prompt **N** cancels.

`--approve` 仅用于可丢弃的虚拟卷对。台架模拟 USB 键盘输入，启动时不注入角色或对端凭据。无状态盘时 Full 进入内存桌面。持久化 Full 按 **9** 打开最新[报告](HISTORY.md)，依次按 **O N N** 应显示 `1 / 2`、`2 / 2`、`2 / 2`，不追加采样或推理。核对五帧画面及恰好两项完成记录。授权提示中的 **N** 仍表示取消。

| Mode / 模式 | Action and outcome / 动作与结果 |
|---|---|
| once | View the previous report with 9, grant if necessary, sample once, save and shut down. / 按 9 查看上一份报告，必要时授权，采样一次，保存并关机。 |
| smoke | Test the consent boundary, restart the panel and assistant, get two reports, revoke and verify refusal. / 测试授权边界，重启面板和助理，获取两份报告，撤权并验证拒绝。 |
| reconnect | Disconnect the isolated link, observe Edge health, reject an offline request, reconnect for a new task. / 断开隔离链路，观察 Edge 自检，拒绝离线请求，重连后发起新任务。 |
| endurance | Fresh volumes only. Require 49 completions spanning at least 28,800 real seconds with gaps of at most 720 s. / 仅限新卷。要求 49 次完成首尾跨度至少 28,800 个真实秒，任意相邻间隔不超过 720 秒。 |

Give each independent trial a private path that does not exist yet. Omit `--fresh` only for a planned subsequent launch on the same pair. A pending marker requires offline reconciliation. Preserve both volumes and do not replay actions. Never publish raw traces, state images or screenshots containing device labels. Consult the [handover](../../management/HANDOVER.md) for boundaries.

每组独立测试使用尚不存在的私有路径。仅按计划在同一卷对上后续启动时省略 `--fresh`。未决标记要求先离线对账，保留两卷，不重放动作。禁止公开原始日志、状态盘或含设备标识的截图。详见[交接](../../management/HANDOVER.md)。

The paired task compares memory on two pre-enrolled machines and records a local warning below 20% available. The persistent Core allowance is 512 tasks per role. The HTTPS loopback classifier has a separate simulated balance of 10,000 per boot, consumes 300 on startup, restart or periodic re-evaluation, and 50 per successful classification. A grant may persist through reboot. Exhausting temporary credit blocks classification for that session without revoking the saved grant. This workload does not measure real model performance or cost.

协作任务比较两台预登记设备的内存，可用比例低于 20% 时记录本地提示。核心为每端持久记录 512 次任务额度。回环 HTTPS 分类器每次启动另有 10,000 模拟余额，启动、重启或定期复评消耗 300，成功分类每次 50。授权可以跨启动保留。临时余额耗尽将阻止本次会话继续分类，不撤销已保存授权。本实验不评价真实模型能力或费用。

## Cold restarts and reconnection / 连续冷重启与重连

```bash
bash distribution/unified/restarts.sh "$D/images" "$pin" "$D/paos" "$D/sequence" --approve
```

Reserve at least 1 GiB for this campaign. The script uses `sequence/pair` for one initial launch and 20 cold restarts in separate processes. It compares the first two boots pixel by pixel and checks cumulative counts through report 21. Wait for the final `sequence/reconnect` trial on separate fresh volumes. It requires one offline error, continued Edge health checks, at least two pairings and two completions. Stop on the first failure.

本序列至少预留 1 GiB。脚本在 `sequence/pair` 用独立进程完成首次启动及 20 次冷重启，逐像素核对前两次画面并校验累积计数至第 21 份报告。须等最后的 `sequence/reconnect` 独立新卷试验结束，要求一次离线错误、Edge 继续自检、至少两次配对及两项完成记录。首次失败即停止。

PC CI runs smoke and history checks by default. Manual workflow dispatch, a push subject containing `[unified-21]` or a prepared local PC CI job with `PAOS_UNIFIED_EXTENDED=1` adds the restart campaign. CI discards the private tmpfs when the container exits. Keep results from different builds separate.

PC 持续集成默认执行短测和历史画面核验。手动触发工作流、在推送提交标题中添加 `[unified-21]` 或在准备好的本地 PC 验证作业设置 `PAOS_UNIFIED_EXTENDED=1`，可额外执行冷重启序列。容器退出时丢弃私有内存盘。不同构建的证据须分列。

Each pair supports up to 32 launches. Use `export PAOS_RESTART_PAUSE_SECONDS=240` before invoking the script to leave four minutes between successful launches (default 0, maximum 600). Guest deadlines stay unchanged. On [startup failure](STARTUP.md), preserve pending state and investigate without retrying.

每对卷最多启动 32 次。可在调用脚本前执行 `export PAOS_RESTART_PAUSE_SECONDS=240`，成功启动之间等待四分钟（默认 0，最多 600 秒）。来宾超时值不变。[启动失败](STARTUP.md)时保留未决状态并排查，禁止自动重试。

## Endurance and stopped pairs / 耐久运行与停机核对

Schedule the approved eight-hour trial separately. Keep the original build and use a path that does not exist yet. The first completion starts the clock. The remaining 48 tasks are scheduled 600 seconds apart. Wait for successful shutdown before running the offline checks.

另行安排获准的八小时试验，保留同组制品并指定尚不存在的新路径。首次完成后开始计时，后续 48 项每隔 600 秒按计划释放。成功停机后再执行离线检查。

```bash
"${base[@]}" "$D/endurance" --approve --fresh --mode endurance
cold="$D/sequence/pair"
for pair in "$cold" "$D/endurance"; do
    python3 -B -m distribution.unified.reconcile "$pair" "$pin"
done
python3 -B -m cts.continuity "$cold" "$D/endurance" --build "$pin"
python3 -B -m distribution.unified.agreement "$D/images" "$cold" "$D/endurance" "$pin"
```

Expect two [checkpoint matches](RECONCILE.md). The [joint check](AGREEMENT.md) holds both pairs locked while it verifies the bundle and [22 launch records](../../cts/CONTINUITY.md). Compare the two summaries’ `evidence_sha256`. Preserve earlier trials without adding missing build fields. Never transfer their results to a new build. File agreement cannot prove elapsed time, provenance, [UART recovery](MICRO_RECOVERY.md), physical readiness or formal CTS success.

预期两组均为[检查点匹配](RECONCILE.md)。[联合检查](AGREEMENT.md)同时锁住两组卷，核对制品与 [22 份启动记录](../../cts/CONTINUITY.md)。比对两份汇总的 `evidence_sha256`。旧试验原样保留，不补填构建字段，不将结果转记至新构建。文件一致性不能证明真实时长、来源、[串口恢复](MICRO_RECOVERY.md)、实机就绪或正式 CTS 通过。
