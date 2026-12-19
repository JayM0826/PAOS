# PAOS v0.6 Alpha · Guest inspection / 来宾系统查询

Batch 18 · G1/G6 · WP-030/060 · REQ-009/023/034/038/039/089–092 · ADR-021/028

## Keyboard walkthrough / 键盘操作

On each prepared native Linux target (`x86_64`, `aarch64`), run `bash distribution/qemu/build.sh --console` as an ordinary user from the repository root in the [QEMU lab](../distribution/README.md). Two boots share one disposable disk. Wait for `PAOS_READY 65534` before every line. Type exactly and press Enter (CR only). There is no echo or editing. Do not paste line endings.

在已准备好的两种原生 Linux 目标上，以普通用户在仓库根目录运行上述命令。两次启动共用一块临时虚拟盘。每行都等到就绪提示再逐字输入，按回车结束（仅 CR）。无回显，不能编辑，请勿粘贴换行符。

On **each boot**, enter `task`, type these six lines, then enter `task` again. The two malformed lines are deliberate.

**每次启动**先输入 `task`，再依次输入以下六行，最后再输入 `task`。其中两行用于测试拒绝行为。

```text
status
system extra
system
serviceX
service
status
```

| Input / 输入 | Expected result / 预期结果 |
| --- | --- |
| `status` | Compare the complete JSON before and after, including `grants`, `revoked_grants`, `consumed_calls` and `audit_records`. All must match within the boot. / 同一次启动内，前后完整 JSON 必须相同，包括授权、撤权、扣额和审计计数。 |
| `system extra`, `serviceX` | One `PAOS_REPLY rejected null` each. The original verbs take no arguments and are at most seven bytes long. Reject NUL, suffixes and oversized frames. / 各拒绝一次。原有命令不带参数，最长七字节，含空字节、后缀或超长的帧均须拒绝。 |
| `system` | New `PAOS_REPLY system` reports guest resources. Match `arch` to the target, `uid` to 65534 and `cpu_count` to at least one guest CPU. / 新增来宾资源查询。架构须匹配目标，用户编号为 65534，来宾处理器数至少为一。 |
| `service` | New `PAOS_REPLY service` exposes local `discover` registry metadata. Expect `LOCAL_SIMULATION_ONLY` and `cap:mock-temperature` version `1.0.0` from `principal:mock-sensor` in `domain:demo`. / 新增本地注册表查询，应显示上述模拟模式、能力、版本、提供者和域。 |

Read `mem_total_kib` and `mem_available_kib` as guest RAM, `state_total_kib` and `state_available_kib` as guest `/state` filesystem space. All four are integer KiB (1 KiB = 1024 bytes). Totals must be positive and available space may be zero. Reject missing or invalid readings.

前两项为来宾内存总量和可用量，后两项为来宾 `/state` 文件系统总量和可用量。四项均以整数 KiB 表示，总量必须为正，可用量可为零。读数缺失或无效时判为失败。

1. **First boot / 首次启动** · Both `task` replies must show `run:boot` queued with no invocation. Now enter `call`, `status`, `quit` to save one simulated call and restart. / 两次查询均应显示任务排队且尚无调用。检查结束后依次输入这三条命令，保存一次模拟调用并重启。
2. **Resume / 再次启动** · Both replies must show `run:boot` and `inv:boot` succeeded. Check one consumed call and zero revoked grants. Enter `revoke`, `call`, `status`, `quit`. Expect `REVOKED`, one revoked grant and still one consumed call. / 两次均应显示执行和调用成功，已扣一次，撤权数为零。再依次输入这四条命令，预期撤权后拒绝调用，撤权数变为一，扣额仍为一次。

Only the new probes are read-only additions. The existing `call` and `revoke` steps deliberately change pilot state. This fixed console trusts a local operator. UID identifies the guest process only. Treat replies as untrusted. Discovery proves neither service health nor permission to invoke. No shell, authenticated application identity, host measurements or physical hardware checks.

新增查询均为只读。原有的调用和撤权步骤会主动改变试点状态。固定命令控制台信任本地操作者，UID 仅标识来宾进程。回复按不可信数据处理，发现服务不能证明服务健康或具有调用权限。无通用命令行或应用身份认证，不测量宿主机或验证实机。

## Optional CPU intent diagnostic / 可选 CPU 意图诊断

Batch 19 · G3/G6 · WP-031/033A/060 · REQ-094–096 · ADR-021/028/029 · [Inference / 推理](V06-INFERENCE.md)

On both boots of each QEMU target (`x86_64`, `aarch64`), try these held-out examples before `quit`. Compare `status` immediately before and after the sequence. Expect identical state and no dispatch, even for a recognized label.

在两种 QEMU 目标的首次和再次启动中，均可在 `quit` 前试用以下留出样例。紧接这组测试前后各执行一次 `status`，预期状态完全一致，即使识别出意图也不派发。

| Input / 输入 | Expected reply / 预期回复 |
| --- | --- |
| `ask show memory usage` | `PAOS_REPLY intent` · `label=system` |
| `ask 查看任务进度` | `PAOS_REPLY intent` · `label=task` |
| `ask list registered services` | `PAOS_REPLY intent` · `label=service` |
| `ask` + one space / 加一个空格 | `PAOS_REPLY rejected null` |

After the literal prefix `ask `, send 1–96 UTF-8 bytes. Also expect rejection for whitespace alone, control characters (including NUL), invalid UTF-8 or 97 bytes. Use public samples only. Serial capture can reveal input even though the console and JSON do not echo it. The guest passes lowercase hex to `paos intent-hex` on stdin, ending at EOF without a newline. Hex provides no confidentiality.

固定前缀 `ask ` 后接 1–96 字节的 UTF-8 文本。全空白、控制字符（含 NUL）、无效 UTF-8 或 97 字节的输入也应被拒绝。控制台和 JSON 都不回显原文，但串口抓取可暴露输入，请只用公开样例。来宾通过标准输入把小写十六进制文本传给 `paos intent-hex`，以 EOF 结束，不加换行。十六进制编码无法保密。

The in-process CPU model learns from embedded labeled samples. Its `LOCAL_INTENT` JSON reports `profile=context`, `elapsed_us` and an 8192 KiB budget and scratch estimate (`budget_kib`, `estimated_kib`). The estimate does not measure RAM usage. The two-second timeout is cooperative. Insufficient evidence can yield `unknown` successfully. Cancellation, an unavailable model or insufficient budget must fail without dispatch. Predictions cannot authorize actions, invoke services or generate answers. These checks establish no production rating or gate result.

进程内 CPU 模型使用内置标注样本训练。`LOCAL_INTENT` 回复报告配置 `context`、耗时（微秒）、预算和临时内存估算值（均为 8192 KiB）。估算值不代表实测内存用量。两秒超时采用协作式停止。证据不足时可成功返回 `unknown`。取消、模型不可用或预算不足时必须失败且不派发。预测不能授权、调用服务或生成回答。这些检查不构成生产评级或门禁结论。

## Rated local routing / 按评分选择本地模型

Batch 20 · G3/G5/G6 · WP-033A/B/053A/060 · REQ-031/034/094–105 · ADR-029 · [Routing / 路由](V06-ROUTING.md)

On both boots of each QEMU target (`x86_64`, `aarch64`), try these lines after the `ask` examples. Keep the same public input and 1–96 UTF-8 byte limits. Compare `status` before and after. It should be unchanged.

在两种 QEMU 目标的两次启动中，均在 `ask` 示例后逐行输入以下内容。仍只用公开样例，正文限 1–96 个 UTF-8 字节。前后两次 `status` 结果应一致。

| Input / 输入 | Expected reply / 预期回复 |
| --- | --- |
| `route show memory usage` | `PAOS_REPLY route` · `budget_kib=8192` · `reason=ELIGIBLE` · `dispatches=1` · `result.label=system` |
| `limit show memory usage` | `PAOS_REPLY route` · `budget_kib=1024` · `reason=NO_MATCH` · `dispatches=0` |
| `route` + one space / 加一个空格 | `PAOS_REPLY rejected null` |

Both valid replies must report `mode=LOCAL_ROUTE`, `operation=standard` and `charge=0`. Check the built-in requirements with `paos intent-manifest` on the host. After local permission and budget checks, `paos route-standard` scores both profiles on the same held-out bilingual `status-v1` examples. Check `compact_score` and `context_score` against the 50% minimum. Prefer eligible `compact` (4096 KiB), then eligible `context` (8192 KiB). Verify that `selected` matches `result.profile`.

两条有效回复均须报告上述模式、操作和零费用。可在宿主机用 `paos intent-manifest` 查看内置要求。通过本地权限和预算检查后，`paos route-standard` 用同一组双语留出样例按 `status-v1` 实测两种配置的准确率。核对两项得分是否达到 50%，优先选合格的 `compact`（4096 KiB），其次选合格的 `context`（8192 KiB）。所选配置须与结果中的配置一致。

`paos route-limited` falls below both budgets and skips scoring. Whenever neither profile qualifies, require no scores or result in the refusal and no fallback to `ask`. Dispatch counts cover classification of the user's input only. Scores and predictions confer no authority. This local pilot performs no external action or certified rating.

`paos route-limited` 的预算低于两种配置的需求，跳过评分。只要两者均不合格，拒绝回复就不得包含评分或分类结果，也不得回退到 `ask`。派发次数仅统计对用户输入的分类。评分和预测均不授予权限。本地试点不执行外部操作，也不提供认证评级。

## Offline regression and replay / 离线回归与回放

Run host fixtures from the repository root. For each target separately, set `arch` to its exact name and `lab` to its extracted lab directory. Replay the matching automated `--ci` evidence pair (`console-first.log`, `console-resume.log`) with the original target files.

在仓库根目录运行主机夹具测试。分别将 `arch` 设为目标架构名，`lab` 设为对应实验目录，保留原始目标文件，使用自动测试生成的上述两份日志回放。

```sh
python -B -m unittest discover -s distribution/qemu -p test_console.py
python3 -B distribution/qemu/console_driver.py "$arch" "$lab/evidence"
```

Automation uses LF only and starts both sessions with exactly the six lines above, then the original dialogue. The four accepted payloads must preserve the original initial status. Expect distinct boot IDs and `PASS` for the selected target. As a negative regression, replay a disposable copy with the cancellation reply truncated. Require failure even if the final counters match. Keep the original archive intact.

自动测试仅用 LF，两次启动都先执行上述六行，再进入原有流程。四份有效载荷中的前后状态均须与原流程初始状态一致。两次启动标识应不同，回放应显示对应目标通过。负向回归只在临时副本中截断取消回复后回放，即使最终计数一致也必须失败。保留原归档。

These are expected outcomes. Host fixtures and QEMU runs require separate evidence. No physical result, gate advancement or CTS claim. / 以上为预期结果。主机夹具与模拟器需分别取证，未验证实机，不推进关卡或系统验收状态。
