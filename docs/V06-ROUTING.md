# Rated local intent routing / 按评分选择本地意图分类配置

Batches 20–22 · G3/G5/G6 · WP-033A/B, WP-053A, WP-060 · REQ-031/034/094–105 · ADR-021/027/[029](../spec/adr/ADR-029-intelligence.md)

The trusted local operator asks a built-in service to classify text. Even when the label is `system`, the service neither reads memory usage nor performs the requested action. The optional CPU classifier runs in process. Boot and removable hardware profiles remain independent.

可信本地操作者请求内置服务对文本分类。即使标签为 `system`，服务也不会读取内存用量或执行所述操作。可选 CPU 分类器在进程内运行，启动和可移除的硬件配置均不依赖它。

## Host regression checks / 主机回归检查

After integration, use the lab `paos` on a POSIX host. The frame encodes “show memory usage”. Send 2–192 lowercase hex digits in pairs on stdin, then EOF without a newline. Decoded UTF-8 must occupy 1–96 bytes, contain no control characters and include some non-whitespace.

集成后在 POSIX 主机使用实验版 `paos`。示例帧表示“show memory usage”。通过标准输入发送 2–192 位成对的小写十六进制数字，不加换行即结束输入。解码后的 UTF-8 文本须占 1–96 字节，无控制字符且不能全为空白。

```sh
paos intent-manifest
frame=73686f77206d656d6f7279207573616765
printf '%s' "$frame" | paos route-standard
printf '%s' "$frame" | paos route-precise
printf '%s' "$frame" | paos route-limited
printf '%s' 61f | paos route-standard
```

Check the immutable manifest for `paos.local.intent` version `1.0.0`, capability `intent.classify`, `local_only=true` and `charge=0`. Its `operations` and `tiers` come from the same constants used by [placement](../crates/paos-cli/src/placement.rs). With both scores at 100, expect the following.

核对只读清单中的服务 `paos.local.intent`、版本 `1.0.0`、能力 `intent.classify`、`local_only=true` 和 `charge=0`。清单的操作和配置与选择逻辑共用常量。两项评分均为 100 时，预期如下。

| Command / 命令 | Operation / 操作 | KiB | Reason / 原因 | Profile · label / 配置 · 标签 | Dispatches / 派发次数 |
|---|---|---:|---|---|---:|
| `route-standard` | standard | 8192 | ELIGIBLE | compact · system | 1 |
| `route-precise` | precise | 8192 | ELIGIBLE | context · system | 1 |
| `route-limited` | standard | 1024 | NO_MATCH | — | 0 |

The final odd-length frame must be rejected before scoring. Never retry a refusal via [diagnostic](V06-INFERENCE.md) `ask` or `intent-hex`.

最后一帧位数为奇数，必须在评分前拒绝。拒绝后不得改用[诊断入口](V06-INFERENCE.md) `ask` 或 `intent-hex` 重试。

## Lab consoles from batch 22 / 第 22 批起的实验控制台

On first boot and resume of each [QEMU console](V06-CONSOLE.md) (x86_64 and aarch64), enter the following plain text commands. Compare the `PAOS_REPLY route` records with the three rows above in order. The `precise` command invokes only `route-precise`. Even a perfect compact score cannot replace the context profile.

在 x86_64 和 aarch64 的 [QEMU 控制台](V06-CONSOLE.md)首启和恢复时分别输入以下明文命令，依次对照上表三行检查 `PAOS_REPLY route`。精确命令只调用 `route-precise`，即使 compact 满分也不能替代 context。

```text
route show memory usage
precise show memory usage
limit show memory usage
```

The [serial driver](../distribution/qemu/console_driver.py) also sends `查看任务进度` with 78 trailing ASCII spaces (96 UTF-8 bytes) and expects `context` and `task`. The prefix and delimiter are separate from the payload. Appending one byte to that payload, sending an empty payload or including NUL must produce `PAOS_REPLY rejected null`. The console drains the entire frame before reading the next command. The 1024 KiB refusal remains a structured `NO_MATCH` with no dispatch.

[串口驱动](../distribution/qemu/console_driver.py)还会在“查看任务进度”后补 78 个 ASCII 空格，正文正好占 96 个 UTF-8 字节，应返回 `context` 和 `task`。命令前缀与结束符不计入正文。再加一个字节、发送空正文或夹入 NUL 都应收到 `PAOS_REPLY rejected null`。控制台读完整帧后才处理下一条命令。1024 KiB 预算不足时仍返回结构化的 `NO_MATCH`，派发次数为零。

Replay the complete first and resumed logs with their matching target and kernel inputs. Both profiles must have consistent `status-v1` scores across all successful requests and boots. Inference timings may vary. The two entries of `precise_dispatches` count dispatches for the English and 96-byte Chinese probes respectively on each boot. Only use `--legacy` for archives created before batch 22. These contain no evidence of precise routing.

离线回放需要首启和恢复的完整日志、匹配的目标清单与内核输入。两种配置的 `status-v1` 评分在两次启动的所有成功请求间应保持一致，推理耗时可以变化。`precise_dispatches` 的两个值分别是每次启动中英文短句与 96 字节中文探针的派发次数。只有第 22 批以前的旧归档才使用 `--legacy`，其结果不包含精确路由证据。

```sh
python -B distribution/qemu/route_audit.py x86_64 evidence/x86_64
python -B distribution/qemu/route_audit.py aarch64 evidence/aarch64
python -B distribution/qemu/route_audit.py --legacy x86_64 archived/x86_64
```

## Reproduce the choice / 复核选择

From the integrated workspace with cached dependencies, run the focused tests. / 集成后在已缓存依赖的工作区根目录运行专项测试。

```sh
cargo test -p paos-cli --locked --offline rating::tests:: -- --nocapture
cargo test -p paos-cli --locked --offline placement::tests::
cargo test -p paos-cli --locked --offline route::tests::
python -B -m unittest discover -s distribution/qemu -p 'test_guest_route.py'
python -B -m unittest discover -s distribution/qemu -p 'test_console.py'
python -B -m unittest discover -s distribution/qemu -p 'test_route_audit.py'
```

1. [Routing](../crates/paos-cli/src/route.rs) rejects denied access (`DENIED`), unknown operations or invalid text (`INVALID`) and cancellation (`CANCELED`). Below 4096 KiB a valid request returns `NO_MATCH` before model work.
2. [Rating](../crates/paos-cli/src/rating.rs) freshly runs each profile through `model::predict` with `corpus::TRAIN` on six fixed, disjoint `status-v1` probes, one per English/Chinese and system/service/task combination. The request never supplies evaluation data. Round 100 × correct / 6 down and count abstentions as misses. Unsupported profiles return `UNAVAILABLE`. Evaluation calls do not count as user dispatches.
3. Reject scores outside 0–100. Filter by estimate (compact 4096 KiB, context 8192 KiB) and operation. Standard requires ≥50 and prefers compact even if context scores higher. Precise requires ≥66 and context features. Rank survivors by ascending priority then profile name. Recheck eligibility and cancellation just before inference. Errors stop routing.

1. 路由先检查权限（`DENIED`）、操作名和文本（`INVALID`）及取消状态（`CANCELED`）。有效请求的预算低于 4096 KiB 时，在模型运行前返回 `NO_MATCH`。
2. 每次评分用 `corpus::TRAIN` 和 `model::predict` 分别实测两种配置。`status-v1` 的六条固定样本与训练集无交集，覆盖中英文与系统、服务、任务三类的每种组合。请求文本不参与组建评测集。正确数乘 100 再除以 6，向下取整，弃答计错。未知配置返回 `UNAVAILABLE`。评测调用不计入用户派发次数。
3. 拒绝超出 0–100 的评分。先按估算值（compact 4096 KiB，context 8192 KiB）和操作筛选。standard 要求至少 50 分，即使 context 得分更高也优先选合格的 compact。precise 要求至少 66 分且具备上下文特征。按优先级数值升序排列，同级按配置名字典序选择。推理前再次检查资格和取消状态，遇错即停。

## Read the decision / 解读决策

Every normal decision contains only the following common fields plus success details when eligible. / 正常决策均含以下公共字段，仅成功时附加详情。

```json
{"mode":"LOCAL_ROUTE","operation":"standard","reason":"NO_MATCH","dispatches":0,"charge":0,"budget_kib":1024}
```

An empty eligible set gives the same six fields even after scoring. For `ELIGIBLE`, compare `standard` (`status-v1`), `compact_score`, `context_score` and `selected` with the manifest. In `result`, check `mode=LOCAL_INTENT`, matching `profile` and `budget_kib`, tier `estimated_kib`, `label` and inference-only `elapsed_us`. Estimates do not measure peak memory. Neither reply echoes text or writes a database audit entry.

评分后若无合格配置，也只返回这六个字段。若为 `ELIGIBLE`，对照清单核验评测标准 `standard`（`status-v1`）、两项评分和 `selected`。在 `result` 中检查 `mode=LOCAL_INTENT`、与外层一致的配置和预算、对应档位估算值、标签及仅计推理的微秒耗时。估算值不代表实测内存峰值。两类回执均不回显原文，也不写数据库审计记录。

### Batch 20 observations before the new probes / 新探针加入前的第 20 批实测

For the same `show memory usage` input, `status-v1` measured 6/6 for each configuration. Six probes yield whole percentages 0, 16, 33, 50, 66, 83 or 100 after rounding down. Both ratings must belong to that set. The results below cover two runs on Windows and the first and resumed boot on each QEMU target. Each cell reports the per-request result on both attempts. Every successful inference classified the input as `system`. All charges were zero.

使用相同的 `show memory usage` 输入，两个配置在 `status-v1` 中均答对 6/6。六条探针的正确率向下取整后只有 0、16、33、50、66、83 或 100，回放时两个评分都须落在该集合内。下表记录 Windows 两次运行及每种 QEMU 架构首次与恢复启动的单次请求结果，两轮一致。成功推理均分类为 `system`，所有请求扣费为零。

| Target / 目标 | Standard 8192 KiB / 标准 | Precise 8192 KiB / 精确 | Limited 1024 KiB / 受限 |
| --- | --- | --- | --- |
| Windows x86_64 CLI | `compact` × 1 | `context` × 1 | `NO_MATCH` × 0 |
| QEMU x86_64 | `compact` × 1 | Not probed / 未探测 | `NO_MATCH` × 0 |
| QEMU aarch64 | `compact` × 1 | Not probed / 未探测 | `NO_MATCH` × 0 |

Counts refer to user inference dispatches. The restricted path refuses before scoring. The Windows offline debug build and [QEMU verification run](https://github.com/JayM0826/PAOS/actions/runs/50458868861) used `043b9581ba290f825ed21b142d23924fb386cd08`. Archives `17298152720` (x86_64) and `17298012023` (aarch64) passed digest verification and replay with the tightened verifier. The subsequent correction changed only archive checks, tests and documentation. Physical hardware remains untested.

次数仅统计用户推理派发，受限路径在评分前即拒绝。Windows 离线调试构建和[双架构虚拟机验证](https://github.com/JayM0826/PAOS/actions/runs/50458868861)均使用 `043b9581ba290f825ed21b142d23924fb386cd08`。归档 `17298152720`（x86_64）和 `17298012023`（aarch64）已核验摘要，并通过更严格的回放校验。后续仅修改归档校验、测试和文档。尚未验证实体硬件。

Scores and predictions are untrusted and confer no authority. This small sample provides no WP-033 certification or production assurance. Authenticated identity, remote registration, billing and durable audit replay remain out of scope. Grants, revocation, quotas, retries and recovery are unchanged. No gate advances. All 118 CTS and 10 language evaluations remain `not_run`.

评分和预测均不可信，不授予权限。小样本不构成 WP-033 认证或生产保障。身份认证、远程注册、计费和持久审计回放均不在范围内。授权、撤权、配额、重试及恢复语义不变。门槛不推进，118 项 CTS 和 10 项语言评估均为 `not_run`。
