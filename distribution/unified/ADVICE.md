# Review an Edge observation offline / 离线审核 Edge 观测

Run from the repository root. / 在仓库根目录运行。

```sh
python -B -m distribution.unified.advice
python -B -m unittest distribution.unified.test_advice
```

The demonstration uses synthetic inputs in the [unified report format](reports.py) and two in-process doubles. No credentials, sockets, serial ports, model deployment or device writes are required. The [report service](../inference/report_service.py) produces an offline proposal with an example target and synthetic rates. Only the normalized Edge memory flag reaches the provider double. Production target selection, transfer approval and spending approval remain separate.

演示使用[统一报告格式](reports.py)的合成数据和两个进程内替身，无需凭据、套接字、串口、模型部署或设备写入。[报告服务](../inference/report_service.py)使用示例目标和合成费率生成离线提案。提供方替身仅接收归一化的 Edge 内存标志。实际目标选择、外发批准和支出批准仍独立处理。

| Edge | Review suggestion / 待审核建议 | Simulated indicator / 模拟指示 |
| --- | --- | --- |
| LOW | `review_memory` | `matched` after separate approval and all three receipt checks / 单独批准且三项回执均匹配 |
| NORMAL | `monitor` | `revoked` before delivery, no simulated write / 交付前撤销，未模拟写入 |

## What the host must establish / 宿主须确认的条件

Only a trusted single-owner event loop may create a `Review` for one read grant. The host binds the current domain, desktop enrollment, Edge device, session, latest ordinal, report digest and monotonic sample time at publication. Reports alone cannot establish the source, age or authority. The host supplies independent Core comparison history and must revoke the review on disconnect, supersession or loss of access. The lab requires an age below 30 seconds on one clock and rejects future samples and clock rollback. Reopening a historical report cannot refresh its sample time.

只有可信的单一事件循环可为一次读取授权创建一个 `Review`。宿主在发布时绑定当前域、桌面登记、Edge 设备、会话、最新序号、报告摘要和单调时钟采样时间。报告本身不能证明来源、时效或权限。宿主须提供独立的 Core 比较历史，在断连、观测被替代或权限失效时撤销审核。本实验要求同一时钟下样本年龄小于 30 秒，拒绝未来采样和时钟回退。重新打开历史报告不能更新采样时间。

The host reviews the exact typed suggestion and separately approves one simulated `memory.indicate` for the measured status. Model output cannot choose the indicator value. The double uses the observation session and ordinal as a local correlation token. It checks acknowledgment, state and health against that token and status. Once delivery starts, interruption, revocation or mismatch leaves an uncertain outcome without automatic retry. This is a volatile comparison within one review. It proves neither UART behavior nor durable deduplication across restarts.

宿主审核原始类型化建议，再单独批准一次与观测状态一致的模拟 `memory.indicate`。模型输出不能选择指示值。替身使用观测会话和序号关联本地回执，核对确认、状态和健康信息。交付开始后若发生中断、撤销或不匹配，结果保持未决，不自动重试。此比较仅在一次审核的内存状态中有效，不能证明串口行为或跨重启持久去重。
