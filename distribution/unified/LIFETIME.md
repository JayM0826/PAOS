# 第 103 批 · 双端凭据有效期 / Batch 103 · Paired credential lifetime

## 启动和续期预检

[有效期策略](lifetime.py)只计算时间。调用方先按[配发规则](PROVISION.md)核验两端相同的 CA、证书链、角色、私钥和对端指纹，再从同一份已验证快照提取公共证书的有效期。准入检查应在持有双卷锁时、写入启动标记和启动来宾之前完成。等待、重试或换入候选凭据后，用新时间重新检查完整集合。正数余量只满足时间条件，不能替代设备授权、撤销检查或持久任务的恢复判断。

| 模式 / Mode | 计划跨度 / Scheduled span | 无额外任务时的要求 / Required without extra work |
| --- | ---: | ---: |
| `once`, `smoke`, `reconnect` | 0 s | 28,800 s |
| `endurance` | 28,800 s | 29,880 s |

保留既有 28,800 秒下限。另算 120 秒启动、900 秒采集余量、模式计划跨度、额外持久任务总时长以及 60 秒退出，取两者最大值。启动和退出余量为策略预留，未实测。采集余量对应 [Trial](run.py) 的采集窗口。额外任务以秒计，向上取整，不能重复计算已计入计划的时间。默认零只适用于没有额外任务的启动。任务耗时未知时必须拒绝，调用方还要独立保证运行时限足够。

`validity` 必须是只含下列三项的普通字典。每项为 `(not_before, not_after)` 整数元组，均采用 UTC Unix 秒。时钟和证书时间须为正整数，最大为 9999 年最后一秒。传入当前可信秒 `now` 和最近可信时间下限 `previous`，首次可使用读取前的可信采样。任一时钟无效、时钟回拨到下限之前、有效期缺失、尚未生效或已到期，均抛出 `LifetimeError`。所有证书当前有效，但最早截止时间小于或等于启动预算终点时，抛出子类 `RenewalRequired`，其 `.budget` 可用于解释不足。两类异常都禁止启动。

## Launch and renewal preflight

The [policy](lifetime.py) only evaluates time. First follow [provisioning](PROVISION.md) to verify the shared CA, chains, roles, private keys and reciprocal pins. Read the three public validity intervals from those same verified snapshots. Run the check under both volume locks before recording a pending launch or starting guests. Recheck the complete set with fresh time after a delay, retry or proposed replacement. Time coverage alone grants no device permissions and does not resolve revocation or pending work.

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

纯函数不读取时钟、密钥或卷，不签发或切换凭据，不自动续期。它无法发现可信时钟与下限同时被回滚，也无法预测之后的时钟跳变和暂停。每次握手仍需实时验证证书。测试只覆盖策略，无实机或耐久运行结论。

These functions read no clocks, keys or volumes. They never issue, replace or automatically renew credentials. They cannot detect joint rollback of the clock and its lower bound or predict future time jumps and pauses. Each handshake still needs live certificate verification. Tests cover policy only, with no hardware or endurance claim.

```sh
python -B -W error -m unittest distribution.unified.test_lifetime
```
