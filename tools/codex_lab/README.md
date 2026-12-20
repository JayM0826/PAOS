# Codex development evaluation / Codex 研发联验

[Adapter / 适配器](ADAPTER.md) · [Public cases / 公开题组](cases.py) · [Decision / 决策](../../spec/adr/ADR-043-independent-boot.md)

The desktop, CI and the ordinary PAOS online provider path never invoke this adapter. Use the offline suite to review the protocol and reference answers without an account.

桌面、CI 与 PAOS 常规线上服务路径均不调用本适配器。可先用离线测试核查协议与参考答案，无需账号。

```sh
python -B -W error -m unittest tools.codex_lab.test_cases tools.codex_lab.test_adapter
```

The fixed test scores the six bilingual status-v1 items, four supplementary intents, six synthetic policy decisions and one four-step ordering. The reference uses PAOS scheduling with synthetic hardware eligibility. The model cannot execute a route. A perfect result would be a small-sample observation for one turn. It would confer no trust or deployment rights.

固定测试包含六条双语 status-v1 用例、四条补充意图、六道合成调度题和一道四步排序。标准答案采用 PAOS 实际调度逻辑和模拟硬件条件。模型无法执行路由。即使全对，也只是单轮小样本观察，不能授予信任或部署权限。

## Explicit live test / 明确授权的真实调用

Only on a trusted Windows development host, with fresh approval for quota consumption, use the pinned CLI signed into ChatGPT. Confirm the reviewed prompt and schema digests and a fresh private directory outside Git. One command can consume account quota. The following is an example only. The parent must already exist.

仅在可信 Windows 开发机上使用已登录 ChatGPT 且版本与摘要匹配的 CLI。每次须另获额度授权，复核题组及结果格式摘要，并选择仓库外全新的私有目录。下面仅为示例，父目录须存在，执行会消耗账号额度。

```powershell
python -B -m tools.codex_lab --approve "$env:LOCALAPPDATA\PAOS-lab-one"
```

The new directory claims the attempt before execution. An existing directory blocks reuse. Never change the name to retry a failed attempt. There is no account-wide lock. The 120-second limit and one CLI process cannot cap provider retries, exact tokens or cost. Keep claim.json, observation.json and summary.json private. Only sanitized event counts, validated usage and fixed vocabulary may enter the observation. Absent or invalid evidence stays unscored. No streaming output, tokens for login, user files or private identifiers belong in reports.

执行前以新目录独占登记本次尝试。已存在的目录禁止复用。不要换名重试失败请求。该限制不跨账号全局生效。120 秒时限和单个 CLI 进程无法封顶服务端重试、实际词元或费用。登记、观测和汇总文件只在本机保留。观测仅允许脱敏事件计数、核验用量和固定枚举。证据缺失或未通过不得计分。报告不得包含原始输出流、登录令牌、用户文件或私有标识。
