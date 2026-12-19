# Ask a Server for its memory capacity / 查询 Server 的内存容量

[Batch 42 / 第 42 批](https://github.com/JayM0826/PAOS/issues/223) · [Guest builds / 来宾构建](README.md) · [Lab boundaries / 实验边界](../../spec/adr/ADR-032-ui-independence.md)

Each Server can report its own memory once before the relay selects a candidate. The trusted local relay sends an Edge sample only to the selected Server. It can shut down an idle Server without sending task data or starting the classifier. Existing relays can still send `SAMPLE` immediately after `READY SERVER`.

每台 Server 可在中继选择候选节点前报告一次自身内存。受信本地中继只把 Edge 样本送给选中的 Server。空闲 Server 可直接关机，无需接收任务数据或启动分类器。原有中继仍可在 `READY SERVER` 后直接发送 `SAMPLE`。

## Serial exchange / 串口交互

| Step / 步骤 | Relay sends / 中继发送 | Server replies / 服务端回复 |
| --- | --- | --- |
| Boot / 启动 | — | `READY SERVER` |
| Optional first request / 可选的首条请求 | `OFFER 1` | `CAPACITY 1 <total_kib> <available_kib>` |
| Selected only / 仅选中时 | `SAMPLE 1 <edge_total_kib> <edge_available_kib>` | `RESULT 1 <edge_total_kib> <edge_available_kib> <NORMAL\|LOW>` |
| After capacity if idle, or after result / 空闲时在报告容量后，有任务时在返回结果后 | `STOP` | `BYE SERVER` |

Each line uses printable ASCII, single spaces and a final LF, at most 128 bytes including LF. The guest allows 60 seconds per incoming line. A malformed or repeated request, an early `STOP` before either reply, a failed read or a timeout ends the exchange in failure. The relay must verify normal guest shutdown separately after `BYE SERVER`.

每行使用可打印 ASCII 字符，以单个空格分隔，末尾加 LF，含 LF 最多 128 字节。来宾接收每行的时限为 60 秒。请求畸形、重复、尚未收到容量或结果就要求停止、读取失败或超时，均使交互失败。收到 `BYE SERVER` 后中继还须单独确认来宾正常关机。

After dropping privileges, the Server extracts `MemTotal` and `MemAvailable` from its own `/proc/meminfo` for the offer. It uses the [Edge reader](meminfo.h) with a 64 KiB file limit. Linux labels these KiB values `kB`. The guest accepts decimal integers without signs or leading zeros, with `1 ≤ total ≤ 16777216` and `0 ≤ available ≤ total`. The relay should also check each guest's configured RAM limit. Capacity can change after the reading. It conveys no identity, reservation or permission to execute.

Server 降权后，按请求从自身 `/proc/meminfo` 提取 `MemTotal` 和 `MemAvailable`。与 Edge 共用[读取逻辑](meminfo.h)，文件上限 64 KiB。Linux 将这两个 KiB 数值标记为 `kB`。来宾只接受无符号、无前导零的十进制整数，要求 `1 ≤ 总量 ≤ 16777216`、`0 ≤ 可用量 ≤ 总量`。中继还应核对每台来宾的内存配置上限。读数随时可能变化，不证明身份、不预留资源，也不授予执行权。

## Check with fixtures / 使用测试样本验证

Run from the repository root with Python 3.11+ and GCC on Linux or MinGW on Windows. Tests replace the serial stream and memory file with fixtures. Linux exercises the child process up to `execv`. Windows supplies a route reply directly.

在仓库根目录使用 Python 3.11 以上版本和 Linux GCC 或 Windows MinGW 运行。测试用样本替代串口流和内存文件。Linux 执行子进程流程到 `execv`，Windows 直接提供路由回复。

```sh
python -B -m unittest -v distribution.constellation.test_nodes
```

The selected case reports `CAPACITY 1 500 100` and receives `SAMPLE 1 501 100`. Only the Edge sample determines the result, `RESULT 1 501 100 LOW`, because 100 out of 501 is below 20%. The idle case has one local read and zero route calls. Confirm real readings and shutdown in the isolated Linux lab.

选中场景先报告 `CAPACITY 1 500 100`，随后收到 `SAMPLE 1 501 100`。结果仅取决于 Edge 样本，100 占 501 的比例低于 20%，因此返回 `RESULT 1 501 100 LOW`。空闲场景只读取一次本机内存，路由调用为零。真实读数和关机须在隔离 Linux 实验中核验。
