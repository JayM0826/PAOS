# Local CPU intent classification / 本地 CPU 意图分类

Batch 19 · G3/G6 · WP-031/033A/060 · REQ-094–096 · ADR-021/028/029

This optional Rust diagnostic runs in process for a trusted local operator. It classifies a question without generating an answer, reading a database or invoking a service. A label grants no authority. Boot and hardware profiles remain independent of inference.

此可选诊断由可信本地操作者使用，在 Rust 进程内运行。它仅对问题分类，不生成回答、不读取数据库、不调用服务。标签不授予权限。启动和硬件配置均不依赖推理。

## Operator regression checks / 操作回归检查

After integration, use the lab build of `paos` on a POSIX host. Pass only `intent-hex` as an argument. Send one even-length lowercase hex frame (2–192 digits) on stdin, then EOF without a newline. The decoded text must contain 1–96 UTF-8 bytes, no controls and some non-whitespace.

集成后，在 POSIX 主机使用实验版 `paos`，唯一参数为 `intent-hex`。标准输入只发送一帧偶数位小写十六进制数据（2–192 位），不加换行，随后关闭输入。解码后须为 1–96 字节的 UTF-8 文本，无控制字符且不能全为空白。

```sh
printf '%s' 73686f77206d656d6f7279207573616765 | paos intent-hex
printf '%s' 0078 | paos intent-hex
```

The first frame means `show memory usage`. Expect JSON with `mode=LOCAL_INTENT`, `profile=context`, `label=system`, `budget_kib=8192`, `estimated_kib=8192` and integer `elapsed_us`. The second contains NUL and must exit nonzero. Neither response should echo input.

第一帧表示查询内存用量，预期返回上述六个 JSON 字段，耗时为整数微秒。第二帧含 NUL，退出码必须非零。两次均不应回显输入。

On both boots of each [QEMU console](V06-CONSOLE.md), wait for `PAOS_READY 65534` before each line and press Enter (CR only). Send UTF-8 text directly. For the last check type the four characters `ask ` including the final space.

在每种架构的 [QEMU 控制台](V06-CONSOLE.md)上，两次启动均执行下表检查。每行等待 `PAOS_READY 65534` 后直接输入 UTF-8 文本，按回车（仅 CR）。最后一项输入四个字符 `ask `，保留末尾空格。

| Input / 输入 | Expected reply / 预期响应 |
|---|---|
| `ask show memory usage` | `PAOS_REPLY intent` · JSON `label=system` |
| `ask 查看任务进度` | `PAOS_REPLY intent` · JSON `label=task` |
| `ask ` | `PAOS_REPLY rejected null` |

## Fit and admission / 拟合与准入

Each call fits one character-count vector per label from [42 embedded examples](../crates/paos-cli/src/corpus.rs), seven per language per label. The [model](../crates/paos-cli/src/model.rs) accepts at most 128 samples of up to 96 bytes each. It folds ASCII case and ranks classes by cosine similarity. No overlap or a tie for first returns a successful `unknown`. Unrelated questions can still share characters and receive a label.

每次调用均用[内置的 42 条样本](../crates/paos-cli/src/corpus.rs)按标签拟合字符计数向量，每种语言每类 7 条。[模型](../crates/paos-cli/src/model.rs)最多接受 128 条样本，每条最多 96 字节。ASCII 字母转小写后按余弦相似度排序。无重合或最高分并列时成功返回 `unknown`。无关问题也可能因字符重合而获得标签。

| Profile / 配置 | Features / 特征 | Scratch estimate / 暂存估算 |
|---|---|---|
| `compact` | Alphanumeric characters / 单个字母或数字（含汉字） | 4096 KiB |
| `context` | Also adjacent pairs within alphanumeric runs / 另计连续字母数字串内的相邻字符对 | 8192 KiB |

The [runtime](../crates/paos-cli/src/intent.rs) rejects smaller budgets before prediction (`RESOURCE_LIMIT`). Estimates neither measure nor cap physical RAM. Test both thresholds and one KiB below each internally. Expect `UNAVAILABLE` for an unsupported profile or empty training set and `INVALID` for malformed input. Require zero dispatch in every case, including success.

[运行时](../crates/paos-cli/src/intent.rs)在预测前拒绝低于估算值的预算（`RESOURCE_LIMIT`）。估算值不能测量或限制实际内存。内部测试分别覆盖两种门槛及各低 1 KiB 的情况。未知配置或空训练集应返回 `UNAVAILABLE`，输入格式错误应返回 `INVALID`。包括成功在内的所有路径都必须零派发。

The CLI fixes `context` at 8192 KiB with a two-second cooperative timeout. Test a stop before fitting, between samples and during scoring. A poll observing stop returns `CANCELED`, including the final runtime check after prediction. This cannot interrupt a blocked read or guarantee a hard deadline.

命令行固定使用 `context` 和 8192 KiB 预算，协作超时为两秒。测试拟合前、样本之间和评分期间的停止请求。轮询发现停止即返回 `CANCELED`，包括预测后的运行时最终检查。该机制无法中断阻塞读取，也不保证硬性截止时间。

## Held-out protocol / 留出验证

| Expected / 预期 | English | 中文 |
|---|---|---|
| `system` | show memory usage | 显示内存用量 |
| `service` | list registered services | 查看服务列表 |
| `task` | show running tasks | 查看任务进度 |

Exclude all six strings from training. Run each once per profile on the host and report exact matches out of three per language, counting abstentions and errors as misses. Compare only shared context probes across host and QEMU (`x86_64`, `aarch64`). Record revision, target, profile, budget, estimate and individual `elapsed_us` (fit and scoring only). Report peak memory separately if measured. Keep physical devices separate.

训练集排除以上六句。主机上每种配置每句运行一次，按语言分别记录三句中的正确数，弃判和错误均计为未命中。主机与两种 QEMU 架构仅比较共同的 context 探针。记录版本、目标、配置、预算、估算值及每次 `elapsed_us`（仅拟合和评分）。若实测内存峰值则单列，实体设备结果另列。

### Shared context probes / 共同 context 探针

| Target / 目标 | show memory usage (µs) | 查看任务进度 (µs) | Configured budget / 配置预算 (KiB) | Estimated scratch / 暂存估算 (KiB) |
| --- | --- | --- | ---: | ---: |
| Windows x86_64 CLI | system 545 / 523 | task 468 / 512 | 8192 | 8192 |
| QEMU x86_64 | system 2054 / 2152 | task 367 / 392 | 8192 | 8192 |
| QEMU aarch64 | system 3850 / 3632 | task 705 / 1150 | 8192 | 8192 |

The same `context` probes ran on verification commit `fc70c3710791e420deef495a10d4bb946c5b6061`, with unchanged Rust runtime sources in the subsequent archive fix. Each cell shows two Windows CLI invocations (offline Cargo debug build), or the first and resumed boot in the [QEMU run](https://github.com/JayM0826/PAOS/actions/runs/50452285556). The x86_64 and aarch64 archives are `17294884912` and `17295636771`. Both passed digest verification and replay. All 12 labels matched. Timings cover fitting and scoring. Build settings and emulation differ, so these observations cannot establish hardware speed or a latency guarantee.

以上 `context` 探针均来自同一验证提交 `fc70c3710791e420deef495a10d4bb946c5b6061`，后续归档修复未改动 Rust 运行时代码。每个单元格按顺序列出 Windows 离线调试构建命令行的两次调用，或[虚拟机验证](https://github.com/JayM0826/PAOS/actions/runs/50452285556)的首次和恢复启动。x86_64 与 aarch64 归档分别为 `17294884912`、`17295636771`，均已核验摘要并回放。12 次标签全部符合预期。计时涵盖拟合和评分。构建配置与仿真环境存在差异，无法据此比较硬件快慢或承诺时延。

Replay each extracted archive with `python -B distribution/qemu/console_driver.py ARCH DIRECTORY`. Successful replies require integer microseconds in [0, 2000000). Budget and scratch are configuration estimates. Peak RAM and physical devices remain unmeasured. No rating, gate or CTS advancement.

按架构和解压目录运行上述回放命令。成功回复的微秒数须为 [0, 2000000) 内的整数。预算和暂存估算均为配置值。尚未实测峰值内存及实体设备，不推进评级、门禁或 CTS。
