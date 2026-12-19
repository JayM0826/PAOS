# Choosing a server for one memory report / 为一份内存报告选择服务器

[Issue 225](https://github.com/JayM0826/PAOS/issues/225) · G3/G4 · WP-033B · REQ-006/024/097–099/102–105 · [ADR-029](../../spec/adr/ADR-029-intelligence.md)

The trusted local operator starts a headless experiment. The host uses the fixed [Forge lab policy](../forge/policy.py) for task 1, domain `forge-lab`, epoch 1, term 1 and one report. Its requester label `desktop` is a fixture. The experiment runs without a desktop guest or a logged-in user. The relay must independently check the live peer binding, authorization and discovery lease before each exchange. A peer name, greeting, offer or scheduling decision grants no rights.

本机可信操作者启动无屏实验。宿主采用固定的 [Forge 实验策略](../forge/policy.py)，限任务 1、域 `forge-lab`、策略代次 1、授权任期 1 和一份报告。请求方标签 `desktop` 只属于这份实验配置。实验无需启动桌面来宾或登录用户。中继每次收发前均须独立核对当前对端绑定、授权和发现租期。节点名、问候消息、资源报价和选路结论均不授予权限。

## Reproduce a choice / 复现选路

Run at the repository root with Python 3.11+ and its standard library. These two synthetic examples choose `server-b` then `server-a`. They start no guests.

在仓库根目录使用 Python 3.11 及以上版本的标准库运行。两个合成样例依次选中 `server-b` 和 `server-a`，均不启动来宾。

```sh
python -B -c "from distribution.mesh.schedule import choose; print(choose({'server-a': (786432, 8191), 'server-b': (65536, 8192)}))"
python -B -c "from distribution.mesh.schedule import choose; print(choose({'server-b': (65536, 8192), 'server-a': (786432, 8192)}))"
python -B -m unittest -v distribution.mesh.test_schedule
```

`choose(offers)` reproduces the default rule `mesh-memory-v1`. In a live run, each discovered and verified server supplies its own integer `(total_kib, available_kib)`. These describe the server's resources. The Edge memory sample is the subject of the report and never enters the ranking. Accept one or two unique keys from `server-a` and `server-b`. Reject the entire input for unknown keys, malformed offers, totals outside 1–786432 KiB or availability outside 0–total.

`choose(offers)` 复算默认规则 `mesh-memory-v1`。实际运行时，每台已发现且完成核验的服务器提供自身资源，格式为整数对 `(total_kib, available_kib)`。Edge 内存样本是报告分析对象，不参与排序。仅接受 `server-a` 和 `server-b` 中一至两个不同的键。遇未知键、格式错误、总量超出 1–786432 KiB 或可用量超出 0 至总量时，整组拒绝。

| Check before ranking / 排序前检查 | Required for each server / 每台服务器的必要条件 |
| --- | --- |
| Destination / 目的地 | Explicit execution and transfer permissions for this personal-domain endpoint. / 个人域内此端点具备独立的执行与数据传输许可。 |
| Listing / 条目 | Full, revision 1, `SAMPLE/route-standard@1`, required intelligence. / Full 规格、第 1 版、固定能力，必须使用智能服务。 |
| Rating / 评分 | Current `lab-v1` fixture, `status-v1` score ≥ 50 from the six-probe scale. / 有效的实验样本，六题量表得分至少 50。 |
| Resources / 资源 | At least 8192 KiB available for the complete route budget. / 至少 8192 KiB 可用内存，覆盖完整路由预算。 |
| Cost and quota / 费用与配额 | Expected cost and ceiling both zero, one dispatch allowed. / 预估费用与费用上限均为零，限派发一次。 |

Both host service records start at priority 1 and reuse the [historical lab score](../../docs/V06-ROUTING.md) of 100. These are offline policy inputs. The guest reports memory only. The selected guest still runs the local classifier's fresh checks. The host cannot attest to a current model rating. Test records can restrict eligibility, change priority or simulate rating drift. Lower numeric priority wins, then greater available KiB, then ascending peer ID. If no server qualifies, `ValueError("NO_MATCH")` stops the task. There is no weaker route or cloud fallback.

两份宿主服务记录默认优先级为 1，采用[历史实验评分](../../docs/V06-ROUTING.md) 100。这些是离线策略输入。来宾仅上报内存，入选后仍须在本机重新执行分类器检查。宿主无法证明模型的实时评分。测试记录可收紧资格、更改优先级或模拟评分变化。优先级数值小者优先，再按可用 KiB 降序、节点名升序选择。没有合格节点时以 `ValueError("NO_MATCH")` 终止，不降级或转向云端。

## One live invocation / 一次实际调用

Use one `Session()` for the whole exchange. The 240-second deadline starts at construction. The shorter 60-second lease starts at reservation and ends at dispatch. Both use a monotonic clock and expire at the exact deadline.

整个过程共用一个 `Session()`。总时限为创建起 240 秒，从预留到派发另限 60 秒。两者均使用单调时钟，到点即过期。

| Call / 调用 | Host responsibility / 宿主职责 |
| --- | --- |
| `require(phase, peer=None)` | Check the active phase and policy after waits and before relay steps. Supply the server ID for server checks. / 等待完成后、中继操作前复核当前阶段与策略。检查服务器时传入其编号。 |
| `peer = reserve(offers)` | Move from `NEW` to `RESERVED` under a lock. Hold the sole report credit. / 加锁选择节点并预留唯一额度。 |
| `dispatch(peer, offers)` | Call immediately before sending the sample. Recheck the peer, offers and grants. Pass updated trusted snapshots via `policy=` or `services=` if needed. A stale selection stops here. Success enters `DISPATCHED`. / 在发送样本前复核节点、资源与授权，可传入最新可信策略或服务快照。选择过期即终止，成功后进入已派发阶段。 |
| `settle(peer)` | Call only after verifying the result and Micro acknowledgment for this invocation. Record `SETTLED` with zero cost. / 核验本次结果和 Micro 回执后才可调用，记录零费用结算。 |
| `abort()` or `revoke()` | Stop on relay failure or revocation. Before dispatch, release the hold and record `REJECTED`. After dispatch, keep it as `UNKNOWN`. Terminal states never reopen. / 中继失败或撤权时停止。派发前释放额度并记录拒绝，派发后保留额度并标记结果未知。终态不可重开。 |

On any exception, abort and stop. A missing, wrong or late acknowledgment cannot justify a second dispatch. The host must reconcile an unknown result before considering another invocation. `audit()` returns an immutable in-process decision with the reason, candidate checks, selection and settlement. Keep it inside the trusted lab role. The session provides no transport, independent authentication, durable accounting, restart protection, automatic reconciliation or formal CTS result.

出现异常时调用 `abort()` 并终止。回执缺失、不符或超时都不能作为再次派发的依据。宿主须先核实未知结果，再考虑新的调用。`audit()` 返回进程内不可变记录，包含决策原因、候选检查、所选节点和结算状态。记录仅限可信实验角色使用。会话不提供传输、独立认证、持久记账、重启防重放、自动对账或正式 CTS 结论。
