# ADR-040 · Resume one bounded delegation / 恢复一项有界委托

Accepted for [76–80](../../management/INTEGRATION-76-80.md). Applies to the isolated lab following [ADR-039](ADR-039-triad.md). / 适用于第 76–80 批隔离实验，延续 ADR-039。

## Decision / 决策

Retain the previous unsigned three-guest exercise as a regression test. For the new run, generate separate ephemeral Ed25519 identities for Full and Edge. The trusted local launcher embeds each role's private material only in that role's temporary image. Full checks local Core authorization before signing. Both parties reconstruct the same bounded operation from local policy and verify the peer signature and validity window. A fresh lab session has a new pair of keys and binding. Micro remains inside the isolated relay boundary. Its serial acknowledgment requires a trusted link.

原三机实验保留作回归。新实验为 Full、Edge 分别生成临时 Ed25519 身份。受信本地启动器只把各自的私有材料写入对应的临时镜像。Full 签发前核对本地 Core 授权。两端按本地策略重建同一限定操作，校验对端签名与有效期。每次实验重新配发并绑定。Micro 的串口回执依赖私有中继的可信边界。

| Durable phase / 持久阶段 | Restart behavior / 重启行为 |
|---|---|
| EMPTY | Await a valid grant. / 等待有效授权。 |
| ACCEPTED | Resume read-only sampling within scope. / 在授权有效期内恢复只读采样。 |
| FENCED | No dispatch or late acknowledgment after restart. The outcome is unknown. / 重启后既不重发也不补录确认，结果未决。 |
| DONE | Recheck the authenticated journal and signed query before returning the fixed receipt. / 重新核验日志及签名查询，再返回固定回执。 |

Write both authenticated state pages, synchronize and reread before releasing the corresponding effect or acknowledgment. Require both pages and the rest of the one-MiB device to match. No picking an older record, formatting on boot or retrying an ambiguous action. This fixed task can reconstruct a receipt from its signed scope and phase. Arbitrary workflows need a separate result store.

两份认证状态页均写入、同步并回读成功后才放行对应操作或确认。两页及 1 MiB 设备的其余区域都须符合预期。禁止回退旧页、开机自动格式化及重试未决动作。固定任务可由签名范围和阶段重建回执。通用工作流另需结果存储。

## Remaining assumptions / 尚存前提

The launcher controls identities, guest boot time and disk attachment. The Linux lab restricts QEMU to private files and simulated devices. Signatures do not encrypt the link. No hardware trust anchor, active revocation service or independent rollback counter is present. Restoring an entire matching old state and its keys can undo progress. The experiment gives no distributed exactly-once guarantee. An unexpected outcome needs explicit reconciliation before further action.

启动器控制身份、启动时间和实验盘挂接。QEMU 仅使用私有文件与模拟设备。签名不提供链路保密性。尚无硬件信任根、在线撤权服务或独立防回退计数器。整套旧状态与匹配密钥一起还原时仍可能倒退。实验不保证跨节点恰好执行一次。未决结果须先对账，再决定后续操作。
