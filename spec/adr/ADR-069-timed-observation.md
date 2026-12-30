# ADR-069 · Observe on a schedule without gaining authority / 定时观测不授予权限

[Event memory / 事件记忆](ADR-068-event-memory.md) · [Plan / 计划](../../management/PLAN-401-410.md) · [Evidence rules / 证据规则](../../management/BATCHES.md)

Apply REQ-009, REQ-010, REQ-012 and REQ-019 in the trusted local Full domain. Extend the ADR-068 preference with a bounded timed observation. Preserve the existing canonical contracts and formal CTS status. / 在可信本地 Full 域应用 REQ-009、REQ-010、REQ-012 与 REQ-019，为 ADR-068 偏好增加有界定时观测。保持现有规范契约与正式 CTS 状态。

## Decision / 决策

An observation reads only local metadata. It never calls Core, never debits a grant, never arms an action and never touches the network. A schedule is a preference, not permission. / 观测只读取本地元数据，不调用 Core、不扣授权次数、不预置动作、不联网。时间表是偏好，不是权限。

| Element / 要素 | Scope / 范围 | After restarting / 重启后 |
|---|---|---|
| Schedule / 时间表 | Actor, document, interval, deadline, last observation, count / 主体、文档、间隔、截止时刻、上次观测、次数 | Continue only if enabled, unexpired and below capacity / 仅在已启用、未过期且未达上限时继续 |
| Observation / 观测记录 | Time, document version and byte count; capped per watch / 时刻、文档版本与字节数，每条规则限存 | Retained as history; nothing to replay / 作为历史保留，无可重放项 |
| Policy change / 策略变化 | Owner reschedules with a new interval; the prior interval and observation count are recorded / 操作员以新间隔重设时间表，记录旧间隔与观测计数 | History retained; takes effect only through a new explicit schedule / 历史保留，仅经新的显式时间表生效 |
| User stop / 用户中止 | Owner stops immediately; the schedule clears and the stop time is recorded / 操作员立即中止，清除时间表并记录中止时刻 | Stays stopped; resuming requires a new explicit schedule / 保持中止，恢复须新的显式时间表 |

### Bounds / 边界

1. **Bounded window / 有界窗口** · `every` is an integer from 1 to 86400 seconds. `until` must exceed the current clock and may not exceed it by more than 604800 seconds. At most 16 observations are retained per watch; reaching the cap clears the schedule without disabling the watch. / `every` 为 1 至 86400 秒的整数。`until` 须晚于当前时钟且不超过 604800 秒。每条规则至多保留 16 次观测，到达上限即清除时间表，观察规则本身仍启用。
2. **One writer / 单一写入者** · A resident service thread waits on the domain lock for the earliest due time and records under that same writer; no user command is required and no busy polling occurs. A missed period collapses into one observation. During clock rollback the timer waits before retrying. The owner can still stop a schedule using the saved clock watermark. / 常驻服务线程在域锁上等待最早到期时刻，并以同一写入者记录；无需用户命令，不忙轮询。错过的周期合并为一次观测。时钟回拨时等待重试，不采样。操作员仍能中止时间表，此时以持久保存的时钟水位记录中止时间。
3. **Clock / 时钟** · Use the domain identity clock. A newly set schedule is due immediately. Later samples require at least `every` seconds since the last sample. The deadline is inclusive. Expiry takes precedence over catch-up. / 使用域身份时钟。新时间表首次观测立即到期，后续采样须距上次至少 `every` 秒。截止秒仍有效，过期后不补采。
4. **No authority / 无授权** · A changed version seen by an observation sets a review flag in the view. Review, arms, grants and execution remain separate owner decisions under ADR-068. An observation never dispatches a task or spends inference budget. / 观测发现版本变化仅在视图中置复核标记。复核、预置、授权与执行仍按 ADR-068 由操作员另行决定。观测不派发任务、不消耗推理预算。
5. **Control / 控制** · Pause suspends both edit triggers and scheduled ticks while keeping the schedule; resume continues an unexpired schedule without rearming. Stop clears the schedule and records the stop time; a later resume or restart never restores it, only a new explicit schedule does. Forget removes the preference and its observations while task receipts remain. Actor rotation clears schedules tied to the old generation. Rescheduling a full history keeps the eight most recent observations and continues the cumulative count. Replacing an active schedule retains up to eight interval changes. Reapplying `memory set` resets the watch history. / 暂停同时中止编辑触发与定时 tick，但保留时间表；恢复继续未过期的时间表，不重新预置动作。中止清除时间表并记录中止时刻，之后的恢复或重启不会还原，仅新的显式时间表可以。遗忘删除偏好及其观测，任务回执仍保留。主体轮换清除旧代次的时间表。历史记满后重设时间表保留最近八条观测并继续累计计数。替换有效时间表时最多保留八条间隔调整记录。重新执行 `memory set` 会重置观察历史。

The Full preview accepts synthetic documents of 1–80 printable ASCII bytes. The timer records the byte count with the same encoding as file inspection. A failure while saving observations stops the domain. Normal shutdown wakes and joins the timer before closing workers. / Full 预览仅接受 1 至 80 字节的可打印 ASCII 合成文档。计时器和文件检查使用相同编码统计字节数。保存观测失败时域停止服务。正常退出时先唤醒并等待计时线程结束，再关闭工作线程。

## Recovery and evidence / 恢复与证据

Read pre-extension volumes without schedules. Keep a private offline backup before writing new fields. An older reader may reject the extended record. On interruption, inspect saved state, observations and receipts before any further step. / 允许读取没有时间表的旧卷。写入扩展字段前保留私有离线副本。旧版可能拒绝扩展记录。中断后先检查保存状态、观测与回执，再决定是否继续。

Record the revision, profile, entry point, actor and clock source. Separate deterministic clock tests from idle sampling in the emulated Full guest and from same-volume restart recovery. None establishes sustained autonomy or qualifies PAOS for A4. / 记录提交、规格、入口、主体和时钟来源。区分确定性时钟测试、Full 仿真来宾空闲采样和同卷重启恢复。上述证据均不足以证明持续自治或授予 PAOS A4 等级。
