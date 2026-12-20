# Scoped profile comparison / 运行规格行为比对

## English

Batch 65 checks one memory comparison in the assistant image. Full and Edge use
the same headless Rust Core. Their roles and allowed actions differ.

| Runtime | Action | Enforcement in this lab |
| --- | --- | --- |
| Full · Desktop | Confirm, infer, sample, request peer services and commit | Six task grants, isolated inference budget, durable store and read-only resume |
| Full · Server | Probe memory, classify the Edge reading | Local Core task, two grants, no display |
| Edge | Sample memory, send the approved status to Micro | Local Core task, two grants, another authorization check immediately before UART output |
| Micro | Accept one status and acknowledge it | Bounded C parser and one-shot display state, with Edge as the trusted gateway |

The guest's [peer adapter](../assistant/peer_core.py) maps only the enrolled
Desktop's authenticated actions to a fixed local operator and fixed services.
Each Server or Edge stores a separate task under `/state/core` for this boot.
The authenticated request must match the next local claim. Completion waits
for Desktop's transport receipt. If a handler or delivery fails in flight, the
adapter requests `UNKNOWN` and stops. An abrupt loss can prevent recording
that transition. Peer state is volatile. Only Desktop has a recovery boot.
No retry or distributed transaction is implied. The gateway owns authorization.
Micro has no Core database, network identity or model runtime.

From the repository root, use an ordinary Linux account, a reviewed absolute
path to the headless CLI, a trusted source tree, Python 3.11+, `/usr/bin/clang`
and an executable temporary directory. Supply two closed assistant runs from
the candidate build with distinct enrollment identifiers.

```sh
export PAOS_CORE_CLI=/inputs/paos
python3 -B -Werror -m unittest distribution.assistant.test_peer_core distribution.corelab.test_profiles
python3 -B -m distribution.corelab.profiles "$PAOS_CORE_CLI" /runs/normal /runs/cut
```

1. [Recording checks](../assistant/evidence.py) independently recompute the
   winner and status, check both observations of the Micro acknowledgment,
   and compare logs, recovery receipts and captured frames.
2. For each recording, an isolated Core task repeats the five **post-inference**
   decisions using available memory in KiB. It must refuse a swapped Server
   and Edge grant. The host compiles the trimmed [C state machine](../indicator/session.h)
   with a byte-stream harness and checks the acknowledgment and final state.
   Diagnostics, wrong task number, duplicate commands and overwrites must fail.
3. A new read-only Core process must return all five receipts in order and
   refuse reuse of the final authorization. Success prints JSON with
   `conformance: "unverified"`. Any mismatch exits nonzero.

This offline comparison uses fresh temporary stores and never calls a provider,
writes a UART or repeats a guest action. It cannot authenticate a recording,
identify its source binary, prove a physical boot or certify profile conformance.
Keep the build and QEMU evidence with the verdict.

## 中文

第 65 批只核查助手镜像中的一次内存比较。Full 与 Edge 共用无界面的 Rust Core，
按角色分配不同任务与权限。

| 运行规格 | 操作 | 本实验的约束 |
| --- | --- | --- |
| Full · 桌面 | 确认、推理、采样、请求对端服务并提交 | 六步任务授权、隔离推理预算、持久化与只读恢复 |
| Full · 服务器 | 探测本机内存、判断边缘端状态 | 本地 Core 任务，两步授权，无需显示 |
| Edge | 采样、向 Micro 发送获准显示的状态 | 本地 Core 任务，两步授权，串口写入前再次检查 |
| Micro | 接收一次状态并确认 | 有界 C 解析器与单次显示状态机，由 Edge 担任可信网关 |

来宾的[对端适配器](../assistant/peer_core.py)只将本轮已登记桌面发起并通过双向认证的操作
映射到固定本地操作员和服务。服务器与边缘端在各自的 `/state/core` 内保存本次启动的任务。
请求须匹配下一步领取的服务，收到桌面端传输确认后才完成步骤。执行或投递中途失败时，
适配器请求标记为 `UNKNOWN` 并停止。突然断电可能来不及记录该状态。对端状态易失，
只有桌面端具备恢复启动路径。此处不提供自动重试或分布式事务。授权由网关承担，
Micro 无 Core 数据库、网络身份或模型运行时。

在仓库根目录用 Linux 普通账户执行上方命令，按实际位置替换路径。需要经审核的无界面
CLI 绝对路径、可信源码、Python 3.11 及以上版本、`/usr/bin/clang` 和允许执行文件的
临时目录。输入候选构建已结束的正常与断电两次助手实验记录，登记标识须不同。

1. [记录核查](../assistant/evidence.py)独立复算胜出设备和状态，核对两端观测的 Micro
   确认帧、日志、恢复回执和截屏。
2. 每组记录建立独立 Core 任务，按可用内存 KiB 读数复现**推理后的五步**，要求拒绝互换
   服务器与边缘端授权。宿主将裁剪版 [C 状态机](../indicator/session.h)与字节流测试程序
   一起编译，核对确认帧和最终状态。诊断、错误任务号、重复和覆盖命令都须被拒绝。
3. 另起只读 Core 进程核对五步有序回执，并确认无法重用最后一步授权。成功时输出含
   `conformance: "unverified"` 的 JSON，任一不符则以非零状态退出。

离线比对只用新建临时库，不访问模型供应商、不写串口、不重复来宾操作。它无法鉴别记录
真伪或来源二进制，也不能证明实机启动或运行规格认证。应将构建与 QEMU 证据一并留存。
