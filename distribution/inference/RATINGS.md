# Bilingual intent accuracy / 双语意图准确率

Batch 53 · G3 · WP-033A · REQ-094–096 · [Evaluator / 评测器](ratings.py) · [Tests / 测试](test_ratings.py)

## What is measured / 测量范围

A trusted evaluator records six labels in the order of the [Rust status-v1 holdouts](../../crates/paos-cli/src/rating.rs). The first three prompts are English and the last three Chinese. Each language covers `system`, `service` and `task` once. `unknown` counts as a miss. Any missing, additional or invalid label invalidates the run. The caller must preserve which prompt each answer belongs to. The module does not send prompts or load models.

受信评测器按 [Rust status-v1 留出集](../../crates/paos-cli/src/rating.rs)顺序记录六个标签，前三条英文，后三条中文。每种语言各覆盖一次 `system`、`service`、`task`。`unknown` 计错，缺项、多项或非法标签使整轮无效。调用方须确保每个答案对应原问题。本模块不发送请求或加载模型。

`measure(config, revision, answers, now)` records an immutable report. The English and Chinese percentages each use three observations. The overall percentage uses all six. Each score is rounded down independently. For example, two English and one Chinese hits yield 66, 33 and 50. Averaging the two displayed language scores would lose precision.

`measure(config, revision, answers, now)` 生成不可变报告。中英文准确率各以三条为分母，总准确率以全部六条为分母。各项独立向下取整。例如英文答对两条、中文答对一条，得分依次为 66、33 和 50。直接平均已取整的语言分会损失精度。

## Reuse and limits / 复用边界

`verify(report, config, revision, now)` recalculates `en`, `zh` and `overall` from the labels. Both identities use 1–64 ASCII letters, digits, periods, underscores or hyphens, matched exactly. Supply the current registry binding and a trusted clock in whole seconds, from 0 through 2⁶³−1. Future reports and reports aged 3,600 seconds or more fail. Reassign the revision and remeasure when the endpoint, model or inference settings change. The registry and scheduler remain responsible for binding, revocation and permission checks.

`verify(report, config, revision, now)` 从答案重新计算 `en`、`zh`、`overall`。配置标识和修订标识均为 1–64 个 ASCII 字母、数字、点、下划线或连字符，逐字匹配。传入当前登记信息与可信整数秒时钟，取值为 0 至 2⁶³−1。未来时间或已满 3,600 秒的报告失效。端点、模型或推理设置变化时须更新修订标识并重新测量。登记与调度模块仍须核对绑定、撤销和权限。

The report checksum covers the standard, ordered cases, binding, timestamp and labels. It detects mixed records even when scores tie. Anyone with the inputs can reproduce it. Accept reports only from the trusted evaluator. The checksum cannot authenticate origin or distinguish a fixture from a real model. This small public set measures intent accuracy only. No confidence bound, independent evaluator, WP-033 certification or formal CTS result is claimed.

报告校验和覆盖标准、样例顺序、配置绑定、时间和标签，可检出同分记录的误混。持有输入者均可重算，仅可接收来自受信评测器的报告。校验和不能认证来源，也不能区分测试夹具与真实模型。这组小型公开样例只衡量意图分类准确率，尚无置信下界、独立评价、WP-033 认证或正式 CTS 结论。

## Offline checks / 离线核验

Run from the checkout root with Python 3.11 or newer. The tests compare the Rust and [QEMU](../qemu/rating_replay.py) cases and exhaust all 4,096 label sequences using synthetic answers. These checks exercise scoring and rejection without assessing any provider.

在仓库根目录使用 Python 3.11 或更新版本执行。测试比对 Rust 与 [QEMU](../qemu/rating_replay.py) 的样例，使用合成答案遍历全部 4,096 种标签序列，核验计分和拒绝条件，不评价提供方。

```sh
python -B -m unittest -v distribution.inference.test_ratings
```
