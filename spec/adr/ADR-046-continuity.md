# ADR-046 · Continuity after interruption / 中断后的连续性

2026-12-22 · v0.7 Alpha lab / 实验决策 · [Plan / 计划](../../management/INTEGRATION-101-110.md) · [ADR-044](ADR-044-unified.md) · [ADR-045](ADR-045-verification.md)

## Decision / 决策

Keep the existing Core, persistent pair and three profiles. Full presents the validated report sequence independently of the online state. Opening history cannot authorize a task. Hide stale results on publication or validation failure. Emit only fixed assistant startup codes before the first claim. Inference remains online by default with consent and budget. This lab uses an isolated provider. Local deployment requires eligible hardware and an explicit choice.

沿用既有 Core、持久卷对和三种规格。Full 可在离线时展示已核验的报告序列，翻页不产生任务授权。发布或核验失败时隐藏旧结果。首次领取前仅输出固定的助理启动故障码。常规推理优先使用获准且符合预算的线上服务，实验使用隔离替身。只有硬件达标且明确选择时才在本地部署模型。

Discovery is a hint. Edge binds a fresh channel to one action, rechecks authority before writing and retires the channel on disconnect. Micro negotiates a new label after restart. The persistent task number, Edge ordinal and firmware counter have different lifetimes. Never convert a missing reply into permission to repeat an action. Reject an interrupted claim even after a successful handshake. A silent failure between the final poll and the write is still possible.

发现信息仅用于寻找候选。Edge 将新认证的连接绑定到本次操作，写前复核权限，断线后废止旧连接。Micro 重启后协商新标签。持久任务编号、Edge 请求序号和固件计数各有作用域。缺少回执不能授权重做，重新握手成功也不能解除未决阻断。最后一次轮询和实际写入之间仍可能静默失联。

## Alternatives and limits / 取舍与边界

Use a stopped-pair inspection instead of automatic journal repair. Require the three artifacts, the same independently held manifest digest on every new launch record, matching checkpoints and simultaneous read locks during the final check. Published file agreement cannot prove event authenticity or prevent rollback of the entire directory. Trust the isolated host and the original run log for timing. Reject a late command before dispatch using the collector's monotonic deadline. Recheck certificate validity before boot. This limits trial admission and does not implement credential renewal.

停机后只读诊断，不自动修复日志。要求制品齐备，每次新启动记录都与独立留存的清单摘要一致，检查点匹配，联验时同时持有两组读锁。文件一致性不能证明事件真实或阻止整目录回滚。计时依赖可信隔离宿主和原始运行记录。超过采集器的单调时钟截止时间后禁止派发，启动前复核证书期限。这里只做试验准入，不提供凭据续期。

No changes to the public wire format, volume schema, firmware protocol, Gate or CTS status. Keep old observations intact. Legacy records without a per-launch build pin are ineligible for this comparison. Roll back host tools, guest packages and tests as a set. Preserve failed volumes and use new disposable pairs for another authorized run.

公开报文、卷格式、固件协议、Gate 与 CTS 状态保持不变。旧记录原样保留，缺少逐次构建摘要的记录不参与新联验。回退时同步还原宿主工具、来宾组件及测试，保留故障卷，后续获准试验另用新卷。
