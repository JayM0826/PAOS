# Offline agreement / 离线一致性核对

Run from the matching checkout on a trusted Linux builder as a non-root user. Stop all writers first. Keep the [complete bundle](PC_PREFLIGHT.md) and the two private trial directories separate. Supply canonical absolute paths and the manifest SHA-256 retained independently at build time. Use the complete directories with their original locks, checkpoints, launches and both state images. Summary-only copies cannot pass.

在可信 Linux 构建机上以普通用户进入同版源码根目录，先停止全部写入。[完整制品](PC_PREFLIGHT.md)和两组私有试验目录之间不得嵌套。传入规范绝对路径和构建时独立保管的清单摘要。保留各组原始锁文件、检查点、启动记录及两个状态镜像，仅含摘要的副本无法通过。

```bash
python3 -B -m distribution.unified.agreement "$D/images" "$D/sequence/pair" "$D/endurance" "$pin"
python3 -B -W error -m unittest cts.test_continuity distribution.unified.test_agreement
```

1. [Diagnose both stopped pairs](RECONCILE.md) with shared, nonblocking locks. Each checkpoint must match both state images and the expected build. A busy pair, pending operation or incomplete checkpoint blocks the check. / [诊断两组已停止的卷](RECONCILE.md)，使用非阻塞共享锁。各组检查点均须匹配两个状态镜像和预期构建。任一组占用、存在未决操作或检查点不完整即拒绝。
2. While both pairs remain locked, verify Full, Edge and Micro against the same manifest digest. Check both PC images and their roles. Then [read the timeline](../../cts/CONTINUITY.md) for 21 cold launches and one 49-task endurance launch. Every launch must declare that digest. The two groups must have separate device labels and volume hashes. / 同时持有两组锁，按同一清单摘要核验 Full、Edge、Micro 制品及两份电脑镜像的角色。随后[读取时间线](../../cts/CONTINUITY.md)，核对 21 次冷启动和一次含 49 个任务的耐久启动。每份记录须声明该摘要。两组设备标识与卷摘要不可复用。
3. Both final rechecks must pass before any summary is printed. Exit 0 reports `manifest` and the timeline's `evidence_sha256` digest. A nonzero exit leaves the evidence unresolved. Preserve both volumes and all pending markers. Never replay an interrupted operation based on this result. / 两组退出复检均通过后才输出摘要。退出码 0 时返回清单摘要 `manifest` 及时间线摘要 `evidence_sha256`。非零退出表示未能确认一致性。保留两卷及全部未决标记，不得据此重放中断操作。

## Evidence limits / 证据边界

These are advisory locks for cooperating local tools. Keep the bundle immutable. A match establishes file consistency only. Verify provenance, elapsed wall time, the [offline Core audit](AUDIT.md), consent and refusal, recovery after link loss, and UART behavior separately. The command never starts a guest, calls a model, activates a device, authorizes a retry or changes a formal CTS verdict.

共享锁只约束配合加锁的本地工具，制品目录须保持静止。通过仅说明输入文件之间的一致性。来源真实性、实际经过时间、[核心离线审计](AUDIT.md)、授权与拒绝、断线恢复及 UART 行为均须另验。检查不启动来宾、不调用模型、不激活设备、不授权重试，也不改变正式 CTS 结论。

The Linux tests use sparse synthetic state images, real locks and hashes, a reduced GPT layout and fabricated launch records. They substitute ESP readback and firmware parsing and run bundle verification in-process. Live boot and duration evidence require separate trials.

Linux 测试采用稀疏合成状态镜像、真实文件锁与摘要、缩小版 GPT 布局及合成启动记录。测试替代 ESP 回读和固件解析，在进程内执行制品校验。实际启动和耐久运行证据须另行采集。
