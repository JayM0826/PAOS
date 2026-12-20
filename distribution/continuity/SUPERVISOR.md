# One supervised median / 监管一次中位数计算

A trusted local operator supplies one private [Core client](client.py) per active
task, the reviewed absolute [worker](WORKER.md) path and synthetic integers.
Never interleave requests on a shared command stream. For the
single-step `stats` task in the [Core example](../../docs/GENERAL-CORE.md),
`supervisor.run(client, binary, "t", [19, 7, 3, 11, 23])` returns `11` after Core
commits the string `"11"`. Call it once after submission. The supervisor handles
claim through finish. This local calculation uses no budget hold, model or network.

受信本地操作者为每个运行中任务提供独立的私有 [Core 客户端](client.py)、经审核的
[工作进程](WORKER.md)绝对路径和合成整数。禁止在同一命令流交错并发请求。
使用 [Core 示例](../../docs/GENERAL-CORE.md)中的单步 `stats`
任务，在提交后调用一次 `supervisor.run(client, binary, "t", [19, 7, 3, 11, 23])`。
监管器负责从领取到完成的步骤，Core 提交字符串 `"11"` 后函数返回整数 `11`。
本地计算无需额度预留、模型或网络。

| Boundary / 边界 | Outcome / 结果 |
| --- | --- |
| Before claim / 领取前 | Require one ready step at index 0, service `stats` running with capability `stats.median`. Core fixes that binding for life and enforces queue order and grants. / 必须只有一个就绪步骤，序号为 0，运行中的服务 `stats` 绑定能力 `stats.median`。Core 固定该绑定并核验队列顺序与授权。 |
| After claim / 领取后 | Check authority before sending samples and before submitting the result. Core checks again inside `finish`. Revocation may race with computation, so the child can finish computing while the result is discarded. / 发出样本和提交结果前均验权，Core 在 `finish` 事务中再次核验。撤权可能与计算并发，此时即使子进程算完也会丢弃结果。 |
| Failure / 失败 | After a confirmed claim, try `interrupt` for this task and index only. A successful interruption leaves `UNKNOWN`. Never retry or call `fail_service` because the service may have restarted. / 确认领取后若出错，仅对本任务及原序号尝试 `interrupt`。中断成功后状态为 `UNKNOWN`。禁止重试，服务可能已重启，因此不调用 `fail_service`。 |
| Missing reply / 回应丢失 | Never interrupt an unconfirmed claim. A lost finish reply may hide a committed receipt. Inspect from a fresh session and follow operator recovery for unresolved work. / 未确认领取时不得中断，完成回应丢失也可能已经提交回执。用新会话检查，并按操作员恢复流程处理未决任务。 |

The operator binds the samples and executable to the intended task outside
Core. The stored plan contains neither sample content nor a binary digest.
This optional host check leaves the in-process host and boot images unchanged.
See the [partial coverage](../../docs/TRACEABILITY.md) for batch 68. CTS-003,
CTS-059 and CTS-060 remain `not_run`.

操作者在 Core 外核对样本和程序是否属于该任务。库内计划不含样本内容或程序摘要。
此选配宿主验证不改变进程内宿主或启动镜像。第 68 批的[覆盖范围](../../docs/TRACEABILITY.md)
仅为局部验证，CTS-003、CTS-059 和 CTS-060 仍为 `not_run`。

## Reproduce / 复验

From the repository root on isolated Linux x86-64, use an ordinary account,
Python 3.11+, a C compiler, [TLS fixtures](TRUST.md) generated with OpenSSL
and the absolute path to the reviewed Rust CLI.
The tests compile the worker and a separate crash fixture in a private temporary
directory. Without `PAOS_CORE_CLI` the process tests are skipped.

在隔离的 Linux x86-64 环境中，使用普通账号、Python 3.11 及以上版本、C 编译器、
由 OpenSSL 生成的 [TLS 夹具](TRUST.md)和
受审 Rust CLI 的绝对路径，从仓库根目录运行。测试在私有临时目录编译工作进程和
单独的崩溃夹具。未指定 `PAOS_CORE_CLI` 时会跳过进程测试。

```sh
export PAOS_CORE_CLI=/inputs/paos
unshare --user --map-current-user --keep-caps --net -- \
  setpriv --no-new-privs --bounding-set=-all --inh-caps=-all --ambient-caps=-all \
  python3 -B -W error -m unittest -v distribution.continuity.test_supervisor
```
