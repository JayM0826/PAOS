# PAOS compatibility checks / PAOS 兼容性检查

[Batch 3](https://github.com/JayM0826/PAOS/issues/138) adds executable **partial** checks for three entries in the [v0.5 catalog](../spec/tests/acceptance.json). Reports use `paos-partial-evidence-1`. Each includes the checked-out Git revision, host platform, case IDs, REQ links, definition hashes and measured observations. The case hash covers sorted compact JSON with Python's default ASCII escaping. A definition change stops the runner until reviewed.

[第三批](https://github.com/JayM0826/PAOS/issues/138)为 [v0.5 验收目录](../spec/tests/acceptance.json)中的三项提供可执行的**局部**检查。`paos-partial-evidence-1` 报告记录检出提交、执行平台、用例编号、需求关联、定义摘要与实测结果。定义摘要使用按键排序、无多余空格、沿用 Python 默认 ASCII 转义的 JSON。定义变化时检查程序会停止，等待复核。

| Case / 用例 | Verified here / 本次检查 | Outside scope / 未覆盖 |
|---|---|---|
| CTS-014 | One simulated call, 100 matching replays across a daemon restart, one quota unit, invalid unit refused, binding conflict and revocation recorded. / 一次模拟调用，跨后台重启重放 100 次，消耗一次额度，拒绝无效单位，记录绑定冲突与撤权。 | The mock accepts only Celsius. Other units fail at input. No second valid argument set or provider-side effect. / 原型仅支持摄氏度，其他单位在输入阶段被拒。没有第二套合法参数或外部执行。 |
| CTS-038 | QEMU boot and recovery logs, target, build and live ISO digest. / QEMU 启动与恢复日志、目标、构建及现场镜像摘要。 | Full reference distribution, device qualification and production boot chain. / 完整参考发行版、实机认证与生产启动链。 |
| CTS-049 | Replay the lab's ext4 capacity, precommit, commit, recovery and migration cut checks. / 回放实验环境中的 ext4 空间耗尽、提交前后中断、恢复及迁移中断检查。 | Physical power failure, storage controller caches, reclamation policy and provider reconciliation. / 真实断电、存储控制器缓存、回收策略与外部执行核对。 |

## Reproduce / 复现

Use Python 3.11+ in a clean checkout. Run the pilot as an ordinary Linux user with a writable private temporary directory under `/tmp`. For boot, use the same checkout, live ISO and evidence directory immediately after [the lab's live verification](../.github/workflows/qemu-boot.yml). An archived log bundle alone cannot reproduce the ISO check.

使用 Python 3.11 及以上版本和干净的检出目录。原型需要 Linux 普通用户，可在 `/tmp` 下创建私有临时目录。启动检查须紧接[实验室现场验证](../.github/workflows/qemu-boot.yml)，使用同一提交、现场 ISO 和证据目录。单独下载日志无法重做镜像字节校验。

```sh
python3 -B -m unittest discover -s cts
cargo build --workspace --locked
python3 -B cts/run.py pilot ./target/debug
python3 -B cts/run.py boot "$lab/evidence" "$PAOS_ARCH" "$lab/images/paos-$PAOS_ARCH.iso"
```

The Linux job uploads `paos-cts-pilot-<arch>`. QEMU includes `cts-partial.json` in its evidence bundle. A failing check exits nonzero. Use only successful jobs with complete JSON. For PRs the checkout can be GitHub's test merge commit. Reports are unsigned and require independent review. `coverage=partial`, `review=pending` and `system_cts_pass=false` never change the 118 `not_run` entries.

Linux 作业上传 `paos-cts-pilot-<arch>`，QEMU 证据包内含 `cts-partial.json`。失败时返回非零退出码。仅采用成功作业的完整 JSON。PR 检出的可能是 GitHub 临时合并提交。报告未经签名，需独立评审。标记为局部覆盖、待评审、未取得系统通过结论，118 项 `not_run` 保持不变。
