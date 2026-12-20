# One signed lighting task / 一次签名照明任务

The [lab](../__main__.py) creates a fresh operator-controlled session each time. Full grants one simulated lighting task to Edge. Edge confirms acceptance and signs a result for the same Full peer after receiving the simulated lamp acknowledgment. No network service runs. The Micro line remains a private test fixture. Full and Edge authenticate **messages** to the pinned peer keys. Neither peer authenticates the operator as a person, verifies hardware identity or establishes confidentiality.

[实验](../__main__.py)每次由操作者创建新会话。Full 向 Edge 授予一个模拟照明任务。Edge 确认接收，收到模拟灯的回执后再为同一 Full 签署结果。实验不运行网络服务，Micro 串口仍是私有测试通道。Full 与 Edge 根据预置对端公钥验证**消息**，不验证真人身份、硬件身份或提供传输保密性。

## Boundaries / 约束

- [Provisioning](provision.c) uses libsodium to generate independent Ed25519 seeds and a fresh 128-bit session. Each 129-byte private record contains its own seed and the two public keys. Keep the trusted directory private (0700), the files owner-only (0600 or 0400), and the temporary images, logs and snapshots outside published artifacts. Provisioning refuses existing files. Drop the entire private workspace after a failed run. Discarding files does not guarantee secure erasure.
- [配发器](provision.c)通过 libsodium 为两个角色分别生成 Ed25519 种子和一个全新的 128 位会话号。每份 129 字节私有记录只含己方种子与双方公钥等参数。受信目录权限为 0700，文件权限为 0600 或 0400。禁止发布临时镜像、日志和快照。配发不得覆盖已有文件，失败时弃用整个临时工作区。删除不保证安全擦除。
- [The verifier](trust.c) reconstructs the exact scope and operation from the local record. Only Full may send `DELEGATE` and `FETCH`. Only Edge may send `ACCEPT` and `RESULT` (12 lux, simulated lamp on). Each frame uses ASCII, a space and 128 lowercase hexadecimal characters encoding the detached signature. The signature covers every preceding byte except the separating space. Transport adds LF. The signed scope binds version, domain, actor, epoch, task, capability, one-action budget, threshold, session, validity interval and both public keys.
- [验证器](trust.c)根据本地记录重建唯一允许的操作和范围。仅 Full 可发 `DELEGATE` 和 `FETCH`，仅 Edge 可发 `ACCEPT` 和 `RESULT`（12 勒克斯、模拟灯开启）。每帧由 ASCII 正文、一个空格和 128 位小写十六进制字符表示的分离签名组成。签名覆盖分隔空格前的完整正文。传输层添加换行 LF。签名范围绑定版本、域、操作者、代际、任务、能力、单次动作预算、阈值、会话、有效期和双方公钥。
- The [caller](../edge/init.c) must check `trust_valid` against a trusted clock before acting. Validity is the half-open hour starting at issuance. Lab time depends on trusted host boot inputs. The public 32-byte BLAKE2b digest of the scope binds the [journal](../journal/journal.c) to the session. It conveys no authority. Signatures alone cannot distinguish exact retransmission. The journal gates new work and limits retries to receipt lookup. Restoring an earlier valid disk together with the same credentials can defeat this protection. Independent time, rollback resistance, service revocation and hardware custody remain open.
- [调用方](../edge/init.c)须在动作前以可信时钟调用 `trust_valid`。从签发时刻起一小时内有效，到期时刻即失效。实验时间依赖受信宿主的引导输入。范围的 32 字节公开 BLAKE2b 摘要将[日志](../journal/journal.c)绑定至当前会话，摘要本身不授予权限。相同消息重放仍可能通过验签。日志负责拦截重复执行，允许再次查询已完成结果。若连同相同凭据恢复旧的有效磁盘，保护可能失效。独立可信时钟、抗回滚、服务撤销和硬件密钥托管仍待建设。

## Check / 验证

Use an unprivileged x86-64 Linux account with Python 3.11+, GCC and the lab libsodium prefix. Run from the repository root. The tests use fresh temporary records and never print their contents.

在仓库根目录使用 x86-64 Linux 普通账户、Python 3.11 及以上版本、GCC 和实验用 libsodium 目录执行。测试采用临时身份记录，不打印记录内容。

```sh
# PAOS_SODIUM points to the prepared usr/ tree. / 指向已准备好的 usr/ 目录。
python3 -B -m unittest -v distribution.autonomy.trust.test_trust
```

Expect three checks. They include wrong roles, mismatched sessions, altered policy signed by the expected peer, time boundaries, one single-character edit at each position of the four signed messages, truncated messages, swapped files and unsafe permissions. This is bounded integration evidence. Formal CTS remain unrun.

预期三项检查通过。覆盖角色错配、会话不符、可信对端签署但越权的范围、时间边界、四类签名消息逐位单字符改动、消息截断、错配记录和不安全权限。结果仅限本实验，正式 CTS 仍待运行。
