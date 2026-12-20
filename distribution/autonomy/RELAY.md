# Recover one signed delegation / 恢复一项签名委托

[Relay / 中继](relay.py) · [Fixture tests / 夹具测试](test_relay.py) · [Base image / 基础镜像](../triad/BUILD.md)

Use [the lab entry point](__main__.py) as an ordinary Linux user. Set `PAOS_SODIUM` and `PAOS_CLI` to trusted build inputs. Supply an absolute Linux path to the complete three-profile base bundle and the manifest SHA-256 recorded at build time. Use Python 3.11+, the [three QEMU emulators and OVMF](../triad/RUN.md). Keep the build and temporary directories private.

用 Linux 普通账号从仓库根目录运行[实验入口](__main__.py)。将 `PAOS_SODIUM` 和 `PAOS_CLI` 指向受信构建输入。传入完整三规格基础构建目录的 Linux 绝对路径和构建时另存的清单 SHA-256。需要 Python 3.11 及以上版本、[三种 QEMU 和 OVMF](../triad/RUN.md)。构建与临时目录仅限本人访问。

```sh
python3 -B -m unittest -v distribution.autonomy.test_relay
python3 -B -m distribution.autonomy "$base" --sha256 "$pin" > report.json
```

The unit tests use substitute subprocesses. The second command provisions a fresh local session. It transfers signed envelopes over private pipes, checks all 13 emulator boots and emits a single JSON object. Confirm exit status zero, `schema=paos.autonomy.v1`, `boots={"full":3,"edge":8,"micro":2}` and `result=FULL DONE 1 12 ON`. The trace includes operation names, never the envelope bytes. Signatures are verified in the Linux guests. Do not distribute the temporary Full and Edge images or their credentials.

第一条命令使用替代进程做单元测试。第二条命令为本次实验创建新会话，经私有管道传送签名信封，检查 13 次仿真启动并输出一份 JSON。核对退出码为零、上述格式版本、三规格启动次数和完成结果。轨迹仅保留操作名，不记录信封内容。Linux 来宾负责验签。不得分发实验期间生成的 Full、Edge 镜像和凭据。

## Boot order / 启动顺序

| Boots / 启动 | Observed condition | 实测条件 |
|---|---|---|
| Edge 1, Full 1 | Refuse an altered grant. Persist the valid grant. Observe Linux poweroff and successful Full exit. Kill Edge before forwarding its first poll. | 拒绝篡改委托。持久记录合法委托。确认 Full 正常关机退出。首次采样请求尚未转发时强停 Edge。 |
| Edge 2–3 | Boot separate copies with a corrupt journal or a clock advanced by one day. Both report `EDGE BLOCKED`. | 分别在两个副本上损坏日志或将启动时钟前移一天，两次均须阻断。 |
| Edge 4–5, Micro 1 | Resume on a separate accepted copy. Micro acknowledges a simulated lamp change. Withhold that acknowledgment and kill Edge. A fresh Edge must block the unresolved action. | 独立副本恢复委托。Micro 模拟开灯并确认。拦住确认消息并强停 Edge，重启时须阻断未决动作。 |
| Edge 6, Micro 2 | Resume the original accepted state. Deliver the confirmation. Observe `STORED 1` before killing Edge again. | 从原委托恢复，交付确认消息，观察到 `STORED 1` 后再次强停 Edge。 |
| Edge 7, Full 2 | Read the completed result from a separate copy. Alter its signature. Full must deny and power off. | 读取完成状态副本，篡改结果签名，Full 须拒绝并关机。 |
| Edge 8, Full 3 | On the original disk reject the repeated grant and altered fetch. Complete an authenticated query. | 原盘重启后拒绝重复委托及篡改的查询，再完成经认证的查询。 |

## Limits / 实验边界

Only isolated ARM64 guests see a writable 1 MiB virtual disk backed by a private temporary file. The relay copies a stopped guest's disk to explore mutually exclusive failure paths. Each execution path gets a separate simulated Micro. Two simulated lamp commands across both branches provide no evidence of global exactly-once delivery. The host controls each boot clock and can also roll back a disk. Physical power-loss durability, trusted time and rollback protection require separate tests.

只有隔离的 ARM64 来宾可以写入由私有临时文件支持的 1 MiB 虚拟盘。中继在来宾停止后复制磁盘，分别探索互斥的故障分支。两个执行分支各使用独立 Micro，因此总共发出两条模拟开灯指令，不能据此宣称全局恰好一次执行。宿主控制引导时钟，也能回滚磁盘。真实断电耐久性、可信时钟和防回滚另行验证。

A blocked guest must report its status and stay quiet during a 250 ms observation window. Three enforced cuts use SIGKILL and check process termination. No confidentiality is added to UART. The Micro link assumes the trusted fixture. No physical device, external model or real actuator participates.

阻断来宾须报告状态，并在 250 毫秒观察期内保持静默。三次强制停机均发送 SIGKILL 并核对退出状态。串口没有加密，Micro 链路仅限受信夹具。实验不使用实物设备、外部模型或真实执行器。
