# Verify a headless mesh run / 离线复核无屏协同记录

The `recomputed` field names the default policy revision, chosen peer and reason. `ONLY_ELIGIBLE` means the other offer failed eligibility. `AVAILABLE_KIB` uses the larger available memory value. `PEER_ID` breaks a tie. The replay derives these fields from both capacity frames and the trusted checkout. They cannot attest to the live grant, TLS session or settlement.

`recomputed` 记录默认策略版本、所选节点和选择依据。`ONLY_ELIGIBLE` 表示仅有一方符合条件，`AVAILABLE_KIB` 表示可用内存更多，`PEER_ID` 表示容量相同按标识决定。复核时根据两条容量消息和可信源码重新计算，无法据此认证现场授权、TLS 会话或结算。

[Batch 45 / 第 45 批](https://github.com/JayM0826/PAOS/issues/226) · [Image inventory / 镜像清单](../constellation/README.md) · [Minimal firmware / 精简固件](../indicator/README.md)

Use the trusted source revision for the run, Python 3.11+ and Pillow. Set the following variables to absolute local paths without links. Keep the inputs read-only. Check the archive digest against a trusted source separately.

使用实际运行对应的可信源码版本、Python 3.11 以上版本及 Pillow。以下变量均指向不含链接的本地绝对路径。输入保持只读，另从可信来源核对归档摘要。

| Path / 路径 | Contents / 内容 |
| --- | --- |
| `PAOS_IMAGES` | The complete set of `vmlinuz`, `edge.gz`, `server.gz` and `desktop.gz`. Both servers share one image. Desktop stays off. / 完整镜像集含这四个文件，两台服务器共用同一镜像，桌面不启动。 |
| `PAOS_ELF` | A separate `indicator.elf` built with `--omit-diagnostics`. / 单独存放的精简指示器固件，构建时省略诊断功能。 |
| `PAOS_MESH` | A separate directory containing only `mesh.json` (at most 32 KiB). / 单独的记录目录，仅包含一份不超过 32 KiB 的 `mesh.json`。 |

Run from the repository root. The second command tests synthetic records separately.

在仓库根目录运行。第二条命令单独测试合成记录。

```sh
python3 -B -m distribution.mesh --check "${PAOS_IMAGES:?}" "${PAOS_ELF:?}" "${PAOS_MESH:?}"
python3 -B -m unittest -v distribution.mesh.test_evidence
```

## What the record can show / 记录能说明什么

`prepare` checks for an empty destination before the run. `save` validates the completed transcript and outcome before creating `mesh.json` exclusively. `check` reads the report without running guests, opening connections or retrying any requests. Both paths check the image inventory, minimal ELF layout and SHA-256 digests with [four.inputs](../constellation/four.py).

`prepare` 在运行前检查输出目录是否为空。`save` 核验完整收发过程和结果后才新建 `mesh.json`，不覆盖已有文件。`check` 只读复核，不启动来宾、不联网、不重试。两条路径均使用 [four.inputs](../constellation/four.py) 验证镜像清单、精简固件结构及 SHA-256 摘要。

The `paos.mesh.v1` record contains 26 ordered `[peer, action, value]` events. The host **receives** `rx` and **sends** `tx`. Peer names label the channels. The verifier recomputes the outcome from task 1 and compares exact field types and values.

`paos.mesh.v1` 记录包含 26 条按顺序排列的三元组，依次为通道、动作和值。以宿主为准，`rx` 表示接收，`tx` 表示发送。复核器从任务 1 的原始记录复算结果，严格比对各字段的类型及取值。

| Events / 顺序 | Expected exchange / 预期交互 |
| --- | --- |
| 1–4 | One matching `READY` per peer, in any order. / 每个节点有且仅有一条匹配的就绪消息，顺序不限。 |
| 5–8 | Ask `server-a`, then `server-b` for capacity. Recompute the [selection](schedule.py) from both replies. / 先后向两台服务器查询容量，根据两份回复重新选路。 |
| 9–12 | Read Edge memory once in KiB. Only the chosen server receives the exact sample and returns the same counts. Below 20% available means `LOW`. Exactly 20% means `NORMAL`. / 以 KiB 为单位读取一次 Edge 内存，只有选中的服务器收到原样本并回传相同数值。可用量不足 20% 判为低，恰好 20% 判为正常。 |
| 13–14 | Micro receives only the task number and pressure level. Require the corresponding `ACK 1 NORMAL` or `ACK 1 LOW`. / Micro 只接收任务编号与分级，确认必须匹配。 |
| 15–26 | Require four `STOP` and `BYE` exchanges in Edge, A, B, Micro order, then three guest shutdowns and host termination of Micro. / 按 Edge、A、B、Micro 的顺序完成四组停止和告别握手，随后依次记录三台来宾关机及宿主终止 Micro。 |

A changed transcript digest, missing reply, wrong server, duplicate field or extra event fails verification. Anyone able to rewrite the whole record can also recompute its digest. Offline replay establishes internal consistency only. It cannot establish that the guests booted, the live gateways authenticated each other with mutual TLS, or permissions were current. Physical hardware and CTS remain unverified.

记录摘要改变、回复缺失、选错服务器、字段重复或出现多余事件都会导致复核失败。能整体改写记录的人也能重新计算摘要。离线回放仅检查内部一致性，无法证明来宾实际启动、在线网关完成双向 TLS 认证或当时的授权有效。实机和系统 CTS 均未验证。
