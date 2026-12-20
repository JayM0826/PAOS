# 跨进程恢复实验 / Recovery across launcher processes

每次命令只完成一次内存比较。进程退出后，两份状态卷和登记材料保留在同一个私有状态库。下一条命令重新启动 Desktop、Edge 和 Micro，检查两端设备标识、启动次数、任务完成计数及已有授权。Desktop 与 Edge 共用只读镜像，只有它们的卷会保存。Micro 每轮从固件冷启动。

Each invocation runs one memory comparison. Two volumes and their enrollment survive in a private vault after the launcher exits. A new process boots Desktop, Edge and Micro, then checks both device labels, boot counts, completion counts and the standing grant. Desktop and Edge share one read-only image and persist separate volumes. Micro cold-boots its firmware each time.

## 运行三轮 / Run three rounds

使用[构建环境](IMAGE.md)和[隔离仿真环境](RUN.md)，在仓库根目录以 Linux 普通用户运行。以下示例使用本地已审核的镜像、固件和配套 Rust Core 可执行文件。先将 `IMAGE`、`MICRO` 和 `PAOS_CORE_CLI` 设为它们的规范绝对路径。外部制品须通过可信渠道获取 SHA-256。对未知文件自行计算摘要无法认证来源。

Use the [build environment](IMAGE.md) and [isolated lab](RUN.md) from the repository root as an unprivileged Linux user. Set `IMAGE`, `MICRO` and `PAOS_CORE_CLI` to the canonical absolute paths of the reviewed local image, firmware and matching Rust Core executable. For external artifacts obtain the SHA-256 pins through a trusted channel. Hashing unknown files alone cannot establish provenance.

```bash
set -eu
umask 077
: "${IMAGE:?}" "${MICRO:?}" "${PAOS_CORE_CLI:?}"
image_pin=$(sha256sum "$IMAGE" | cut -d ' ' -f1)
micro_pin=$(sha256sum "$MICRO" | cut -d ' ' -f1)
lab=$(mktemp -d "$HOME/paos-resident.XXXXXXXX")
printf '%s\n' "$lab"
for round in 1 2 3; do
    mkdir "$lab/run-$round"
    flags=()
    if [ "$round" = 1 ]; then flags=(--create); fi
    python3 -B -m distribution.resident.durable \
        "$IMAGE" "$MICRO" "$lab/vault" "$lab/run-$round" \
        --image-sha256 "$image_pin" --micro-sha256 "$micro_pin" \
        --approve "${flags[@]}"
    python3 -B -m distribution.resident.inspect_store "$lab/vault" "$PAOS_CORE_CLI"
done
```

- 首轮使用 `--create` 创建此前不存在的状态库。父目录须由当前用户拥有且权限为 0700。每轮单独提供本用户拥有、组和其他人不可写的空输出目录，状态库与输出目录不可互相嵌套。
- Use `--create` only on the first launch. The vault path must initially be absent under an owner-only 0700 directory. Each output directory must be empty, owned by the caller and protected from group and other writes. Neither directory can contain the other.
- 每次的 `--approve` 批准本轮隔离测试。首次在来宾中按 A、Y、Enter、Q，授权重复比较后执行一次并退出。以后只按 Enter 和 Q。出现再次授权、身份变化、计数不一致或来宾异常会阻断提交。
- `--approve` authorizes this invocation of the isolated test. The initial guest sequence is A, Y, Enter, Q to grant repeated comparisons, run once and exit. Later launches send only Enter and Q. Re-granting, changed identities, inconsistent counts or guest errors prevent publication.
- 最多 32 轮，且证书必须仍然有效。实验使用短期登记、隔离模型模拟服务和虚拟设备，不连接外网，不写物理启动盘。
- The limit is 32 rounds while the short-lived enrollment remains valid. This lab uses a model fixture and emulated devices. It requires no external network or physical boot drive.

## 核对结果 / Check the evidence

| 启动进程 / Process | `boots` | `completed` | `tasks` | `grants` | 检查器 / Inspector `matched_receipts` |
| --- | ---: | ---: | ---: | ---: | ---: |
| 首次 / First | 1 | 1 | 1 | 1 | 1 |
| 恢复 / Resume | 2 | 2 | 1 | 0 | 2 |
| 再恢复 / Resume again | 3 | 3 | 1 | 0 | 3 |

启动器标准输出只有数字统计。`elapsed_ms` 覆盖本轮启动到来宾退出，不含制品准备和双卷提交。每轮输出目录含 `report.json` 与本轮 `boot-NN` 的两份串口日志和截图，NN 从 00 开始。报告中 `boot.generation` 指来宾身份代次，本实验始终为 1。检查器的 `generation` 指状态库已提交的轮数。检查器只读核对两端账本和回执。

Launcher stdout contains numeric counts and timing. `elapsed_ms` covers the guest round through shutdown and excludes artifact preparation and volume publication. Each output contains `report.json` and one `boot-NN` directory with both serial logs and captures, starting at 00. In the report, `boot.generation` is the guest identity generation and remains 1. The inspector’s `generation` counts published rounds. Inspection reads both ledgers and checks the paired receipts.

## 失败与信任边界 / Failure and trust limits

状态库含实验私钥与两端数据，应留在可信主机的私有目录，不得上传。启动前写入未决标记，只有两端有序退出、记录核对成功并完成双卷提交后才解除。异常中断可能保留未决标记，报告写入失败也可能发生在提交之后。保留现场并先用只读检查器核查。禁止清理未决标记、自动重试、强制恢复或覆盖原库。

The vault contains private lab keys and both guests’ data. Keep it private on the trusted host and never upload it. A pending marker precedes launch. It clears only after clean guest exits, evidence checks and publication of both volumes. Interruption can leave an unresolved marker. Report writing can also fail after publication. Preserve the state and run the read-only inspector first. Do not clear the marker, retry automatically, force recovery or overwrite the vault.

本实验验证有序退出后的跨进程恢复。宿主、用户账户与本地文件系统仍受信任。它不证明主机掉电恢复、防恶意回滚、真实硬件启动或任意故障下的分布式恰好一次执行。

This checks process-to-process recovery after orderly exits. The host, account and local filesystem remain trusted. Host power loss, malicious rollback, physical boot and distributed exactly-once guarantees remain outside this test.

```bash
python3 -B -W error -m unittest -v distribution.resident.test_durable
```

上述单元测试使用合成来宾记录和一次真实临时状态库中断测试。它不会启动 QEMU。 / These tests use synthetic guest records and an interrupted launch against a real temporary vault. They do not start QEMU.
