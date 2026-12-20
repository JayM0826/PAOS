# Edge · Recover a delegated task / 恢复已委托的任务

One ARM64 guest runs one simulated lamp task on the private UART lab. It loads its own identity and journal key, verifies the provisioned disk against the session, then drops privileges before reading commands. The [trust helper](../trust/trust.h) checks Ed25519 envelopes. The [journal](../journal/journal.h) protects the transition order. The Micro UART is a trusted fixture inside the isolated harness. Never connect it to a physical actuator.

ARM64 来宾在私有串口实验中执行一项模拟照明任务。启动时读取自身身份与日志密钥，核验实验盘和会话的绑定，降权后再处理命令。[授权模块](../trust/trust.h)验证 Ed25519 消息，[日志模块](../journal/journal.h)约束状态转换。Micro 串口仅是隔离环境中的受信实验接口。禁止连接实体执行器。

| Durable state / 持久状态 | On reboot / 重启行为 |
|---|---|
| `EMPTY` | Require a signed DELEGATE. Persist acceptance before replying. / 必须验证委托签名，先持久化再应答。 |
| `ACCEPTED` | Resume with POLL. Only the fixed 12 lux test input can produce the 12 lux receipt. / 重新采样，仅固定的 12 勒克斯实验读数可生成相应回执。 |
| `FENCED` | The SET may have been sent. Block both retries and late acknowledgments. / SET 可能已发出，阻止重试及迟到的确认。 |
| `DONE` | Require signed FETCH and recheck the disk before signing RESULT. Never resend SET. / 验证查询签名，再次核验磁盘后签发结果，禁止再次发送 SET。 |

The guest persists FENCED before sending SET, and DONE after the matching ACK. Damaged state, a swapped identity, invalid disk or expired delegation blocks progress. The trusted launcher supplies exactly one `paos.epoch` in Unix seconds. The guest adds Linux boot time and rechecks the deadline at acceptance, restart, action and query. The laboratory clock and whole-disk snapshots are under launcher control. Rolling back a complete authentic disk or clock requires independent protection before deployment.

来宾发出 SET 前先写入 FENCED，收到匹配的 ACK 后写入 DONE。记录损坏、身份替换、磁盘异常或委托过期时停止。受信启动器通过唯一的 `paos.epoch` 参数提供 Unix 秒数，来宾加上 Linux 启动以来的时间，在接受、重启、执行和查询时复核期限。实验时钟和整盘快照由启动器控制。部署前还需独立防护时钟和完整有效磁盘的回滚。

## Local checks / 本地验证

From the repository root in a non-root x86-64 Linux lab, set `PAOS_SODIUM` to the trusted prefix containing headers and static libraries for x86-64 and AArch64. These tests use only temporary regular files and pipes.

使用普通账户，在 x86-64 Linux 实验环境的仓库根目录设置 `PAOS_SODIUM`，指向提供头文件和双架构静态库的可信目录。测试只用临时普通文件和管道。

```sh
python3 -B -m unittest -v distribution.autonomy.edge.test_edge
```

After private trust and journal provisioning, `bash distribution/autonomy/edge/build.sh "$out"` creates `edge.cpio.gz` in the private 0700 directory. The archive includes both guest keys. Keep it ephemeral, exclude it from shared artifacts and discard it with the test workspace. [The relay](../relay.py) uses the ARM64 virt kernel, PL011, a virtio RNG and a disposable 1 MiB virtio disk identified as `PAOS-LAB-80`. The disk identifier is a mistake check. Security depends on the protected session keys and trusted launcher.

完成私有身份和日志初始化后，执行 `bash distribution/autonomy/edge/build.sh "$out"`，在权限为 0700 的私有目录生成 `edge.cpio.gz`。该文件含来宾密钥，仅限临时使用，禁止共享，测试后随私有目录清理。[联验程序](../relay.py)使用 ARM64 virt 内核、PL011、virtio 随机源与一块 1 MiB 的临时 virtio 盘。标识 `PAOS-LAB-80` 用于防止误选设备，安全边界依赖受保护的会话密钥与受信启动器。
