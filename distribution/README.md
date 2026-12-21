# PAOS independent boot lab

**[v0.7 Alpha · Unified system / 统一系统](unified/README.md)** · Full with or without persistent state, headless Edge and Micro indicator in one reproducible lab. / 同一实验构建覆盖 Full 内存及持久模式、无屏 Edge 和 Micro 指示器。

**[PC standalone / 电脑独立启动](standalone/README.md)** · RAM-only desktop without injected configuration. [Persistent lab / 持久协作](resident/DURABLE.md) keeps two private state volumes across launcher exits. / 内存桌面不依赖外部注入配置。另有双端实验，启动器退出后保留两份私有状态卷。

**[Resident / 常驻系统](resident/README.md)** · One UEFI image for Full and Edge, independent Core volumes, a separate Micro firmware and a restartable desktop. / Full 与 Edge 共用 UEFI 镜像，分别持有独立核心状态卷，配合独立 Micro 固件与可重启桌面。

**[Core continuity / 核心连续性](continuity/README.md)** · Linux operator lab for credential changes, process containment and read-only recovery. / Linux 实验验证凭证变化、受限进程与只读恢复。

**[Recover a confirmed comparison / 恢复已确认的设备比较](assistant/README.md)** · One optional UEFI image, three roles, a Micro receipt and an offline cold boot in QEMU. / 选配镜像在 QEMU 启动三种角色，核验 Micro 回执后单独离线冷启动。

**[Inference pilot / 推理调度原型](inference/README.md)** · An isolated HTTPS trial with an optional hardware-gated Rust classifier. It does not change guest networking or the default image. / 回环 HTTPS 联验可按硬件条件加测本地 Rust 分类器，来宾网络与默认镜像不变。

**[Shared UEFI image and guest networking / 共用 UEFI 镜像与来宾网络](fabric/README.md)** · An opt-in isolated experiment for three x86 guests and the Micro indicator. The offline PC boot path stays available. / 单独选择三台 x86 来宾和 Micro 指示器的隔离联验，保留原有离线 PC 启动路径。

<a id="core-lab"></a>
## 61–65 · Run the general Core checks / 复核通用 Core

[Architecture / 架构](../spec/adr/ADR-037-general-core.md) · [12 checks / 十二项核查](../docs/TRACEABILITY.md) · [Guest path / 来宾流程](assistant/CORE.md)

On a trusted Linux builder, start at the repository root as a regular user with the locked Rust dependencies cached. The [build check](../tools/verify_core_headless.py) copies the selected sources to a temporary workspace and builds Core and the CLI without default features. Leave `CARGO_TARGET_DIR` unset or point it to a separate absolute cache outside the checkout and output.

在受信 Linux 构建环境预先缓存锁定的 Rust 依赖，以普通账户从仓库根目录执行。[构建检查](../tools/verify_core_headless.py)将所选源码复制到临时工作区，关闭默认特性构建 Core 和命令行程序。`CARGO_TARGET_DIR` 可留空，或指定仓库与输出目录之外独立缓存的绝对路径。

```bash
out="$(mktemp -d /tmp/paos-core.XXXXXXXX)"
python3 -B tools/verify_core_headless.py --build "$out"
chmod 0500 "$out/paos"
python3 -B -m distribution.corelab.check "$out/paos"
cargo test --frozen -p paos-core --lib system::
```

The [CLI exercise](corelab/check.py) uses a new temporary database. Expect one successful claim and one successful reservation in separate races. Of 100 simulated units, 30 settle, 60 remain held after process loss and 10 are available. Check the Rust tests separately for overlapping callbacks and the [trusted in-process service](../crates/paos-core/src/system/host.rs). The CLI exercise alone cannot demonstrate process supervision or guest boot.

[命令行实验](corelab/check.py)使用新的临时数据库。两组竞争分别应有一次领取和一次预留成功。模拟额度共 100，已结算 30，进程丢失后仍预留 60，可用 10。另查 Rust 测试中的回调重叠和[受信进程内服务](../crates/paos-core/src/system/host.rs)。命令行实验本身无法验证进程监管或来宾启动。

For the image, follow the [assistant run guide](assistant/RUN.md) for a normal shutdown and a forced stop after commit. Set `NORMAL` and `CUT` to their respective recording directories. With the [evidence dependencies](assistant/EVIDENCE.md) and `/usr/bin/clang`, run the offline comparison in the same shell.

镜像验证按[助理运行指南](assistant/RUN.md)分别执行正常关机和提交后强停，将 `NORMAL` 和 `CUT` 指向对应的记录目录。准备[证据核验依赖](assistant/EVIDENCE.md)和 `/usr/bin/clang`，在同一终端离线比对。

```bash
PAOS_CORE_CLI="$out/paos" python3 -B -m unittest distribution.assistant.test_peer_core distribution.corelab.test_check distribution.corelab.test_profiles
python3 -B -m distribution.corelab.profiles "$out/paos" "$NORMAL" "$CUT"
```

[Profiles](corelab/PROFILES.md) verifies both recordings, then uses their observations for fresh local tasks and exercises the Micro state machine compiled for the host. This comparison omits the inference step. The recorded guest experiment covers the loopback classifier and emulated UART separately. Full covers Desktop and Server here. Edge executes authorized actions. Micro acknowledges one bounded output. Profile conformance remains unverified.

[分规格核查](corelab/PROFILES.md)验证两份记录，再用观测值创建本地任务，运行编译为宿主程序的 Micro 状态机。比对省略推理步骤。回环分类和仿真串口另由来宾实验记录覆盖。在此场景下，Full 承载桌面和服务器，Edge 执行获准动作，Micro 仅确认一次受限输出。运行规格符合性仍待验证。

## Separate accounts / 分账户

On each matching native runner, `bash distribution/qemu/build.sh --ci x86_64` or `bash distribution/qemu/build.sh --ci aarch64` adds one direct boot on a fresh 64 MiB ext4 disk. PID 1 fixes service UID 1101, allowed UID 1102 and other UID 1103. Both callers have GID 1200. Before and after the exercise, check socket directory/socket 2710/0620, private directory/database 0700/0600 and an actual EACCES read. No console commands select accounts. / 两种原生运行器各新增一次独立虚拟盘直启。初始化进程固定服务、获准及其他账户，两调用方同组。演示前后检查上述目录、套接字与数据库权限，并实际验证拒读。串口不能选账户。

Replay the serial checks with `python -B distribution/qemu/accounts.py ARCH EVIDENCE_DIR` beside the original inputs and target manifest. Expect wrong server PERMISSION_DENIED, wrong caller handshake UNAVAILABLE between successful calls, equal replay except its flag, one charge and completion, then REVOKED without a receipt. The handshake error alone cannot identify the cause. ADR-024 checks connection identity only. ADR-025 remains local. / 使用原始输入、目标清单和 accounts.log 复核。错误服务身份被拒，同组错误账户在两次成功调用之间握手失败。重放仅标志改变，扣额和完成各一次，撤权后拒绝且不返回回执。单独的握手错误无法证明原因，仅验证本地连接身份。

Only `--ci` compiles and tests the native Rust probe. The account boot appends the script and probe to a private initramfs copy. UID 1103 with GID 1200 must connect to the fixed socket, send nothing and get EOF on a one-byte read before a one-second monotonic deadline that starts before connect. The daemon allows two seconds for the handshake. Any byte, error or timeout fails. The verifier requires the current boot ID in that record, followed immediately by UID 1102's successful retry. Only the replay audit count may increase. Both receipts require exactly the simulated reading of 25.3 with unit `celsius`. / 仅在 CI 编译测试原生 Rust 探针，分账户脚本与探针仅追加到专用初始文件系统副本。指定账户与组必须连接固定套接字，不发送数据，连接前开始单调计时，读取一字节须在一秒届满前得到 EOF，早于服务端两秒握手时限。任何字节、错误或超时均失败。记录必须匹配本次启动标识，紧接获准账户重试成功，仅增加重放审计计数。两次回执须严格包含模拟值 25.3 和上述单位。

## Optional serial demonstration / 可选串口演示

Fixed commands / 固定命令 · [`system` `service` `task` `status`](#inspect-console) `call` `receipt` `revoke` [`due`](#due-console) [`cancel`](#cancel-console) `plan` `snap` `quit`

On a clean native Linux checkout with the build prerequisites below, use an ordinary account and a terminal. Run `bash distribution/qemu/build.sh --console`. This builds the normal image and directly boots its kernel and initramfs twice with one disposable 64 MiB ext4 disk. Each boot has 180 seconds. Wait for `PAOS_READY 65534` before each command. Input is case-sensitive with no echo or editing. Enter one word per line. Interactive `--console` uses a Docker TTY and CR-only Enter. Use a terminal that sends CR, without pasting line endings. Automated `--ci` uses a pipe and LF-only frames. The guest disables CR/LF translation. The other byte invalidates the entire frame. In particular, automated `call<CR>extra<LF>` and `revoke<CR><LF>` must each produce one rejection before the unchanged initial status. Both post-revocation errors must contain only the fixed code and message, boolean false retryability and a client correlation ID.

在干净的原生 Linux 检出中按下文准备构建条件，用普通账户在终端执行上述命令。构建正常镜像后，直接启动内核与初始文件系统两次，共用一块临时 64 MiB 虚拟盘。每次限时 180 秒。每条命令前等待上述提示。每行一个小写单词，无回显或编辑。交互模式使用 Docker 终端，仅以 CR 回车结束，请使用发送 CR 的终端，不粘贴换行。自动测试使用管道，仅以 LF 结束。来宾禁用回车换行转换，另一种字节使整帧无效。上述两条畸形命令应各拒绝一次，初始状态不变。撤权后两次错误只允许固定代码、固定消息、布尔值 false 重试标记及客户端关联编号。

1. Enter `task`, `unknown`, `receipt`, `call`, `status`, `quit` in order. Expect queued, rejected, missing, a fresh simulated receipt and one consumed call. The guest powers off and restarts automatically. / 依次输入，预期为排队、拒绝、暂无回执、首次模拟回执和一次扣额。关机后自动再次启动。
2. Enter `task`, `receipt`, `call`, `revoke`, `call`, `status`, `quit`. Expect success on the saved task, matching replays, revocation, REVOKED and consumed_calls=1. The container discards the disk. / 查看已成功的任务，核对相同回执，撤权后重试应被拒绝且仍只扣一次。退出后丢弃虚拟盘。

Before batch 6 the boots were scripted. The original call and receipt commands use the same fixed owner-local daemon route. Receipt inspection retries only a completed invocation and adds an audit event. Unknown words and extra arguments cannot invoke a method. No shell, application authentication or physical target. / 之前仅有脚本启动。原有调用与回执命令沿用同账户本地守护进程路径，查看回执仅重试已完成调用并增加审计事件。未知词及额外参数不会调用方法。无通用命令行、应用认证或实机操作。

### Optional two-boot plan check / 可选双启动计划检查

For the Batch 13 demo, insert `plan` immediately before the final `status` in **both** sequences above. You can still `quit` without running a plan. At UID 65534, only the exact word `plan` (hex `706c616e`) is accepted once per session. Try `plan extra` before it and repeat `plan` afterwards. Both probes must return `PAOS_REPLY rejected null` without changing state. The guest init selects the phase. The console accepts no plan file, path, identifiers, grant command or shell input.

第 13 批演示在上面**两次**启动的最后一条 `status` 前各插入一次 `plan`。也可跳过计划直接 `quit`。来宾以 UID 65534 运行，每次会话只接受一次完整小写单词 `plan`（十六进制 `706c616e`）。先试 `plan extra`，正常执行后再试一次 `plan`，两次探测都应返回 `PAOS_REPLY rejected null` 且状态不变。启动阶段由来宾初始化进程指定，串口不接收计划文件、路径、标识、授权命令或 shell 输入。

Expect one `PAOS_REPLY plan` JSON object per accepted command. On the same ext4 disk, step 2 must stop with `PERMISSION_DENIED` on boot one. Boot two must replay step 1 and charge only step 2. The separate `/state/paos/plan.db` should show one then two consumed calls. Each final `status` still shows one in `/state/paos/pilot.db`. See the [receipt checks](../docs/WP-030-LOCAL-PLANS.md#plan-console). Live evidence is pending on both architectures.

每次接受命令应返回一条带 JSON 对象的 `PAOS_REPLY plan`。共用同一块 ext4 盘，首次启动第二步应因 `PERMISSION_DENIED` 停止。再次启动应重放第一步，仅扣第二步。独立的 `/state/paos/plan.db` 累计扣额应从一次增至两次，两次末尾的 `status` 仍应显示 `/state/paos/pilot.db` 只扣一次。详见[回执核对](../docs/WP-030-LOCAL-PLANS.md#plan-console)。双架构实跑证据待 CI 验证。

### Batch 14 snapshot demo / 第 14 批快照演示

Run `bash distribution/qemu/build.sh --console` as above. Keep both command sequences through the last `call` and finish **each boot** with `plan`, `snap`, `status`, `quit`, waiting for readiness between words. The expected step 2 denial qualifies on boot one. Boot two requires successful resume. Expect one `PAOS_REPLY snap` object per boot. Check the [snapshot reports](../docs/WP-042-LOCAL-SNAPSHOT.md#snap-console) before discarding the disk. Both live and replayed Batch 14 console checks require both reports.

按上文运行演示命令，两次启动都保留到最后一次 `call`，然后依次输入 `plan`、`snap`、`status`、`quit`，每次等待就绪。首次计划在第二步按预期被拒后可导出，再次启动须先成功续跑。每次启动应收到一个 `PAOS_REPLY snap` 对象。丢弃虚拟盘前核对[快照报告](../docs/WP-042-LOCAL-SNAPSHOT.md#snap-console)。第 14 批实时和日志回放检查均需两份报告。

For a rejection test, try `snap` before `plan`, `snap extra` after the plan and `snap` again after a valid snapshot. Each probe must return `PAOS_REPLY rejected null` with unchanged state. Only exact lowercase `snap` (hex `736e6170`) is accepted once per boot at UID 65534. Malformed input, paths, arguments and shell commands are rejected.

拒绝测试可在计划前输入 `snap`，计划后输入 `snap extra`，成功导出后再输入一次 `snap`。三次探测均应返回 `PAOS_REPLY rejected null`，状态不变。UID 65534 每次启动只可执行一次完整小写单词 `snap`（十六进制 `736e6170`），拒绝畸形输入、路径、参数和命令行脚本。

Run `python -B -m unittest discover -s distribution/qemu` offline. Existing native CI runs `bash distribution/qemu/build.sh --ci "$PAOS_ARCH"` on x86_64 and aarch64. It sends real serial input through Docker stdin before the earlier suites. Replay new filtered console logs with `python3 -B distribution/qemu/console_driver.py "$arch" "$lab/evidence"`. The original verifier still accepts older archives without console logs. / 离线测试使用合成记录。双架构 CI 在原启动套件前通过容器标准输入发送真实串口命令。上述命令复核新增的过滤日志，旧归档仍由原验证器处理。

### Batch 15 offline resume check / 第 15 批离线续跑检查

From the repository root with Python and Bash, run the guest suite on the host. It uses a simulated CLI without booting QEMU.

在仓库根目录用 Python 和 Bash 运行主机端来宾测试。测试模拟命令行程序，不启动 QEMU。

```sh
python -B -m unittest discover -s distribution/qemu -p "test_guest*.py" -v
```

Compare the normal two boots above with a resume fixture that already has `complete.sqlite`. Expect only the `plan` reply, then a nonzero exit. Keep the files and [check the call trace](../docs/WP-042-LOCAL-SNAPSHOT.md#snap-collision) to verify that no export was attempted.

将上面的正常两次启动与预置 `complete.sqlite` 的续跑夹具对照。续跑时应仅收到 `plan` 回复，随后以非零状态退出。保留文件并[核对调用记录](../docs/WP-042-LOCAL-SNAPSHOT.md#snap-collision)，确认没有尝试导出。

<a id="due-console"></a>

### Batch 16 · Dispatch after reboot / 第 16 批 · 重启后派发

Run `bash distribution/qemu/build.sh --console` once. Follow the terminal rules above and enter each word separately. On **both boots**, insert `due` before `plan` in the snapshot demo. Keep the same disk until the second shutdown.

运行一次 `bash distribution/qemu/build.sh --console`，按上文终端规则逐词输入。在快照演示的**两次启动**中都在 `plan` 前加入 `due`，共用同一块盘直至第二次关机。

| Boot / 启动 | Input in order / 依次输入 | Expected `PAOS_REPLY due` / 预期结果 |
|---|---|---|
| `console-first` | `task` `unknown` `receipt` `call` `due` `plan` `snap` `status` `quit` | Stage two plans, run neither / 登记两项，均不执行 |
| `console-resume` | `task` `receipt` `call` `revoke` `call` `due` `plan` `snap` `status` `quit` | Run only `plan:due` once, retry empty, deny `plan:future` / 仅执行一次到期计划，重试为空，未到期计划仍被拒 |

At UID 65534 each boot accepts exactly one lowercase `due` (hex `647565`). The automated regression sends `due extra`, a NUL inside the word, `due`, then `due` again before the cancel probes. Only the third input may succeed. Each other input must return `PAOS_REPLY rejected null` without changing state. Check the [two replies](../docs/WP-030-LOCAL-PLANS.md#due-evidence) against `/state/paos/due.db` totals. The plan and snapshot checks remain separate and final pilot `status` still shows one consumed call per boot.

UID 65534 每次启动只接受一次完整小写 `due`（十六进制 `647565`）。自动回归在取消探测前依次发送 `due extra`、词中含 NUL 的命令、`due`、再次发送 `due`。仅第三条可成功，其余各条须返回 `PAOS_REPLY rejected null` 且不改变状态。按独立库 `/state/paos/due.db` 的计数[核对两次回复](../docs/WP-030-LOCAL-PLANS.md#due-evidence)。原计划与快照单独检查，两次末尾的试点 `status` 均应显示累计扣额一次。

Focused offline test / 离线专项测试 · `python -B -m unittest discover -s distribution/qemu -p test_due_evidence.py`

Require a nonzero test count. Live x86_64 and aarch64 QEMU checks remain pending in CI. / 测试数须大于零。两种架构的 QEMU 实跑均待 CI 验证。

<a id="cancel-console"></a>

### Batch 17 · Keep a canceled plan stopped / 第 17 批 · 重启后保留取消状态

Run `bash distribution/qemu/build.sh --console` once. Keep the same disposable disk for both boots. Wait for `PAOS_READY 65534` before each word. Enter `cancel` **once per boot**. The first command cancels twice internally. The second boot tests whether supplying the missing grant can restart the plan.

运行一次 `bash distribution/qemu/build.sh --console`，两次启动共用同一块临时盘。每输入一个词前等待 `PAOS_READY 65534`。**每次启动只输入一次** `cancel`。首次启动时该命令在内部取消两次，重启后检查补齐授权能否让计划重新执行。

| Boot / 启动 | Input in order / 依次输入 | Expected `PAOS_REPLY cancel` / 预期结果 |
|---|---|---|
| `console-first` | `task` `unknown` `receipt` `call` `due` `cancel` `plan` `snap` `status` `quit` | Step 2 denied, both cancellations succeed / 第二步被拒，两次取消均成功 |
| `console-resume` | `task` `receipt` `call` `revoke` `call` `due` `cancel` `plan` `snap` `status` `quit` | Empty due list, manual `CONFLICT`, one call total / 到期列表为空，手动续跑冲突，累计扣次一次 |

On both boots the driver sends `cancel extra`, a word with an embedded NUL, `cancel`, then `cancel` again immediately before the plan probes. Only the third input, exact lowercase `cancel` (hex `63616e63656c`), may succeed. Require `PAOS_REPLY rejected null` and unchanged state for each other input. Compare [both cancellation replies](../docs/WP-030-LOCAL-PLANS.md#cancel-evidence) from `/state/paos/cancel.db`. The final pilot `status` separately shows one consumed call.

两次启动时，驱动均在计划探测紧前依次发送 `cancel extra`、词中含 NUL 的命令、`cancel`、再次发送 `cancel`。仅第三条完整小写 `cancel`（十六进制 `63616e63656c`）可成功，其余各条均须返回 `PAOS_REPLY rejected null` 且状态不变。核对独立库 `/state/paos/cancel.db` 的[两次取消演示回复](../docs/WP-030-LOCAL-PLANS.md#cancel-evidence)。末尾的试点 `status` 单独统计，仍应仅扣一次。

Focused offline test / 离线专项测试 · `python -B -m unittest discover -s distribution/qemu -p test_cancel_evidence.py`

Require at least one test. Live x86_64 and aarch64 QEMU runs remain pending in CI. Physical hardware is outside this lab. / 测试数须大于零。x86_64 与 aarch64 的 QEMU 实跑均待 CI 验证，实机不在本实验范围内。

<a id="inspect-console"></a>

### Batch 18 · Inspect the guest / 第 18 批 · 查询来宾状态

G1/G6 · WP-030/060 · REQ-009/023/034/038/039/089–092 · ADR-021/028 · [Console guide / 控制台指南](../docs/V06-CONSOLE.md)

On each native Linux target (`x86_64`, `aarch64`), run `bash distribution/qemu/build.sh --console` once. On **both boots**, before the first `task` in the [Batch 17 table](#cancel-console), type the six lines below. Wait for `PAOS_READY 65534` before each line and press Enter (CR) after it.

在两种原生 Linux 目标上各运行一次上述命令。**每次启动**都在[第 17 批表格](#cancel-console)的首条 `task` 前逐行键入以下六行。每行输入前等待 `PAOS_READY 65534`，输入后按回车（CR）。

```text
status
system extra
system
serviceX
service
status
```

| Exact input / 完整输入 | Expected JSON after `PAOS_REPLY` and the command / 回复标记及命令后的预期 JSON |
|---|---|
| `system` | Guest / 来宾 · `arch`, `uid` (65534), `cpu_count` · RAM / 内存 (KiB) · `mem_total_kib`, `mem_available_kib` · `/state` (KiB) · `state_total_kib`, `state_available_kib` |
| `service` | Local `discover` registry metadata only. It cannot establish health or grant access. / 仅返回本地注册信息，不能证明服务健康或授予权限。 |
| `task` | `run:boot` should be queued on first boot and succeeded on resume after the first call. / 首次启动时排队，首次调用成功后重启应显示成功。 |
| `status` | Compare grant and revocation counts / 核对授权及撤权计数 · `grants`, `revoked_grants` |

Require `PAOS_REPLY rejected null` on lines 2 and 4. Compare the complete first and last status objects for equality within each boot. Continue with that boot’s row starting at `task`. Both new verbs are read-only. Existing commands can change pilot state, including audit records on receipt replay. After `revoke`, expect `revoked_grants` to reach 1. Treat replies as untrusted data in this local operator simulation. No shell or external dispatch.

第 2、4 行均须返回 `PAOS_REPLY rejected null`。每次启动内首尾两个状态对象须完全一致。随后从对应行的 `task` 继续。新增两条命令仅作只读查询。原命令可能改变试点状态，重放回执也会增加审计记录。撤权后预期 `revoked_grants` 为 1。本地可信操作者模拟中仍须将回复视为不可信数据，不提供通用命令行或外部派发。

Replay each new CI archive with `python -B distribution/qemu/console_driver.py ARCH EVIDENCE_DIR` using the matching architecture and directory containing both `console-first.log` and `console-resume.log`. Expect success, then failure on a copy with a truncated cancellation JSON reply. Host replay checks recorded data only. Live QEMU checks on both targets are pending. Physical hardware is out of scope.

用上述命令分别回放新版 CI 归档，填入对应架构和包含两份日志的证据目录。完整归档应通过，在副本中截断取消回复的 JSON 后应失败。主机回放仅核对记录。双架构 QEMU 实跑待验证，不涉及实机。

## Build a local QEMU ISO without booting a guest

On native x86_64 or aarch64 GNU/Linux, use a clean, reviewed checkout and an ordinary account with access to a local Docker engine of the same architecture through a Unix socket. Install the pinned Rust toolchain, a C compiler, glibc tools, util-linux (`setpriv`), Bash, Git, jq and Python 3.11+. From the repository root run

~~~sh
bash distribution/qemu/build.sh
~~~

The script derives the target and source revision locally. It prints a new private lab path under `TMPDIR` or `/tmp`. Choose an absolute, writable local directory that permits execution and Docker mounts. Spaces are supported. Avoid commas, double quotes and control characters. Fetching dependencies and building the pinned container require network access. ISO packaging uses a network-disabled container under the caller's UID, with all capabilities dropped. The builder uses an image ID without assigning a local tag.

After a successful exit, keep `images/paos-ARCH.iso`, `images/initramfs.cpio.gz` and `evidence/` together. Temporary compilation trees are removed on exit. Ignore partial outputs after a failure. To recheck the files, set `lab` to the printed directory and run

~~~sh
arch=$(uname -m)
python3 -B distribution/qemu/verify.py "$lab/evidence" "$arch" --build-only --iso "$lab/images/paos-$arch.iso"
~~~

`evidence/build-image.json` records the build stage with `guest_boot: not_run`. No VM or fault test runs in this mode. Use these experimental images in QEMU only. They have no physical installation or release approval.

The script rejects builder overrides via `BUILDX_BUILDER` or `BUILDKIT_HOST`. It rechecks the source revision and working tree before publishing the build record and at the end of the CI lab. The [partial boot check](../cts/README.md) reads the ISO, its kernel, initramfs and EFI regions and the adjacent initramfs again before replaying the archive. Keep the checkout unchanged throughout the experiment.

## Boot and recovery evidence

The builder uses [xorriso](https://manpages.debian.org/trixie/xorriso/xorriso.1.en.html) to extract `/boot/vmlinuz` and `/boot/initramfs.cpio.gz` by path from the finished primary ISO. It compares each file byte-for-byte with the boot input. The host uses `iso-payloads.txt` to hash those ISO regions independently. This recipe requires one contiguous extent per file. It rejects unexpected paths, lengths, overlaps and out-of-bounds reads. On x86_64 the overlap check reserves the entire BIOS boot image.

The `paos-lab-build-2` and `paos-lab-image-2` records bind these locations and SHA-256 digests to the EFI image, kernel release and external UEFI code and variable template. Each guest reports its kernel release, firmware mode and target digest. The UEFI hashes describe QEMU inputs, not measurements from a physical device. Archive replay checks recorded consistency without rereading the ISO. Legacy v1 archives support log replay only and explicitly lack embedded kernel and initramfs evidence. Regenerate the build to obtain v2 evidence.

The verifier compares the CLI, daemon and initramfs hashes from both builds with each other and checks the initramfs recorded at boot. Database upgrade tests also require the four ordered legacy and current payload records. Both current hashes must match the independently rebuilt files. The archived hashes document consistency only. They do not authenticate the publisher.

WP-060 exercises the Linux PILOT-001 mock on x86_64 and ARM64 QEMU guests. Each read-only ISO contains GRUB, an architecture-matched Debian cloud kernel and an initramfs with PAOS. The x86_64 ISO boots with BIOS or OVMF UEFI. The ARM64 ISO boots with AAVMF UEFI on QEMU's `virt` machine. BusyBox PID 1 mounts a separate virtual ext4 disk and starts PAOS commands under an ordinary guest account. The virtual machines have no network device. Secure Boot is disabled in the UEFI labs.

1. For each firmware path, the first boot creates the pilot database, issues one grant and records a simulated temperature receipt on its own virtual disk. The fixture stops PAOS and unmounts the disk before shutdown.
2. The second boot in each pair uses the same disk and a new kernel boot ID. It retrieves the original receipt without a second quota charge, revokes the grant and verifies the next attempt is denied. A host-side checker compares transcripts, confirms the firmware from GRUB and Linux and verifies the audit sequence.
3. A separate pair uses QEMU's direct Linux boot with a fresh disk and an abrupt virtual power cut after the first receipt. The guest signals the cut point with its daemon running and a nonempty SQLite WAL. The host kills the QEMU process with SIGKILL, waits for its exit and boots a new guest with the same disk. This guest uses a new private socket pathname, since a crashed process may leave the original socket behind.

WP-061 adds a separate x86_64 BIOS image for testing boot fallback. Its first entry, A, starts the pilot and records a completed invocation and revoked grant. In the write-interruption experiment, a guest booted in A receives a candidate via a read-only block device. It writes and flushes the first MiB to a temporary B filename on the boot-control disk. The host cuts VM power at that point, verifies the bytes match the candidate prefix, checks that no final B filename or trial request exists and compares the PAOS data disk byte-for-byte. With the same disks, A boots and reports the original invocation, quota and revocation.

For the separate trial tests, the host seeds the complete B payload and a one-time request on the ext2 control disk. GRUB clears the request there before booting B from that disk. Both slots use the same pilot build with distinct initramfs files. B injects a failure before mounting PAOS data. The host stops the guest, checks that no data-disk bytes changed and boots again with the same disks. The verifier requires GRUB to select A and the original grant to remain revoked.

After returning to A, the fixture retries B without the injected failure. B must read the prior invocation, preserve the single quota charge, deny the revoked grant and cleanly stop PAOS before confirming its slot on the control disk. The next boot selects B through the confirmation with the one-time request already consumed. The verifier checks the audit history, the preserved revocation and that this boot leaves the control disk unchanged.

The [QEMU workflow](../.github/workflows/qemu-boot.yml) runs the same build on each native runner. Its `--ci ARCH` extension adds the historical CLI and fault probes. A second isolated container mounts the images read-only and rechecks the kernel, firmware, ISO and initramfs before creating temporary virtual disks. The full verifier checks guest logs and the live ISO before writing `target-image.json`. Older archives without a standalone build summary remain replayable. CI uploads only evidence, including logs and checksums. The QEMU builder pins the multi-architecture Debian Trixie base image by index SHA-256 digest and resolves packages from the Debian snapshot `20261123T000000Z`. CI records the lock inputs and every installed container package version. Snapshot metadata and packages use HTTP because TLS certificate validation fails in the pinned builder; APT still verifies signed Debian Release metadata and package hashes. APT expiry checks are disabled only for these historical snapshots. Update the image digest and package snapshot together in a reviewed change. The host-provenance record captures the hosted runner OS/image identifiers and versions for Bash, Rust, C, libc, Git, Docker, Python, jq and setpriv. This pin and record do not freeze the hosted runner image.

The workflow compiles the locked PAOS binaries in two fresh Cargo target directories. It also rebuilds the initramfs, EFI FAT boot image and ISO in separate work directories, using the source commit time for both builds. It compares each pair byte-for-byte before booting and records both sets of checksums. The comparison uses the same resolved host and container packages for both builds.

The verifier checks the pinned xorriso report `iso-boot-catalog.txt` against the target. The x86_64 recipe requires BIOS followed by UEFI. ARM64 requires UEFI alone. It checks the boot flags, paths, load sizes and nonoverlapping ranges within the recorded ISO size. Both EFI checksums must come from the same workspace as the rebuilt ISO and agree. With `--iso` the verifier also hashes the embedded 4 MiB EFI image at the reported block address. The guest logs separately identify the firmware and target used at boot.

Replay the extracted CI evidence with `python -B distribution/qemu/verify.py EVIDENCE ARCH --database-upgrade --migration-cut --invocation-cut`, replacing `ARCH` with `x86_64` or `aarch64`. Replay checks the archived report, checksums, summary and logs without reading ISO bytes. Run synthetic rejection tests with `python -B -m unittest discover -s distribution/qemu`. These checks do not authenticate the archive or qualify physical hardware.

The [Linux pilot CI](../.github/workflows/ci.yml) builds the archived CLI at `5afe9c6` and creates a disposable `pilot-1` database on each architecture. The current daemon migrates it to `pilot-3`. The verifier compares historical rows and checks that the old CLI returns `VERSION_MISMATCH` for status, active replay, revoked invocation and revocation of a new grant without changing stored state. The current CLI revokes the new grant. The daemon verifies that the denial persists without a second charge.

With the historical staging directory, QEMU alternates historical and current initramfs images over one ext4 disk in four direct Linux boots. The first boot seeds a receipt and a revoked grant. The second migrates the database, replays the old receipt and creates a new one. The third checks that all four legacy operations are rejected. The current build on the final boot replays the new receipt, revokes the legacy grant and confirms denial. The verifier compares boot IDs, binary hashes, quota and audit continuity.

The migration power-cut case adds two boots after the historical seed. A test-only executable uses the same transaction preparation as the normal Core startup. It sees the new table inside the transaction, observes the old schema through another connection, then waits at the SQLite commit callback. The host stops QEMU while the callback is paused. On the next boot a read-only probe checks that the database still uses the old schema. The test then runs the ordinary migration and verifies the receipts, quota, revocation and audit. The probe is present only in the temporary initramfs used for the power-cut case.

The full-storage case fills a disposable ext4 disk as the PAOS operator until the guest reports no space left. With its prior receipt already committed, a second queued request must be rejected without a receipt or quota charge. The host cuts power after the failed reply. On reboot the guest deletes only the test filler, checks the original audit and receipt, then submits and replays the second request with one charge.

A separate reserve-enabled case initializes `ext4-reserve-v2` with a 64 KiB reserve, exhausts the guest ext4 volume during a queued invocation, and verifies that the request is rejected without changing its queue or quota state. QEMU is hard-stopped after PAOS has written the degraded marker and audit; the next guest boot confirms the degraded profile, recovers with a stable ID, and verifies that the prior receipt survives and the queued invocation completes once. The v2 profile also persists a write intent before each protected mutation and clears it in the same commit as that mutation. The disposable physical-ext4 regression injects failure of all other durable degradation signals and uses a fresh process to verify the surviving active intent blocks writes. Physical power-loss qualification remains open.

A second ext4 reserve case uses a test-only SQLite trigger to force a real 32 MiB write to hit ENOSPC after the invocation transaction has already written earlier rows. SQLite must roll the transaction back. PAOS releases its reserve, then the probe pauses at the exact point before writing the degraded marker or audit. The host kills the VM there. On reboot, the guest removes only its test pressure file, diagnoses the missing reserve, records degradation, recovers, and retries the same queued request once. This is an abrupt virtual-machine power cut at the reserve-release boundary; physical power-loss qualification remains separate.

A third pre-commit case fills ext4 during an invocation and cuts power before SQLite commits. The durable write intent remains active across the reboot, so a fresh process reports degraded and refuses writes even though the uncommitted invocation rows were rolled back. After removing only the fixture-owned filler, the operator recovery uses a fresh stable ID; it records degradation and recovery, clears the intent, and lets the queued call complete exactly once.

The invocation commit case uses the test-only probe on a separate disk. The ordinary Core invocation writes uncommitted WAL frames and waits in the SQLite commit callback. A read-only process checks that the run is still queued before the host cuts power. After reboot the verifier checks that the speculative rows vanished and existing audit records, receipt and quota survived. The authenticated local client then retries and replays the same invocation, with one new quota charge.

These runs cover parts of CTS-035 (REQ-035), CTS-038 (REQ-038 and REQ-039) and CTS-049 (REQ-045). The image write cut is before candidate publication. Signed admission, forbidden-version rejection, and interruption at later publication points still need evidence. Physical power-loss qualification remains open; QEMU does not establish hardware power-failure behavior. The container base image and package snapshot are now pinned. A distributable image, host-runner image pinning, physical power-loss evidence and security review remain open work under G6. [Signed update review](https://github.com/JayM0826/PAOS/pull/57)

---

# PAOS 独立启动实验

## 在本地构建 QEMU ISO，无需启动虚拟机

使用原生 x86_64 或 aarch64 GNU/Linux、已审阅且干净的检出目录和可通过 Unix 套接字访问同架构本地 Docker 引擎的普通账户。准备锁定版本的 Rust 工具链、C 编译器、glibc 工具、util-linux（`setpriv`）、Bash、Git、jq 和 Python 3.11 以上版本。在仓库根目录运行

~~~sh
bash distribution/qemu/build.sh
~~~

脚本从本地读取目标架构和源码提交，在 `TMPDIR` 或 `/tmp` 下新建私有实验目录并打印路径。请选择允许执行程序和 Docker 挂载的本地可写绝对路径。支持空格，请避开逗号、双引号和控制字符。获取依赖和构建锁定的容器环境需要联网。ISO 打包使用已禁用网络、移除全部能力且按调用者 UID 运行的容器。构建器直接使用镜像 ID，不设置本地标签。

命令成功退出后，一起保留 `images/paos-ARCH.iso`、`images/initramfs.cpio.gz` 和 `evidence/`。退出时自动清理临时编译目录。若构建失败，请勿使用残留产物。如需复核文件，将 `lab` 设为打印出的实验目录并运行

~~~sh
arch=$(uname -m)
python3 -B distribution/qemu/verify.py "$lab/evidence" "$arch" --build-only --iso "$lab/images/paos-$arch.iso"
~~~

`evidence/build-image.json` 记录构建阶段，标明 `guest_boot: not_run`。此模式不启动虚拟机或进行故障实验。镜像仅供 QEMU 实验，未经实机安装或发布批准。

脚本拒绝通过 `BUILDX_BUILDER` 或 `BUILDKIT_HOST` 覆盖构建器。在生成构建记录前和 CI 实验结束时复查源码提交与工作树。[启动局部检查](../cts/README.md)回放归档前还会重新读取 ISO、其中的内核、初始文件系统和 EFI 区域，以及同目录的初始文件系统。实验期间请保持检出内容不变。

## 启动与恢复证据

构建器使用 [xorriso](https://manpages.debian.org/trixie/xorriso/xorriso.1.en.html) 按路径从打包完成的主 ISO 提取 `/boot/vmlinuz` 和 `/boot/initramfs.cpio.gz`，分别与启动输入逐字节比较。宿主再依据 `iso-payloads.txt` 独立读取相应的 ISO 区间并计算摘要。该构建方案要求每个文件占用一段连续空间。路径或长度异常、区间重叠或越界均会被拒绝。x86_64 的重叠检查覆盖完整 BIOS 引导镜像。

`paos-lab-build-2` 和 `paos-lab-image-2` 记录将文件位置、SHA-256 摘要与 EFI 镜像、内核版本、外部 UEFI 固件代码和变量模板关联。来宾每次启动都报告内核版本、固件模式和目标摘要。UEFI 摘要描述 QEMU 输入，不能作为实机测量证据。归档回放核对记录的一致性，不重读 ISO。旧版 v1 只支持日志回放，并明确提示缺少内嵌内核和初始文件系统的证据。要获得 v2 证据需重新构建。

验证器逐项比较两次构建的命令行程序、后台和初始文件系统摘要，并核对启动时记录的初始文件系统。数据库升级测试还要求按顺序记录新旧版本的四个文件。当前版本的两项摘要都必须与独立重构建结果一致。归档摘要用于核对一致性，无法认证发布者身份。

WP-060 在 x86_64 和 ARM64 QEMU 虚拟机中运行 Linux PILOT-001 模拟试点。各架构的只读 ISO 均包含 GRUB、对应架构的 Debian 云内核及带有 PAOS 的 initramfs。x86_64 ISO 支持 BIOS 和 OVMF UEFI 启动。ARM64 ISO 在 QEMU `virt` 机型中通过 AAVMF UEFI 启动。BusyBox 作为 PID 1 挂载独立的 ext4 虚拟磁盘，再以虚拟机中的普通账户运行 PAOS 命令。虚拟机没有网络设备。UEFI 实验关闭 Secure Boot。

1. 两种固件各用独立的虚拟磁盘首次启动。实验创建试点数据库、签发一份授权，把模拟温度回执写入磁盘，然后停止 PAOS 并卸载磁盘。
2. 各组第二次启动复用该组的磁盘，读取新的内核启动 ID，取回原回执且配额只扣一次。撤销授权后，再次调用须被拒绝。宿主侧检查程序比对日志，核对 GRUB 和 Linux 检测到的固件类型及审计事件顺序。
3. 虚拟断电实验使用另一块空白磁盘，由 QEMU 直接加载 Linux。第一次收到回执后模拟突然断电。虚拟机在后台仍运行、SQLite WAL 非空时发出就绪信号。宿主用 SIGKILL 结束 QEMU 进程，等待进程退出，再复用同一磁盘启动虚拟机。恢复时使用新的私有套接字路径，因为异常退出可能留下原路径。

WP-061 使用单独的 x86_64 BIOS 镜像测试启动回滚。A 槽启动后保存一次成功调用及撤权记录。写入中断实验在 A 启动的虚拟机内通过只读块设备接收候选镜像，把开头 1 MiB 写入启动控制盘上的 B 槽临时文件并刷盘。宿主此时切断虚拟机电源，核对落盘字节与候选镜像开头一致、正式 B 文件及试启动请求均不存在，且 PAOS 数据盘字节不变。复用原磁盘启动 A，核对原调用、配额和撤权。

独立的试启动实验由宿主把完整 B 镜像及一次性请求写入 ext2 启动控制盘。GRUB 在从该盘启动 B 前先清除请求。两槽使用同一版本的原型及各自的 initramfs。B 在挂载 PAOS 数据盘之前注入故障。宿主停止虚拟机，核对数据盘字节未变，再用原来的磁盘启动。校验程序核对 GRUB 回到 A，并确认原授权仍处于撤销状态。

回到 A 后，实验去掉故障注入，再试启动 B。B 必须读回原调用、保持一次配额扣减、拒绝已撤销的授权，并在 PAOS 正常退出后才在控制盘上确认启动槽。下一次启动时，一次性请求已清除，GRUB 根据确认标记直接选择 B。校验程序核对审计历史、撤权状态，并检查本次默认启动未改动控制盘。

[QEMU 工作流](../.github/workflows/qemu-boot.yml) 在两种原生架构上执行同一构建过程。`--ci ARCH` 额外构建历史版程序和故障探针。第二个隔离容器只读挂载镜像，先复核内核、固件、ISO 与初始文件系统，再创建临时虚拟磁盘。完整校验器核对来宾日志和现场 ISO 后才写入 `target-image.json`。没有独立构建摘要的旧归档仍可回放。CI 只上传日志和校验和等证据。QEMU 构建器按多架构索引 SHA-256 摘要固定 Debian Trixie 基础镜像，并从 Debian 快照 `20261123T000000Z` 解析软件包。CI 会保存锁定输入和全部已安装容器软件包版本。由于固定构建器中的 TLS 证书校验失败，快照元数据和软件包使用 HTTP 传输；APT 仍会验证已签名的 Debian Release 元数据和软件包哈希。仅对这些历史快照关闭 APT 元数据过期检查。更新时须在同一评审变更中同时修改镜像摘要和软件包快照。宿主环境记录会保存托管 runner 的操作系统/镜像标识，以及 Bash、Rust、C、libc、Git、Docker、Python、jq 和 setpriv 版本。此锁定及记录均不会冻结托管 runner 镜像。

工作流在两个新建的 Cargo 目标目录分别编译锁定依赖的 PAOS 程序，再用两个独立工作目录生成 initramfs、EFI FAT 引导镜像和完整 ISO，均使用源码提交时间。启动前逐字节比对每一对文件，并保存两组校验和。两次构建使用同一组已解析的宿主机和容器软件包。

校验器将固定版本 xorriso 生成的 `iso-boot-catalog.txt` 与目标声明核对。x86_64 须依次包含 BIOS 和 UEFI，ARM64 只包含 UEFI。校验内容包括可启动标记、路径、加载大小，以及加载区间是否重叠或超出记录的 ISO 大小。两次 EFI 构建摘要须一致，且与重建 ISO 位于同一构建工作目录。提供 `--iso` 时还会按报告的块地址读取并核对镜像中 4 MiB EFI 数据的摘要。来宾日志另行核对实际启动使用的固件和目标。

解压 CI 证据后运行 `python -B distribution/qemu/verify.py EVIDENCE ARCH --database-upgrade --migration-cut --invocation-cut`，将 `EVIDENCE` 替换为证据目录，`ARCH` 替换为 `x86_64` 或 `aarch64`。回放仅核对归档的报告、校验和、摘要与日志，不读取 ISO 字节。运行 `python -B -m unittest discover -s distribution/qemu` 可复测合成反例。这些检查无法认证归档来源，也不构成实机验收。

[Linux 试点 CI](../.github/workflows/ci.yml) 在两个架构上从 `5afe9c6` 编译旧版 CLI，创建临时 `pilot-1` 数据库。当前后台将其迁移至 `pilot-3`。校验程序比较历史记录，并确认旧版查询状态、重放有效调用、执行已撤权调用和撤销新授权时均返回 `VERSION_MISMATCH`，库中状态不变。当前 CLI 撤销新授权，后台确认拒绝有效且不重复扣减配额。

传入历史版构建目录后，QEMU 在同一块 ext4 数据盘上交替使用新旧 initramfs，直接启动 Linux 四次。首次写入回执和已撤销授权。第二次迁移数据库、重放旧回执并生成新回执。第三次验证旧版四项操作均被拒绝。最后由当前版本重放新回执、撤销旧授权并确认拒绝。校验程序核对启动 ID、程序摘要、配额和审计连续性。

迁移断电实验在旧版首次启动之后增加两次启动。测试程序沿用 Core 正常启动时的事务准备逻辑，在事务内看到新表，同时通过另一条连接确认外部仍只能看到旧结构，随后在 SQLite 提交回调暂停。宿主此时切断虚拟电源。下一次启动用只读查询确认数据库仍是旧结构，再执行正常迁移并核对回执、配额、撤权和审计。探针仅包含在断电实验的临时 initramfs 中。

满盘实验用试点操作者账号写满一块独立的 ext4 测试磁盘，直到虚拟机明确报告空间耗尽。首笔回执已提交。第二笔排队请求须在没有回执或扣额的情况下被拒绝，随后宿主切断虚拟电源。重启后只删除实验生成的填充文件，先核对历史审计与回执，再用同一标识重试并重放第二笔请求，确认只扣一次配额。

另一个启用预留的测试以 64 KiB 容量初始化 `ext4-reserve-v2`，在排队调用期间写满虚拟磁盘，并确认请求被拒绝且队列/配额不变。PAOS 写入降级标记和审计后，QEMU 被强制终止；重启后确认降级状态，使用稳定 ID 恢复，并核对原回执保留、排队调用只完成一次。v2 配置还会在每次受保护写入前持久化写入意图，并在同一提交中清除。一次性物理 ext4 回归会注入其他持久降级信号全部失败，并启动新进程确认剩余的 active 意图仍会拒绝写入。实物断电资格验证仍待完成。

第二个 ext4 预留测试通过仅用于测试的 SQLite 触发器，在一次调用事务已经写入前序数据后，再强制执行真实的 32 MiB 写入并遭遇 ENOSPC。SQLite 必须回滚整笔事务。PAOS 释放预留文件后，测试探针会精确停在写入降级标记和审计之前，宿主随即强制关闭虚拟机。下次启动只删除实验填充文件，诊断预留缺失、记录降级、完成恢复，再用同一请求重试一次。这是虚拟机在释放预留这一边界的突然断电测试；实物断电验证仍需单独完成。

第三个提交前测试在调用期间写满 ext4，并在 SQLite 提交之前切断电源。持久写入意图在重启后仍保持 active，因此新进程会报告降级并拒绝写入，即使未提交的调用记录已回滚。仅清除夹具生成的填充文件后，操作者使用新的稳定 ID 恢复；恢复流程记录降级和恢复、清除意图，并让排队调用只完成一次。

调用提交实验使用另一块磁盘和仅供测试的探针。Core 沿用原调用逻辑写入未提交的预写日志，并在 SQLite 提交回调暂停。宿主断电前通过只读进程确认任务仍在排队。重启后核对未提交记录已回滚、既有审计及回执和配额仍在。随后本机认证客户端以同一标识重试和重放，只新增一次配额扣减。

这些实验覆盖 CTS-035（REQ-035）、CTS-038（REQ-038、REQ-039）和 CTS-049（REQ-045）的一部分。镜像写入断电点设在候选镜像发布之前。签名准入、拒绝禁用版本及候选发布后续阶段中断仍需验证。QEMU 无法证明硬件实物断电时的行为，实物断电资格验证仍待完成。容器基础镜像与软件包快照现已固定。可分发镜像、宿主 runner 镜像固定、实物断电证据及安全审查仍属于 G6 后续工作。[签名更新评审](https://github.com/JayM0826/PAOS/pull/57)
