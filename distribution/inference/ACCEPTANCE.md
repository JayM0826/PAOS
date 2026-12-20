# Batches 51–55 · Inference checks / 第 51–55 批推理验证

[Decision / 决策](../../spec/adr/ADR-035-online-inference.md) · [Traceability / 需求追踪](../../docs/TRACEABILITY.md) · [Cases / 正式用例](../../spec/tests/acceptance.json) · [Results / 实测](../../PROGRESS.md)

Run as a regular Linux user from the repository root with the [loopback prerequisites](FIXTURE.md). Use `python3` if Python 3.11+ is installed under that name. The demo uses a temporary HTTPS fixture with predetermined replies. The optional second run needs an absolute path to a trusted PAOS CLI and sufficient measured capacity. No external service or real payment is needed.

在 Linux 上按[回环测试要求](FIXTURE.md)准备环境，以普通用户从仓库根目录运行。若 Python 3.11 或更新版本的命令为 `python3`，请用该命令。演示使用固定回复的临时 HTTPS 测试服务。可选的第二轮演示需提供受信 PAOS CLI 绝对路径并通过硬件实测。无需外部服务或真实付费。

```sh
python -B -m unittest discover -s distribution/inference -t .
python -B -m distribution.inference demo
python -B -m distribution.inference demo --local-cli /absolute/path/to/paos
```

Record skipped paths and the tested revision. Keep loopback transport, real Rust CPU execution and live provider results separate. The `online` command is outside these checks. All 118 formal system cases remain `not_run`.

记录跳过项及受测提交。回环传输、真实 Rust CPU 执行与线上服务结果分列。以下检查不运行 `online` 命令。全部 118 项正式系统用例保持 `not_run`。

| CTS and related requirements / 用例与关联需求 | Partial evidence / 局部检查 | Still required / 正式验收缺口 |
| --- | --- | --- |
| CTS-031 · REQ-003/015/021/031 | [Provider](test_provider.py) and [fixture](test_fixture.py) · Reject redirects and invalid peers / 拒绝重定向与错误对端 | Enforce local-only access across model and direct sockets, audit destinations / 在模型和直连套接字上落实仅本地策略，审计目标 |
| CTS-104, CTS-105 · REQ-094/095 | [Ratings](test_ratings.py) · Recompute all 4,096 label vectors for six cases / 复算六道题的 4,096 种标签组合 | Independent evaluators, statistical bounds, quantization and missing reasoning scores / 独立评价、统计下界、量化变更及推理维度缺失 |
| CTS-106 · REQ-096 | [Ratings](test_ratings.py) · Reject reports aged 3,600 seconds / 拒绝已满 3,600 秒的报告 | E1/E3 evidence tiers and revocation checks / E1 与 E3 证据分级、撤销核验 |
| CTS-107 · REQ-095/096 | [Selection](test_schedule.py) · Reject altered report digest / 拒绝报告摘要不符 | Authenticate dataset and issuer independently / 独立核验数据集与签发者 |
| CTS-108 · REQ-097/098 | [Selection](test_schedule.py) · Resolve tied offers across permutations / 改变候选顺序复核同价选择 | Revoke the winning transfer in the same live scenario / 在同一运行场景撤销优胜项的传输权 |
| CTS-109 · REQ-097 | [Dispatch](test_acceptance.py) · Compare caps of 320 and 319 micro-USD / 比较 320 与 319 微美元上限 | Pinned plan at 6,000 and 5,999, no substitution / 固定方案下 6,000 与 5,999 的边界及禁止替换 |
| CTS-110 · REQ-098/100 | [Selection](test_schedule.py) · Stop when no candidate qualifies / 无合格候选时停止 | Distinguish required, optional and dynamic failures / 区分必需、可选和动态依赖的失败语义 |
| CTS-111 · REQ-099 | [Budget](test_budget.py) and [dispatch](test_acceptance.py) · Race reservations, keep uncertain holds across reopen / 并发预留，重开账本仍保留未知结果的额度 | Provider reconciliation and safe retry / 服务商对账及安全重试 |
| CTS-115 · REQ-099/102 | [Dispatch](test_acceptance.py) · Deny changed targets, missing spending or transfer rights / 拒绝目标变更、缺失费用或外发授权 | Review a published service's embedded provider and data class / 评审已发布服务内嵌的供应商及数据类别 |
| CTS-116 · REQ-103/104/105 | [Dispatch](test_acceptance.py) · Check receipts and ledger for test prompt and key leakage / 检查回执与账本是否泄露测试提示或密钥 | Restricted offline replay, cross-domain denial and expired snapshots / 限权离线回放、跨域拒绝和快照过期 |
| CTS-118 · REQ-031/097/098/099 | [Hardware](test_hardware.py) and [selection](test_schedule.py) · Require local opt-in, fresh capacity and separate remote approval / 本机须主动启用并复测容量，远端另行授权 | Personal-domain candidate, pinned plans and full policy sequence / 个人域候选、指定方案与完整策略序列 |
