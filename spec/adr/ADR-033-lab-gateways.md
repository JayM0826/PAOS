# ADR-033 · Discover a candidate, authorize each transfer / 发现候选与逐次授权

2026-12-19 · 41–45 · [Plan / 计划](../../management/MESH-41-45.md) · [Service discovery / 服务发现](../zh/PAOS-Architecture-v0.5-zh.md) · [UI independence / 界面独立](ADR-032-ui-independence.md)

Accepted for the isolated lab only. REQ-004/006/009/017/018/022–024/097–098/102. / 仅采纳为隔离实验决策。

## Decision / 决策

1. Host-created serial channels have fixed slots. Collect live greetings in any order, check their role, expire leases and treat revocation as terminal in this run. A greeting proves neither identity nor permission.
2. Use the standard TLS stack for mutual authentication between local gateways. Bind both directions to the expected enrolled peers. Use ephemeral private material and process-local streams. No external listener. The serial segment to each emulated device remains plaintext under one operator.
3. Keep the service request, peer admission, resource offer and actual invocation separate. Restrict intelligence requirements and budget before ranking. Rank eligible Full servers by their reported free memory. Resolve ties deterministically. Check authorization at dispatch. After uncertain delivery, do not send the same sample to the other server.
4. Only the selected server receives the sample. Micro receives the task number and status. Compare its acknowledgment with the decision before reporting success. Recompute the choice from the recording. A consistent log cannot establish that live authentication occurred.

1. 宿主建立固定串口槽位，按实际到达次序收集问候，核对角色、限制有效期。撤销后本轮不可恢复。问候不能证明身份或授权。
2. 用标准 TLS 栈在本地网关之间双向认证，两端各自核对预登记身份。密钥短期使用，通信留在进程内，无外部监听。网关与仿真设备之间仍为单一操作者控制的明文串口。
3. 分开处理服务请求、端点准入、资源报价和调用。先核对智能要求与预算，再按可用内存排序，同分采用确定性规则。发送时再查权限。交付结果未知时禁止向另一台服务器重发。
4. 只有选中的服务器可接收样本。Micro 只收到任务号和状态。报告成功前核对回执，回放时根据记录复算选择。日志自洽无法证明实际完成过身份认证。

## Alternatives and migration / 备选与迁移

Use TLS 1.3 with a disposable lab CA, exact gateway pins and a fresh connection per frame. Scheduling compares service priority first, then available KiB and finally peer ID. The two default priorities are equal. The trusted requester is a fixture. Remaining work for REQ-099/103–105 includes durable, access-controlled history.

TLS 1.3 使用临时实验 CA 和固定的网关证书，每帧建立新连接。先比较服务优先级，再比较可用内存，最后按端点标识确定顺序。默认两台服务器优先级相同。请求者为受信实验配置。REQ-099/103–105 仍待补充带权限控制的持久历史。

Keeping a single server would hide selection failures. A public discovery service would require enrollment, authenticated transports, revocation distribution and durable recovery beyond these tests. Keep the previous single-server message sequence and the four-guest desktop recording format intact. The new capacity probe is optional. A separate headless recording has its own schema. Reverting the experiment requires no data migration. External RPC remains closed pending protocol and security review.

单服务器无法暴露选路故障。公开发现服务还需设备登记、认证传输、撤销传播和持久恢复。保留原单服务器消息顺序和桌面四机记录格式。容量探测为可选分支。无屏实验单独定义记录格式，回退无需迁移数据。外部 RPC 仍关闭，待协议与安全审核。
