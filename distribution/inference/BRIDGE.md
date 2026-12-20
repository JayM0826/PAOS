# What can a classification authorize? / 分类结果能授权什么？

The public [status-v1 case](ratings.py) “show memory usage” matches the fixed query in [PC Live](../pc/query.c) reused by [Fabric](../fabric/route.c). Run the [compatibility check](test_boot_bridge.py) from the repository root on trusted Linux. Use the [loopback lab](FIXTURE.md), an ordinary account, GCC and a private temporary filesystem that permits execution.

公开的 [status-v1 样例](ratings.py) “show memory usage” 与 [PC Live](../pc/query.c) 中的固定查询相同，[Fabric](../fabric/route.c) 复用这一查询。在可信 Linux 中从仓库根目录执行[兼容性检查](test_boot_bridge.py)。准备[回环实验环境](FIXTURE.md)、普通账户、GCC 和允许执行程序的私有临时文件系统。

```sh
python3 -B -m unittest distribution.inference.test_boot_bridge
```

The standard test runs the loopback demo. Passing its bare `system` label to the [Edge operation budget](../fabric/service.py) or [sample and result parsers](../fabric/jobs.py) must fail. The [PC policy harness](../pc/test_query.py) feeds that label to the C decision code. Even a subsequent confirmation must yield zero read grants.

常规测试运行回环演示。将单独的 `system` 标签传给 [Edge 操作预算](../fabric/service.py)或[样本与结果解析器](../fabric/jobs.py)时，两者都必须拒绝。[PC 策略测试程序](../pc/test_query.py)再将标签传入 C 决策代码，即使随后确认，读取授权次数也须为零。

## Include the reviewed Rust CLI / 加入已审核的 Rust CLI

Only when opting into local inference, supply the absolute path of a reviewed Linux `paos` executable. The [hardware gate](HARDWARE.md) must pass. The example uses the same CLI path as the image builder.

仅在主动启用本地推理时，提供已审核的 Linux 可执行文件 `paos` 的绝对路径。[硬件准入检查](HARDWARE.md)必须通过。下例沿用镜像构建器的 CLI 路径。

```sh
python3 -B -m distribution.inference.test_boot_bridge --local-cli /inputs/paos
```

The full [demo](demo.py) evaluates both paths, selects the loopback service, then exercises the local `intent-hex` classifier separately. Both labels must match and must fail the same authorization checks. A second Rust interface, `route-standard`, produces the complete routing frame for comparison.

完整[演示](demo.py)评测两条路径，先选中回环服务，再单独调用本机 `intent-hex` 分类器。两个标签必须一致，且均不能通过上述授权检查。另调用 Rust 的 `route-standard` 接口生成完整路由帧，作为对照。

| C policy input / C 策略输入 | Expected decisions / 预期决策 |
|---|---|
| Complete frame / 完整路由帧 | Suggest only, zero grants / 仅给出建议，零次授权 |
| Revoke before confirmation / 确认前撤权 | Deny, zero grants / 拒绝，零次授权 |
| Confirm twice / 连续确认两次 | One grant in total / 合计一次授权 |

The harness counts decisions in memory. It never performs the memory read. This host check does not boot a guest, connect to a public provider or install the inference pilot in a system image. The [guest network experiment](../fabric/RUN.md) remains separate.

测试程序在内存中统计决策，不执行获准的内存读操作。此次宿主检查不启动来宾、不连接外部模型服务，也未将推理试验装入系统镜像。[来宾网络实验](../fabric/RUN.md)仍单独验收。
