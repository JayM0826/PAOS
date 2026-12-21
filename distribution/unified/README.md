# v0.7 Alpha · Unified operation / 统一系统与持久运行

[Build / 构建](BUILD.md) · [Boot / 启动](IMAGE.md) · [Provision / 配发](PROVISION.md) · [Reports / 报告](REPORTS.md) · [Display / 显示](PANEL.md) · [Link / 组网](NETWORK.md) · [Micro](micro/README.md) · [Audit / 核验](AUDIT.md) · [Faults / 故障](FAULTS.md) · [Decision / 决策](../../spec/adr/ADR-044-unified.md)

Start in a clean checkout on a native Linux filesystem with the [PC builder tools](../pc/Dockerfile) as an ordinary user. Use an absolute, trusted, executable Core copy matching both images. Keep all volume files outside the checkout and bundle. Use only synthetic data and virtual devices. No real account, external API, physical drive or public service is needed.

在 Linux 原生文件系统上的干净检出目录中使用普通账号及 [PC 构建工具](../pc/Dockerfile)。核心二进制须为可信绝对路径并与两份镜像一致。所有私有卷置于检出目录和制品目录之外。仅用合成数据和虚拟设备，不需要真实账号、外部 API、物理盘或公开服务。

```bash
set -eu
umask 077
: "${PAOS_CORE_CLI:?}"
D=$(mktemp -d "$HOME/paos-alpha.XXXXXXXX")
install -m755 "$PAOS_CORE_CLI" "$D/paos"
pin=$(python3 -B -m distribution.unified.build --profile all --target all --out "$D/images" --cli "$D/paos")
printf '%s\n' "$pin"
base=(python3 -B -m distribution.unified.run "$D/images" "$pin" "$D/paos")
"${base[@]}" "$D/pair" --approve --fresh
"${base[@]}" "$D/pair" --approve
python3 -B -m distribution.unified.test_panel "$D/pair" --empty --confirm
```

Only run the approval commands for a disposable virtual pair. They simulate USB key presses, including confirmation on a fresh enrollment. The guest sees ordinary keyboard events. There is no per-boot role or peer credential injection. The test harness provides the isolated virtual link, attached disks, emulator startup, operator input and offline verification. Full with no state device runs the local RAM desktop. Boot a working pair to use persistent service mode.

仅对可丢弃的虚拟卷对执行以上授权命令。测试程序模拟 USB 按键，包含首次登记时的确认。来宾接收正常键盘事件，不通过每次启动注入角色或对端凭据。台架提供隔离链路、外置盘、仿真器启动、模拟操作者输入及离线验收。无状态设备时 Full 进入本机内存桌面。持久服务模式须配发工作卷对。

| Mode / 模式 | Action and outcome / 动作与结果 |
|---|---|
| once | View the previous report with 9, grant if necessary, sample once, save and shut down. / 按 9 查看上一份报告，必要时授权，采样一次，保存并关机。 |
| smoke | Test the consent boundary, restart the panel and assistant, get two reports, revoke and verify refusal. / 测试授权边界，重启面板和助理，获取两份报告，撤权并验证拒绝。 |
| reconnect | Disconnect the isolated link, observe Edge health, reject an offline request, reconnect for a new task. / 断开隔离链路，观察 Edge 自检，拒绝离线请求，重连后发起新任务。 |
| endurance | Fresh volumes only. Require 49 completions over at least 28,800 real seconds with gaps of at most 720 s. / 仅限新卷。要求至少 28,800 个真实秒内完成 49 次，任意相邻间隔不超过 720 秒。 |

Use a distinct private path for each independent trial. After a successful initial run, omit `--fresh` to resume. A pending marker requires offline reconciliation. Preserve both volumes and do not replay actions. Never publish raw traces, state images or screenshots containing device labels. Consult the [handover](../../management/HANDOVER.md) for boundaries.

每组独立测试使用不同的私有目录。首次成功后省略 `--fresh` 复用原卷。未决标记要求先离线对账，保留两卷，不重放动作。禁止公开原始日志、状态盘或含设备标识的截图。详见[交接](../../management/HANDOVER.md)。

The paired task compares memory on two pre-enrolled machines and records a local warning below 20% available. The persistent Core allowance is 512 tasks per role. The HTTPS loopback classifier has a separate simulated balance of 10,000 per boot, consumes 300 on startup, restart or periodic re-evaluation, and 50 per successful classification. A grant may persist through reboot. Exhausting temporary credit blocks classification for that session without revoking the saved grant. This workload does not measure real model performance or cost.

协作任务比较两台预登记设备的内存，可用比例低于 20% 时记录本地提示。核心为每端持久记录 512 次任务额度。回环 HTTPS 分类器每次启动另有 10,000 模拟余额，启动、重启或定期复评消耗 300，成功分类每次 50。授权可以跨启动保留。临时余额耗尽将阻止本次会话继续分类，不撤销已保存授权。本实验不评价真实模型能力或费用。

## Cold restart campaign / 连续冷重启

```bash
bash distribution/unified/restarts.sh "$D/images" "$pin" "$D/paos" "$D/sequence" --approve
```

Use the same setup as above and a new private path. The script launches 21 separate processes on one new pair, checks the first two boots pixel by pixel and verifies cumulative counts after each boot. A different fresh pair exercises link loss. Stop on the first failure and retain local state for inspection. There is no automatic retry. Plan for at least 1 GiB of private temporary space.

沿用上面的准备步骤并指定新的私有路径。脚本在同一对新卷上独立启动 21 次，按像素核对前两次启动的画面，核对每次关机后的累积计数。另一对新卷专门验证断线。首次失败即停止，本地保留现场，不自动重试。请至少预留 1 GiB 私有临时空间。

The PC CI step runs the short smoke by default. To add the campaign, manually dispatch the developer CI workflow, include `[unified-21]` in a push commit subject, or set `PAOS_UNIFIED_EXTENDED=1` for a prepared local PC CI job. CI discards the private tmpfs when the container exits. Its public output is limited to sanitized counts and timings. Different build environments can produce different manifests. Report their evidence separately.

PC 持续集成默认执行短测。手动触发开发原型工作流、在推送提交标题中添加 `[unified-21]` 或在准备好的本地 PC 验证作业设置 `PAOS_UNIFIED_EXTENDED=1`，可额外执行本序列。CI 在容器退出时丢弃私有内存盘，只公开脱敏统计与时间。不同构建环境可能生成不同清单，验收证据须分列。

The launcher accepts up to 32 boots per pair. The credentials last one day and each launch needs eight hours of remaining validity. On slow hosts use a separate time slot for the restart campaign. Set `PAOS_RESTART_PAUSE_SECONDS=240` to leave four minutes between successful launches (default 0, maximum 600). This changes no guest deadline. `AssistantStartupError` identifies a pre-ready worker failure. The underlying cause may be process startup, evaluation or a deadline. Preserve pending state and investigate before a fresh trial. No automatic retry is permitted.

每对卷最多启动 32 次。证书有效期为一天，启动时剩余有效期至少八小时。在资源紧张的主机上单独安排冷启动测试，可设置 `PAOS_RESTART_PAUSE_SECONDS=240`，每次启动成功后间隔四分钟（默认 0，最多 600 秒）。来宾超时值不变。`AssistantStartupError` 表示助理就绪前失败，可能涉及进程启动、评级或时间限制。保留未决状态并排查后再安排新试验，禁止自动重试。
