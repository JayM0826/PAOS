# 异常停机后的域恢复 / Domain recovery after an unexpected stop

**先停止派发。** 受信 Linux 操作者须先阻止新请求，停止调度器和旧工作进程，确认
所有写入方都已退出。核对 [Core 私有路径与域名](GENERAL-CORE.md)，保留回滚日志。
该命令只更新本地域记录，无法终止进程、阻断其他设备或证明外部操作是否发生。

**Stop dispatch first.** The trusted Linux operator must block new requests,
stop the scheduler and old workers, and verify that all writers have exited.
Check the [private Core path and owner](GENERAL-CORE.md). Preserve the rollback
journal. This command changes local records only. It cannot terminate processes,
fence other devices or determine whether an external action took place.

## 执行一次 / Run once

对可写的 v2 活动库执行以下命令。普通打开不会自动恢复。只读连接和归档库禁止恢复。
显式升级 v1 时，`system-upgrade` 会在迁移事务中执行同样的停派处理。

Use a writable live v2 store. Opening it normally leaves dispatch state intact.
Read-only connections and archives reject recovery. An explicit v1 upgrade
through `system-upgrade` applies these same changes within its migration transaction.

```sh
printf '%s\n' '{"op":"store_info"}' '{"op":"recover_interrupted"}' |
  paos system-open "$DB" "$OWNER"
```

检查每行回复。下例中运行中的任务有一个，活动授权有三个，运行中的服务有两个。
授权数包含未提交任务的授权，每项只计算一次。

Check each reply. This example has one running task, three active grants and two
running services. Grants count once each, including grants issued before submission.

```jsonl
{"ok":{"version":2,"archived":false}}
{"ok":{"interrupted":1,"revoked":3,"stopped":2}}
```

| 计数 / Count | 变化 / Transition | 逐条审计事件及对象 / Event and subject per row |
| --- | --- | --- |
| `revoked` | 全部活动授权失效 / Disable every active grant | `revoke` · 授权 ID / grant ID |
| `interrupted` | 任务 / Task `RUNNING` → `UNKNOWN` | `task.interrupted` · 任务 ID / task ID |
| `stopped` | 服务 / Service `RUNNING` → `STOPPED` | `stop_service` · 服务 ID / service ID |

同一个 SQLite 立即事务提交上述变化和事件。任一写入失败则整次回滚。若回复丢失，
保持停派并核对 `events`、`inspect`、`hold` 和 `list_services`。其间没有新变更时，
再次运行返回三个零且不新增事件。恢复派发后重跑会撤销新授权、打断新工作。

One SQLite immediate transaction commits all changes and events together.
A write failure rolls back the operation. If the reply is lost, keep dispatch
paused and check `events`, `inspect`, `hold` and `list_services`. With no intervening
changes, another run returns three zeros and appends no events. Running it
after dispatch resumes revokes new grants and interrupts new work.

## 复核后再派发 / Review before resuming dispatch

- `UNKNOWN` 不重试。保留已完成步骤的回执、终态任务和身份绑定。旧工作进程即使迟到提交
  `finish` 也不能改写已中断的步骤。若完成先提交，恢复会保留该回执。
- 全部预留原样保留。确认尚未派发后才可用 `cancel_hold` 释放 `RESERVED`。
  `STARTED` 仍占用额度，取得实际凭据后再用 `settle` 对账。
- 原 `READY` 任务可查、可取消，旧授权已失效。查看已有回执，取消旧计划，
  复核身份和服务后按需启动，使用新任务 ID 和新授权规划剩余工作。

- Never replay `UNKNOWN` work. Completed step receipts, terminal tasks and identity
  bindings survive. A late `finish` cannot overwrite an interrupted step.
  If completion committed first, recovery preserves its receipt.
- All holds remain unchanged. Release a `RESERVED` hold with `cancel_hold` only
  after confirming no dispatch. A `STARTED` hold still consumes capacity.
  Reconcile with `settle` when actual evidence is available.
- Existing `READY` tasks remain inspectable and cancellable with invalid grants.
  Review prior receipts, cancel the old plan, verify identities and services,
  start services as needed and plan remaining work with a fresh task ID and grants.

Linux 离线回归测试 / Offline Linux regression tests

```sh
cargo test --offline --locked -p paos-core system::restart
```