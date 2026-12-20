# Optional CPU classification / 可选本机 CPU 分类

[Batch 52 / 第 52 批](https://github.com/JayM0826/PAOS/issues/240) · [ADR-035](../../spec/adr/ADR-035-online-inference.md) · [Rust intent classifier / Rust 意图分类器](../../crates/paos-cli/src/intent.rs)

The trusted host pilot can use the existing `context` classifier only after explicit local opt-in and authorization. It returns one label among `system`, `service`, `task` and `unknown`. A label grants no right to query the system. The guest image stays unchanged. No installation, model download, GPU or cloud request occurs on this path.

可信宿主试验只在用户主动启用并授权后才可使用已有的 `context` 分类器。返回值限于 `system`、`service`、`task` 和 `unknown`。标签不授予读取系统状态的权限。此路径不改动来宾镜像，不安装软件、下载模型、调用 GPU 或访问云端。

## Admission / 准入条件

Use `probe()` for current measurements and `admits(snapshot)` for a side-effect-free check. The scheduler must check opt-in separately. `classify_local(cli, prompt)` repeats the probe before each launch. An unsupported or unreadable layout raises `ValueError`. Stop local execution on measurement failure or insufficient capacity.

以 `probe()` 采集当前资源，使用 `admits(snapshot)` 做无副作用的准入检查。调度器须单独检查用户是否主动启用。`classify_local(cli, prompt)` 在每次启动前复测。布局不支持或无法读取时抛出 `ValueError`。测量失败或容量不足时停止本机执行。

| Check / 检查项 | Pilot requirement / 试验要求 |
|---|---|
| Platform / 平台 | Linux x86_64 or aarch64 / Linux x86_64 或 aarch64 |
| CPU | At least one logical CPU in process affinity and one whole CPU equivalent under each visible quota. / 进程亲和范围内至少有一个逻辑处理器，各层可见配额均至少相当于一个完整处理器。 |
| RAM / 内存 | At least 65,536 KiB in both Linux `MemAvailable` and every visible group's hard limit minus current usage. / Linux 的 `MemAvailable` 和各可见控制组硬限制减当前用量都须至少为 65,536 KiB。 |

The 64 MiB threshold is a conservative pilot policy that leaves room beyond the Rust classifier's 8 MiB scratch estimate. It does not reserve memory or guarantee latency. The probe checks the current group and visible ancestors on standard cgroup v1, v2 and hybrid mounts. Missing required counters, ambiguous mappings and changing membership or CPU affinity invalidate the sample. A snapshot cannot measure hidden parent limits or prevent other workloads from consuming capacity.

64 MiB 是试验采用的保守阈值，在 Rust 分类器估计的 8 MiB 暂存空间之外保留余量。该检查不预留内存，也不保证时延。探测覆盖标准 cgroup v1、v2 及混合挂载中的当前组与可见父组。必需计数器缺失、挂载关系不明确、探测期间组成员关系或 CPU 亲和性变化均使样本失效。快照无法测量不可见父组的限制，也无法阻止其他负载随后占用资源。

## Operator boundary / 操作者边界

Supply a reviewed, stable, absolute path to the executable named `paos` in a trusted directory. The pilot checks ownership, mode, canonical path and a 64-bit little-endian ELF prefix. The operator remains responsible for binary identity and directory integrity. Never derive the path from a prompt. The fixed `intent-hex` operation receives at most 96 UTF-8 bytes encoded as lowercase hex on stdin. It has an empty environment and a three-second process timeout. The adapter checks the exact metadata and suppresses raw diagnostics.

操作者须从可信目录指定已审核、稳定的 `paos` 可执行文件绝对路径。试验检查文件属主、权限、规范路径和 64 位小端 ELF 前缀。操作者仍须确认程序身份和目录完整性。不得从提示词推导程序路径。固定的 `intent-hex` 操作从标准输入接收最多 96 个 UTF-8 字节的小写十六进制编码。子进程环境为空，超时为三秒。适配器严格核对返回元数据，屏蔽原始诊断信息。

Run the offline tests from the repository root with Python 3.11 or later. Tests use synthetic counters and mock launches. Record actual CLI runs separately.

在仓库根目录使用 Python 3.11 或更新版本执行离线测试。单测使用合成计数器并模拟进程启动。真实 CLI 运行另行记录。

```sh
python3 -B -m unittest -v distribution.inference.test_hardware
```
