# Continuity evidence · Batch 108 / 连续性证据 · 第 108 批

Use this offline reader on **two stopped, trusted local snapshots** in the [Unified lab format](../distribution/unified/README.md). It matches the [restart campaign](../distribution/unified/restarts.sh) and [endurance runner](../distribution/unified/run.py). It never launches a system, opens a state image, reads a key, makes a network request or changes a CTS case.

本离线工具读取两组**已经停写的可信本地快照**，格式来自[统一实验](../distribution/unified/README.md)中的[连续冷启动](../distribution/unified/restarts.sh)与[耐久运行](../distribution/unified/run.py)。它不启动系统、不打开状态镜像、不读取密钥、不发起网络请求，也不更新 CTS 用例。

## Inputs / 输入

From the checkout root, pass canonical absolute paths to the restart **pair** directory and the endurance root. Neither may contain the other. Supply the lowercase SHA-256 of the expected build's `manifest.json` from a separately retained build record. Use the original JSON bytes. Do not reformat or convert line endings. A reduced private copy containing just the two checkpoints and launch records is sufficient only after confirming both source directories are complete and free of pending markers. Keep checkpoints private.

在仓库根目录执行，依次传入连续冷启动的 **pair** 目录和独立耐久运行目录的规范绝对路径，两者不得嵌套。用单独保管的构建记录提供预期 `manifest.json` 的小写 SHA-256。保留原始 JSON 字节、格式与换行。只有先确认原始目录完整且没有未决标记，才可使用仅含两个检查点与各次启动记录的私有副本。检查点不得公开。

```bash
python -B -m cts.continuity "$D/sequence/pair" "$D/endurance" --build "$pin"
python -B -Werror -m unittest -v cts.test_continuity
```

| Input / 输入 | Checks / 检查 |
|---|---|
| Every `evidence.json` and `checkpoint.json` / 各次启动与检查点 | All 22 launch records and both checkpoints must each declare the independent manifest digest in `build`. One missing or different declaration invalidates the pair of sequences. / 22 份启动记录及两个检查点的 `build` 均须匹配独立保管的清单摘要。任何一处缺失或不符即拒绝整组证据。 |
| `pair/launch-01/evidence.json` … `launch-21/evidence.json` | 21 launches comprise one initial boot and 20 cold restarts. Each `once` record has one task, offset zero and cumulative boot, completion and report counts equal to its directory ordinal. / 共 21 次启动，包括首次和 20 次冷重启。每条 `once` 记录完成一个任务，偏移为零，启动、完成、报告三项累计计数均等于目录序号。 |
| `endurance/launch-01/evidence.json` | A single fresh launch reports 49 tasks and 49 reports. Strictly increasing millisecond offsets start at zero and end at the declared span. Each completion is at or after its scheduled release, every 600 s from the first. No gap exceeds 720 s. The span must fit the runner's 28,800–29,700 s window. / 单次新启动记录 49 次完成和 49 份报告。毫秒偏移从零严格递增至声明跨度。自首次完成起每 600 秒释放一个任务，各项不能早于计划完成，相邻间隔不超过 720 秒。总跨度须在执行器的 28,800 至 29,700 秒窗口内。 |
| Both groups / 两组记录 | Exact fields, integer counters, admission, no denials, bounded health and successful pairing counts. No extra or missing launch directories, `pending` or `next`. Each input must be a regular single-link file of at most 2,048 bytes in the producer's sorted JSON format with one LF. / 严格检查字段、整数计数、已授权、零拒绝、健康与配对计数边界。拒绝多余或缺失的启动目录和 `pending`、`next`。输入须为单链接普通文件，最多 2,048 字节，沿用生成器排序和末尾单个 LF。 |
| Each root's `checkpoint.json` / 各组检查点 | Check final counters, role bindings and matching build declarations against the supplied digest. Fresh groups must have disjoint device labels and state-volume digests. / 校验最终计数、角色绑定和两组构建声明与给定摘要的一致性。新建的两组设备标识及状态卷摘要均不得复用。 |

## Interpretation / 结果解释

The Python entry point is `cts.continuity.verify(restarts, endurance, build)`. It returns a summary or raises `Invalid`. The CLI accepts exactly one `--build` value. It writes one JSON summary on success. On rejection it exits nonzero with a fixed diagnostic and no summary. Invalid arguments are never echoed. `evidence_sha256` covers the 21 original restart records concatenated in order, followed by the endurance record, including all line endings. It excludes the private checkpoints. The tests generate every record locally and include malformed, incomplete and internally contradictory examples.

Python 入口为 `cts.continuity.verify(restarts, endurance, build)`，成功返回汇总，拒绝时抛出 `Invalid`。命令行只接受一次 `--build`。通过时输出一份 JSON，拒绝时返回非零，仅输出固定诊断，不回显错误参数或输出汇总。`evidence_sha256` 对按序连接的 21 份冷启动记录及其后的耐久记录计算，保留换行，排除私有检查点。测试在本地生成全部记录，包括格式损坏、不完整与自相矛盾的反例。

The reader checks up to 128 entries per trial root and rechecks metadata for both roots, launch folders, checkpoints and records after reading both sequences. It takes no locks. Use the [joint check](../distribution/unified/AGREEMENT.md) for full trial directories with both pairs of state volumes and the pinned bundle. That check holds shared locks while reading the timeline.

每个试验根目录最多检查 128 项。读完两组序列后，工具复查两组根目录、启动目录、检查点与启动记录的元数据。本工具单独运行时不加锁。若保留了两组完整状态卷及固定摘要对应的制品，请使用[联合检查](../distribution/unified/AGREEMENT.md)，读取时间线时两组卷均持有共享锁。

Earlier trials such as Batch 100 lack per-launch build declarations. Preserve those records unchanged for their original review. Never add a digest afterward. New evidence requires new, independently approved trials.

第 100 批等旧试验缺少逐次构建声明，须保留原件供原批次复核，禁止事后补填摘要。采集新证据须另行获准并重新试验。

A match means the supplied summaries agree. Internally consistent fabrication, substitutions within a build or a complete rollback can pass. Establish provenance, independent processes, elapsed wall time and the actual images and volumes separately. `authenticity` remains `unverified`, `system_cases_run` remains zero and formal CTS statuses remain unchanged.

通过表示所给摘要记录相互一致。内部自洽的伪造、同构建记录替换或整体回滚仍可能通过。来源、独立进程、实际经过时间、镜像和卷内容仍需单独核实。`authenticity` 固定为 `unverified`，`system_cases_run` 固定为零，正式 CTS 状态保持不变。
