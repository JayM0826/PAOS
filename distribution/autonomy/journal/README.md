# Edge task journal / Edge 任务持久化记录

One private QEMU disk holds the state of a single simulated light task. The [Edge process](../edge/init.c) verifies an authorized delegation and checks the time window. The journal records local progress. Its contents alone cannot authorize an instruction.

一块私有 QEMU 实验盘记录一项模拟照明任务的进度。[Edge 进程](../edge/init.c)核验授权委托并检查有效期。仅凭盘上记录无法授权执行指令。

| Phase / 阶段 | Durable boundary / 持久化边界 | Cold boot / 冷启动 |
|---|---|---|
| `EMPTY` | Newly provisioned / 刚完成配发 | Await a valid signed grant / 等待签名有效的委托 |
| `ACCEPTED` | Before confirming acceptance / 发送确认前 | Recheck the session and expiry, repeat only the read / 复查会话与时限，仅重新采样 |
| `FENCED` | Before sending SET / 发出 SET 前 | Outcome uncertain, block both retries and late ACKs / 结果未决，拒绝重发及迟到的确认 |
| `DONE` | After the expected ACK / 收到预期确认后 | Return the fixed result on a verified query / 经验证的查询可取回固定结果 |

The only transitions are the rows above in order. Only the live context that persisted `FENCED` may enter `DONE`. The fixed result means 12 lux and the simulated lamp on. A different sample, task, session or device needs a separate contract or fresh provisioning.

仅允许按表中顺序转移。只有写入 `FENCED` 的同一运行上下文可以转入 `DONE`。结果固定为 12 勒克斯、模拟灯已开启。其他采样值、任务、会话或设备须另定协议或独立配发。

## Storage contract / 存储约定

The trusted launcher exclusively owns an expendable 1 MiB regular file, attached as the dedicated virtio disk. For a new experiment run [trust provisioning](../trust/build.sh) before [journal provisioning](build.sh) in a private output directory. Keep credentials and guest images private. Never point the launcher at a host device, replace state during a run, or use a new disk to retry an uncertain action.

受信启动器独占 1 MiB 的临时普通文件，作为专用 virtio 盘接入。每次新实验在私有目录先[配发会话](../trust/build.sh)，再[创建任务盘](build.sh)。凭据和来宾镜像须保密。禁止使用宿主设备、运行中替换状态或用新盘重试未决任务。

The first two 4096-byte pages each store a format marker, the [public scope digest](../trust/trust.c), slot index, phase, zero padding and a libsodium `crypto_auth` tag under a fresh journal key. The rest of the disk must be zero. A transition checks the previous state, writes both pages, calls `fdatasync`, then verifies both records again. A short write, bad authentication, mirror disagreement, wrong context or unexpected tail blocks the session. The guest never formats, repairs or falls back to an earlier phase.

盘首两页每页 4096 字节，依次包含格式标识、[公开作用域摘要](../trust/trust.c)、页序号、阶段、零填充及独立新密钥生成的 libsodium `crypto_auth` 标签。其余空间必须全零。每步先核验旧状态、写入两页、调用 `fdatasync`，再复核两份记录。短写、认证失败、记录不一致、上下文不符或尾部异常都会阻断会话。来宾禁止自动格式化、修复或退回旧阶段。

A trusted host can restore a matching historical image of the same session. Detecting complete rollback requires an independent freshness anchor. Flush semantics depend on the underlying virtual storage stack. These tests cover process interruption and injected faults. Physical power loss, hardware key custody, live revocation and real actuators remain untested.

受信宿主仍可整体回滚同一会话的历史盘。识别此类回滚需要独立的防回退依据。刷盘语义依赖底层虚拟存储。测试覆盖进程中断和故障注入，未验证实物断电、硬件密钥托管、实时撤销或实体执行器。

## Repeat / 复验

From the project root, use an unprivileged Linux account with Python 3, GCC and the approved local libsodium prefix. Host tests use only private regular files and inject failures on write and flush. / 在项目根目录以 Linux 普通用户运行，需要 Python 3、GCC 和已准备好的 libsodium 前缀目录。宿主测试仅操作私有临时普通文件，注入写入与刷盘故障。

```sh
export PAOS_SODIUM=/path/to/prefix
python3 -B -m unittest -v distribution.autonomy.journal.test_journal
```
