# PAOS compatibility checks / PAOS 兼容性检查

[v0.7 Alpha · Executable subset / 可执行子集](UNIFIED.md) · Run `python3 -B -m cts.unified` in the Linux lab. This collects partial evidence for four cases. Formal catalog status is unchanged. / 在 Linux 实验环境中执行，收集四项用例的部分证据。正式目录判定不变。

[Batch 5](https://github.com/JayM0826/PAOS/issues/142) adds boot payload checks and re-evaluates placement after selection. The runner still collects **partial evidence for 12 of 118 definitions** in the [v0.5 catalog](../spec/tests/acceptance.json). All system cases remain `not_run`.

[第五批](https://github.com/JayM0826/PAOS/issues/142)补充了启动文件校验与选型后的重新评估。[v0.5 验收目录](../spec/tests/acceptance.json)中仍有 **12 项具备局部证据**，全部 118 项系统验收保持 `not_run`。

| Case / 用例 | Verified here / 本次检查 | Outside scope / 未覆盖 |
|---|---|---|
| CTS-014 | One mock call, 100 matching replays across a daemon restart, one quota unit, input rejection, conflict and revocation. / 一次模拟调用，跨后台重启重放 100 次，消耗一次额度，拒绝非法输入，验证冲突与撤权。 | The mock accepts only Celsius. No second valid argument set or external effect. / 仅支持摄氏度，没有第二套合法参数或外部执行。 |
| CTS-038 | QEMU boot and recovery logs, target, v2 build and image records. Re-read the live ISO kernel, initramfs and EFI region. Compare guest kernel releases with the build. / QEMU 启动与恢复日志、目标和第二版构建及镜像记录。重读现场 ISO 内核、初始文件系统和 EFI 区域，对照每次启动的内核版本。 | Legacy v1 archives support log replay only. No full reference distribution, physical port or production boot chain. / 旧版归档仅供日志回放。未覆盖完整发行版、实机适配与生产启动链。 |
| CTS-049 | Replay ext4 capacity, precommit, commit, recovery and migration cuts. / 回放 ext4 空间耗尽、提交前后中断、恢复及迁移中断。 | Physical power loss, controller caches, reclamation and reconciliation. / 真实断电、控制器缓存、回收与外部执行核对。 |
| CTS-104–107 | Recalculate each dimension from nine trials for three [fictional ratings](../tools/placement/evidence.json). Reject changed quantization, standard, missing dimensions, dataset and evaluator. Revoke and expire the only qualifying E3 report. / 用九轮模拟观测复算三份评级，拒绝量化、标准、维度、数据集及评价者异常，检查唯一达标 E3 报告的撤销与过期。 | Independent laboratories, authenticated issuers, benchmark quality and real devices. / 独立实验室、签发者认证、基准质量与真实设备。 |
| CTS-110, CTS-118 | Compare [25 decisions](../tools/placement/README.md). A separate required operation has three affordable plans. Local-first selects the device. Economy selects the peer, then the cloud with transfer permission and the peer again after revocation. A local-only offline request and an unauthorized pin both fail. / 比较 25 个决策。另用三项可负担的必需模型方案，验证本机优先、经济模式选个人域、授权后选云端、撤权后重选个人域。仅限本机且本机离线或固定未授权端点时无匹配。 | Simulated costs and grants. No model run, upload, budget hold, settlement or atomic check at a real sender. / 使用模拟价格与授权，未运行模型、上传、冻结预算、结算或在真实发送端执行原子检查。 |
| CTS-112/113/117 | Validate all five declaration modes, reject malformed or changed revisions and compare two [directory clients](../tools/service_directory/README.md) through pagination, hidden entries, denied calls and separate revocation. The original exchange still expires. [Separate ratings](../tools/placement/directory-evidence.json) exercise a common clock, re-selection, withdrawal and expiry. / 校验五种声明，拒绝格式异常或沿用旧批准的修订。对比两个目录客户端的分页、隐藏条目、调用拒绝和独立撤权。原样例仍会过期。[独立评级](../tools/placement/directory-evidence.json)覆盖同一时钟下的重选、撤权与过期。 | Two roles in one process. No independent app, authenticated publisher, live directory or dispatch. / 同一进程模拟两个角色，未接入独立应用、发布者认证、在线目录或执行。 |

## Reproduce / 复现

Use Python 3.11+ in a clean checkout. The intelligence suite and its tests need the [spec dependencies](../spec/requirements.txt). Run the pilot as an ordinary Linux user with a writable private temporary directory under `/tmp`. Run the boot check immediately after [live verification](../.github/workflows/qemu-boot.yml) with the same checkout, ISO and evidence directory. Logs alone cannot repeat the live byte comparison.

使用 Python 3.11 及以上版本和干净检出。智能检查及其测试需要[规范依赖](../spec/requirements.txt)。原型检查须用 Linux 普通账户，可在 `/tmp` 下创建私有临时目录。启动检查须紧接[现场验证](../.github/workflows/qemu-boot.yml)，使用相同提交、ISO 和证据目录。只凭日志无法重做镜像字节比对。

```sh
python3 -B -m unittest discover -s cts
python3 -B cts/run.py --require-clean intelligence
cargo build --workspace --locked
python3 -B cts/run.py --require-clean pilot ./target/debug
python3 -B cts/run.py --require-clean boot "$lab/evidence" "$PAOS_ARCH" "$lab/images/paos-$PAOS_ARCH.iso"
```

## Reading the evidence / 如何核验证据

- CI saves `paos-cts-intelligence`, `paos-cts-pilot-<arch>` and `cts-partial.json` inside each QEMU archive. Use complete JSON from successful jobs. A PR may run on a temporary merge commit. / CI 保存智能与原型报告，QEMU 归档内含启动报告。仅采用成功作业的完整 JSON。PR 可能使用临时合并提交。
- `paos-partial-evidence-1` records the Git revision, platform, case IDs, requirements, definition hashes and observations. A definition change stops the runner. The hash uses SHA-256 over sorted compact JSON with default Python ASCII escapes. / 报告记录检出提交、平台、用例、需求、定义摘要与观察结果。定义变化会停止运行。摘要采用排序紧凑 JSON、Python 默认 ASCII 转义和 SHA-256。
- CI checks Git status before and after. `--require-clean` rejects tracked changes and visible untracked paths. Boot excludes the separately checked historical checkout. Ignored files and toolchains are outside this check. Without the flag, local changes set `checkout_clean=false`. A revision change always stops reporting. / CI 在前后检查 Git 状态，严格模式拒绝已跟踪改动及可见的未跟踪路径。启动实验单独核验历史检出。忽略文件和工具链不在此检查内。省略严格参数时本地改动标记为非干净检出。提交变化一律停止出报告。
- Reports are unsigned and require independent review. Keep `coverage=partial`, `review=pending`, `system_cts_pass=false`. / 报告未经签名，须独立复核。保留局部覆盖、待评审及未取得系统通过结论的标记。
