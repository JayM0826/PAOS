# 第 103 批 · 双端凭据有效期 / Batch 103 · Paired credential lifetime

## 启动和续期预检

配发策略和运行时分别检查。启动器以单调时钟给 QMP 建连预留 120 秒。进入采集后，来宾启动日志、QMP 读写、断网等待、计划等待和按键派发共用一个绝对截止时间。超时停止并保留已有的未决标记。60 秒退出余量用于预算，不能保证宿主在此时间内完成所有清理。

Admission and runtime use separate checks. QMP startup has a 120-second monotonic budget. The collector then shares one absolute deadline with guest boot logs, QMP reads and writes, reconnect waits, scheduled waits and key dispatch. Expiry stops the trial and preserves any pending marker. The 60-second shutdown reserve is a planning allowance, not a guarantee that all host cleanup finishes in that time.

[启动器](run.py)在运行目录加锁后创建 `provision.LaunchWindow(mode)`，将同一对象交给 `create`（仅首次）和 `open_pair`。[配发模块](provision.py)沿用[配发规则](PROVISION.md)中的证书链、角色、私钥及指纹核验和 OpenSSL 八小时检查。它从两份已密封的快照读取 OpenSSL 3 输出的 UTC 起止时间，要求两端 CA 摘要与期限都相同、指纹互指，再用[有效期策略](lifetime.py)检查共同 CA 与两张叶证书。单独调用配发接口未传入 `window` 时按 `once` 检查。

持有双卷锁期间，启动器在创建启动目录和写入 `pending` 之前调用 `window.recheck()`，同步待定标记后、启动来宾前再次调用。复核只使用本次核验的三个时间区间和新的时钟采样。配发及复核错误均以 `ProvisionError` 停止流程。保留已有卷和待定标记，禁止自动重试或重新签发。离开 `open_pair` 后不能继续用旧结果复核。离线审计仍按原规则核验证书，不要求覆盖未来的启动时间。

| 模式 / Mode | 计划跨度 / Scheduled span | 无额外任务时的要求 / Required without extra work |
| --- | ---: | ---: |
| `once`, `smoke`, `reconnect` | 0 s | 28,800 s |
| `endurance` | 28,800 s | 29,880 s |

保留既有 28,800 秒下限。另算 120 秒启动、900 秒采集余量、模式计划跨度、额外持久任务总时长以及 60 秒退出，取两者最大值。启动和退出余量为策略预留，未实测。采集余量对应 [Trial](run.py) 的采集窗口。额外任务以秒计，向上取整，不能重复计算已计入计划的时间。默认零只适用于没有额外任务的启动。任务耗时未知时必须拒绝，调用方还要独立保证运行时限足够。

`validity` 必须是只含下列三项的普通字典。每项为 `(not_before, not_after)` 整数元组，均采用 UTC Unix 秒。时钟和证书时间须为正整数，最大为 9999 年最后一秒。传入当前可信秒 `now` 和最近可信时间下限 `previous`，首次可使用读取前的可信采样。任一时钟无效、时钟回拨到下限之前、有效期缺失、尚未生效或已到期，均抛出 `LifetimeError`。所有证书当前有效，但最早截止时间小于或等于启动预算终点时，抛出子类 `RenewalRequired`，其 `.budget` 可用于解释不足。两类异常都禁止启动。

## Launch and renewal preflight

The [launcher](run.py) creates a `provision.LaunchWindow(mode)` under the run lock and passes it to `create` on first use and to `open_pair` on every launch. [Provisioning](provision.py) keeps the [existing checks](PROVISION.md) on chains, roles, keys, fingerprints and the eight-hour OpenSSL floor. It obtains UTC dates from OpenSSL 3 on both sealed snapshots, requires matching CA digests and dates and reciprocal pins, then applies the [policy](lifetime.py) to the shared CA and both leaves. Standalone provisioning calls without a `window` use the `once` floor.

Under both volume locks the launcher calls `window.recheck()` before creating the launch directory and writing `pending`, then again after syncing the marker immediately before starting guests. Each check uses the three verified intervals and a fresh clock sample. A provisioning or recheck error stops the launch with `ProvisionError`. Preserve existing volumes and any pending marker. Never retry or reissue automatically. A recheck outside `open_pair` cannot use stale results. Offline audit keeps its existing certificate checks without requiring coverage for another launch.

Keep the 28,800-second floor. Take the larger of that floor and the sum of 120 seconds for startup, 900 seconds of collector margin, the scheduled span, additional persistent work and 60 seconds for shutdown. Startup and shutdown reserves are policy choices. The collector margin follows [Trial](run.py). Round additional work up to whole seconds and exclude time already scheduled. Use zero only if there is no additional work. Reject unknown durations and ensure runtime limits independently cover scheduled work.

Supply a plain dictionary of exactly three integer tuples `(not_before, not_after)`. Supply trusted UTC Unix seconds for `now` and the last trusted lower bound `previous`. On first use, sample the trusted clock before reading the credentials. Timestamps must be positive whole seconds through the last second of year 9999. Invalid clocks, rollback below the lower bound, missing intervals, future validity and expired credentials raise `LifetimeError`. If all credentials are currently valid but the earliest expiry is at or before the launch deadline, `RenewalRequired` exposes `.budget` for diagnostics. Both exceptions deny launch.

## 合成示例与边界 / Synthetic example and limits

```python
from distribution.unified import lifetime

now = 1_800_000_000
validity = {
    "ca": (now, now + 86_400),
    "desktop": (now, now + 72_000),
    "edge": (now, now + 30_000),
}
budget = lifetime.preflight("endurance", validity, now=now, previous=now - 1, task_seconds=60)
assert budget.expires_at == now + 30_000
assert budget.remaining_seconds == 30_000
assert budget.required_seconds == lifetime.required_seconds("endurance", task_seconds=60)
assert budget.surplus_seconds == 60
```

仅信任实验宿主的 UTC 时钟与私有文件系统。宿主比较纳秒采样，以下次启动时两卷最近写入时间和此次此前采样的最大值为下限。有效期按整秒判断。检测不到整组回滚、采样间的短暂跳变或之后的暂停。时间余量不授予权限，不解决撤销或未决任务，也不提供轮换。每次握手仍需实时验证证书。单元测试和无特权 Linux 临时卷测试不证明实机启动或长测结果。

This assumes a trusted lab host UTC clock and private filesystem. The host compares nanosecond samples against earlier samples in this run and the latest modification time of either volume across runs. The policy evaluates whole seconds. Joint rollback, brief jumps between samples and future pauses can escape detection. Coverage grants no permissions, resolves no revocation or pending work and provides no rotation. Each handshake still needs live certificate verification. Unit tests and unprivileged Linux disposable-volume checks give no hardware or endurance result.

```sh
python3 -B -W error -m unittest distribution.unified.test_lifetime distribution.unified.test_provision distribution.unified.test_run
```
