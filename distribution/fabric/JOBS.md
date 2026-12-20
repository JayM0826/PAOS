# One memory check through the guest runtime / 来宾内的一次内存检查

[Runtime](runtime.py) → [local operations](jobs.py) → [guest helper](route.c) · [Micro UART](../indicator/README.md)

The runtime checks the remote role, grant and one-use budget **before** invoking a local operation. The helper accepts only two fixed arguments, one per invocation. It requires UID and GID 1101, no supplementary groups and `no_new_privs`. The following frames belong to this isolated experiment.

运行时在本地调用**之前**核对对端角色、权限和一次性额度。辅助程序每次只接收下列两种固定参数之一，要求实际和有效 UID、GID 均为 1101，补充组为空，已设置 `no_new_privs`。以下帧仅用于本次隔离实验。

| Step / 步骤 | Input / 输入 | Output / 输出 |
| --- | --- | --- |
| Edge · `sample` | `READ 1` | `SAMPLE 1 <totalKiB> <availableKiB>` |
| Server · `route` | `SAMPLE 1 <totalKiB> <availableKiB>` | `RESULT 1 NORMAL` or / 或 `RESULT 1 LOW` |
| Edge → Micro | `SHOW 1 NORMAL` or / 或 `SHOW 1 LOW` | `ACK 1 NORMAL` or / 或 `ACK 1 LOW` |

Edge reads its own `/proc/meminfo` using the [existing 64 KiB parser](../constellation/meminfo.h). The total comes first as in the previous experiment. Require canonical decimal ASCII and `8192 ≤ total ≤ 786432`, `0 ≤ available ≤ total`, in KiB. Server checks **its own** available memory against the 8192 KiB route budget. It sends only the fixed question “show memory usage” to `/bin/paos route-standard`. The [PC query implementation](../pc/query.c) limits the child to five seconds and 64 MiB of address space, verifies a single eligible zero-charge system intent and rejects malformed output. Server labels the Edge sample LOW only when `5 × available < total`. Exactly 20% is NORMAL. This is a deterministic classification with one enrolled server.

Edge 沿用[原有的 64 KiB 限长解析器](../constellation/meminfo.h)读取自身 `/proc/meminfo`。与前一实验一致，总量在前。数字必须是规范十进制 ASCII，单位 KiB，满足 `8192 ≤ 总量 ≤ 786432`、`0 ≤ 可用量 ≤ 总量`。Server 按**自身**可用量核对 8192 KiB 路由预算，只向 `/bin/paos route-standard` 传入预设内存查询。复用 [PC 查询实现](../pc/query.c)，限制子进程运行时间为五秒、地址空间为 64 MiB，核验单次、零费用、合格的系统意图，拒绝异常输出。仅当 `5 × 可用量 < 总量` 时才将 Edge 样本判为 LOW，恰好 20% 判为 NORMAL。本实验由一台登记的服务器做确定性分级。

Desktop and Edge cross-check the answer against the original sample. Edge opens the dedicated virtio port, then signals the runner to boot Micro. The Cortex-M3 endpoint uses UART0. Edge allows eight seconds for `READY MICRO` and two seconds for the remaining dialogue. It rechecks Desktop permission immediately before the sole SHOW write. Only the task number and status reach Micro. Publication requires both the matching ACK and the STOP/BYE handshake. A partial write, lost receipt or missing BYE consumes the attempt. The outcome may be unknown. The emulated UART is a trusted local peripheral link without independent Micro authentication. State is volatile.

Desktop 和 Edge 分别对照原始样本复核结果。Edge 打开专用 virtio 端口，再通知运行器启动 Micro。Cortex-M3 端仍使用 UART0。等待 `READY MICRO` 最多八秒，剩余交互共用两秒。唯一一次写入 SHOW 前再次复核 Desktop 权限。Micro 只收到任务号与状态。须同时核对 ACK 和 STOP/BYE 握手才能返回成功。写入不全、回执丢失或缺少 BYE 都会消耗本次机会，结果可能未知。仿真串口按可信本地外设链路处理，Micro 没有独立的身份认证。状态仅存于内存。

PID 1 checks the port name `org.paos.micro` and creates a hard link at `/dev/paos-micro`. The Edge service refuses symbolic links and checks that the open descriptor is a character device owned by UID and GID 1101 with mode `0600`. The firmware console uses a separate channel. After the readiness signal, an unexpected UART reply stops the exchange. The diagnostic identifies the failed phase (`READY`, `SHOW`, `ACK`, `STOP` or `BYE`) without disclosing received bytes.

PID 1 核对端口名称 `org.paos.micro` 并创建硬链接 `/dev/paos-micro`。Edge 服务拒绝符号链接，并检查已打开的描述符是否指向 UID、GID 均为 1101、权限为 `0600` 的字符设备。固件控制台使用独立通道。报告就绪后，异常串口回复将终止交互。诊断仅标明失败阶段（`READY`、`SHOW`、`ACK`、`STOP` 或 `BYE`），不披露接收内容。

## Local checks / 本地检查

Run from the repository root in the [Linux builder](../local/README.md). These checks use controlled operation and device fixtures. Integrated verification additionally needs the UEFI guests and Cortex-M3 emulator.

在 [Linux 构建环境](../local/README.md)的仓库根目录执行。局部测试使用受控任务样本和模拟设备描述符。集成验证另需 UEFI 来宾和 Cortex-M3 仿真器。

```sh
python3 -W error -B -m unittest distribution.fabric.test_jobs
python3 -W error -B -m unittest distribution.constellation.test_nodes distribution.pc.test_query
```
