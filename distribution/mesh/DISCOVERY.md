# Discover local serial peers / 发现本地串口节点

[Batch 42 / 第 42 批](https://github.com/JayM0826/PAOS/issues/223) ·
[Device discovery / 设备发现](../../spec/en/PAOS-Architecture-v0.5-en.md#s12) ·
[中文规范](../../spec/zh/PAOS-Architecture-v0.5-zh.md#s12) ·
[Lab boundary / 实验边界](../../spec/adr/ADR-032-ui-independence.md)

## Try the host simulation / 运行宿主模拟

Run both commands from the repository root with Python 3.11 or later. The demo accepts no arguments. It uses four synthetic events and opens no ports.

在仓库根目录使用 Python 3.11 或更高版本执行以下命令。演示不接受参数，仅使用四条合成事件，不打开任何端口。

```sh
python -B -m distribution.mesh.discovery
python -B -m unittest -v distribution.mesh.test_discovery
```

Server B reports first. The JSON field `observed` lists `edge`, `micro`, `server-a` and `server-b` in sorted order. After withdrawing Server A, `after_revocation` still includes Server B. The tests cover all 24 arrival orders, wrong channels, duplicate messages, expiry and replay.

服务器 B 最先就绪。JSON 的 `observed` 字段按字典序列出 `edge`、`micro`、`server-a`、`server-b`。撤销服务器 A 后，`after_revocation` 仍包含服务器 B。测试覆盖全部 24 种到达顺序、错发、重复、过期和重放。

## Channel bindings / 通道绑定

The trusted host assigns a separate channel to each slot before receiving any greeting. The immutable `SLOTS` table records the expected [build profiles](../forge/PROFILES.md) and [lab capability versions](../forge/POLICY.md). Compare these expectations with the allowed peers and actual build records independently. The same `READY SERVER` bytes can arrive on either server channel.

受信宿主在接收就绪帧之前为每个槽位分配独立通道。只读表 `SLOTS` 记录预期的[构建规格](../forge/PROFILES.md)和[实验能力版本](../forge/POLICY.md)。调用方须另行核对允许的节点和实际构建记录。两条服务器通道收到的 `READY SERVER` 字节完全相同。

| Host slot / 宿主槽位 | Profile / 规格 | Role / 角色 | Capability / 能力 | Exact greeting / 就绪帧 |
| --- | --- | --- | --- | --- |
| `edge` | `edge` | `collector` | `READ@1` | `READY EDGE` |
| `server-a` | `full` | `server` | `SAMPLE/route-standard@1` | `READY SERVER` |
| `server-b` | `full` | `server` | `SAMPLE/route-standard@1` | `READY SERVER` |
| `micro` | `micro` | `indicator` | `SHOW@1` | `READY MICRO` |

## One registry per run / 每次运行独立登记

1. Pass the pinned slot and the first bounded ASCII frame to `Registry.observe(peer, greeting)` as soon as the channel becomes readable. Remove only the frame delimiter. The slot accepts up to 8 characters and the greeting up to 12. Reject unknown slots, wrong greetings, extra labels and duplicates. Abort the exchange on a protocol error.
2. Use `ready()` for a sorted snapshot of observed candidates. Each slot expires exactly 240 seconds after its first valid observation by the host's monotonic clock. A duplicate cannot extend that deadline.
3. Call `require(peer)` after any wait, immediately before use. It raises `ValueError` for an unknown, unseen, expired or revoked peer. Check transport health and authorization separately. Call `revoke(peer)` on withdrawal or disconnect. Revocation takes effect even before the first greeting. A revoked or expired slot stays unavailable for this run.

1. 通道可读时立即把预先绑定的槽位和有长度上限的首个 ASCII 帧传给 `Registry.observe(peer, greeting)`。仅去掉帧分隔符。槽位名最多 8 个字符，就绪帧最多 12 个字符。拒绝未知槽位、内容不符、附加标签和重复帧。协议出错时终止本次交互。
2. `ready()` 按字典序返回当前已发现的候选节点快照。每个槽位从宿主首次收到有效帧起，按单调时钟计时，满 240 秒即过期。重复帧无法续期。
3. 等待结束后、实际使用前调用 `require(peer)`。节点未知、未就绪、已过期或已撤销时抛出 `ValueError`。另行核对通道状态和权限。撤下或断连时调用 `revoke(peer)`，首次就绪前亦可撤销。过期或已撤销的槽位在本次运行中始终不可用。

This in-memory check tracks recent observations only. A greeting cannot authenticate a device, prove continued connectivity or grant permission. Identical bytes from a previous run cannot be distinguished on a fresh channel by this module. Use fresh channels and independent session checks. Offline replay checks consistency only. Pairing, physical devices and system CTS remain unverified.

此模块只在内存中记录近期观测。就绪帧无法认证设备、证明持续在线或授予权限。单凭本模块无法识别在新通道上重放的上次运行的相同字节。每次运行须建立新通道并独立核验会话。离线回放只核对一致性。配对、实机和系统 CTS 均未验证。
