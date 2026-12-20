# 通用 Core 本地接口 / General Core local API

从空库注册服务、授权一个任务、预留额度、写回回执，并在新进程中确认结果。
适用范围是 Linux 上由一个受信操作系统账户管理的私有域。这里使用独立数据库，
与带预置数据的试点分开。

Start with an empty store, register a service, authorize a task, reserve capacity,
commit a receipt and verify it from a new process. This interface covers one
private domain under a trusted Linux account. Use a separate database from the
seeded pilot.

[进程内服务 / Service host](CORE-HOST.md) · [并行调度 / Worker pool](CORE-SCHEDULER.md) · [独立验收 / Acceptance checks](../distribution/corelab/ACCEPTANCE.md)

[身份与可信授权 / Identity and grants](IDENTITY.md) · [升级已有库 / Upgrade](CORE-UPGRADE.md) · [重启 / Restart](RESTART.md) · [受限进程 / Worker](../distribution/continuity/WORKER.md)

## 入口 / Entry points

| Linux CLI | Rust `paos_core::system` | 行为 / Behavior |
| --- | --- | --- |
| `paos system-init PATH OWNER` | `System::create_bound(path, owner)` | 新建空库并接受命令，拒绝覆盖 / Create an empty store and accept commands, refusing overwrite |
| `paos system-open PATH OWNER` | `System::open_bound(path, false, owner)` | 读写活动 v2 库 / Reopen a live v2 store for writing |
| `paos system-read PATH OWNER` | `System::open_bound(path, true, owner)` | 只读检查 v1 或 v2 库 / Inspect v1 or v2 read-only |
| `paos system-upgrade PATH OWNER` | `System::upgrade_bound(path, owner)` | 先停旧客户端，显式将 v1 升为 v2 / Explicitly upgrade v1 after stopping all old clients |

`{"op":"store_info"}` returns the integer `version` and boolean `archived`. The latter is a historical-copy marker. Only active v2 stores support writes and checks of current authority. New stores use v2. The local format is separate from protocol versions. Database filenames ending in `-journal`, `-shm` and `-wal` are reserved.

`{"op":"store_info"}` 返回整数 `version` 与布尔值 `archived`，后者标记历史归档。只有活动 v2 库支持写入和当前授权核验。新建库使用 v2。本地格式与通信协议分别版本化。库文件禁用 `-journal`、`-shm` 和 `-wal` 后缀。

CLI 在标准输入读取每行一个 UTF-8 JSON 对象。每条请求最多 16 KiB，末尾另加 LF。
每条命令独立提交，连续多行不构成一个事务。标准输出逐行返回
`{"ok":...}` 或 `{"error":"denied"}` 等结果。业务错误后仍可继续输入，
即使进程正常退出也要检查每行。启动、读写或分帧错误可能导致非零退出并在标准错误报告。
Rust 直接调用 `System::execute_json(line)` 返回 `Result<Value>`。

The CLI reads one UTF-8 JSON object per line from stdin, up to 16 KiB plus a
required LF. Each command commits independently. A stream of commands is not
atomic. Check every stdout line for `{"ok":...}` or an error such as
`{"error":"denied"}`. Command errors allow the stream to continue and can
accompany a zero exit code. Startup, I/O or framing failures can terminate
with nonzero status and a diagnostic on stderr. Rust callers receive
`Result<Value>` directly from `System::execute_json(line)`.

```json
{"op":"inspect","id":"t","receipts":true}
```

标识符（含域名和能力）由 1–96 个 ASCII 字母、数字或 `._:-` 组成。
字段名必须精确，拒绝未知字段及重复字段。错误码见
[Core 入口](../crates/paos-core/src/system/mod.rs) 和
[命令管道](../crates/paos-cli/src/system.rs)。

Identifiers, including owner and capability, contain 1–96 ASCII letters, digits
or `._:-`. Unknown and duplicate fields are rejected. See the
[Core entry point](../crates/paos-core/src/system/mod.rs) and
[CLI pipe](../crates/paos-cli/src/system.rs) for error codes
`denied`, `invalid`, `conflict`, `missing`, `exhausted`, `corrupt` and `sql`.

## 从空库跑通一次任务 / Run a task from an empty store

在 Linux 仓库根目录用已缓存的依赖构建，或将环境变量 `PAOS` 设为可信程序的
绝对路径并跳过构建。示例使用 Python 3，每条命令都启动新进程，退出时清理临时目录。
Python 计算本地中位数并报告结果，`start_service` 只更新注册表。
额度是测试单位，重复字母构成的 `binding` 仅用于示例。不会请求模型或产生实际费用。

Build from the repository root on Linux with cached dependencies, or skip the build
and set `PAOS` to the absolute path of a trusted binary. The Python 3 example opens a
new process for each command and cleans up its temporary directory on exit.
Python computes and reports the median locally. The CLI's `start_service` only
updates the registry. The budget uses test units and the repeated-letter
`binding` is a fixture. No model request or real charge occurs.

```sh
cargo build --locked --offline -p paos-cli --no-default-features
```

```sh
PAOS="${PAOS:-${CARGO_TARGET_DIR:-target}/debug/paos}" python3 - <<'PY'
import json, os, subprocess, tempfile
from pathlib import Path

with tempfile.TemporaryDirectory(dir="/tmp") as folder:
    store = str(Path(folder).resolve() / "core.db")

    def call(mode, op, **fields):
        cmd = [os.environ["PAOS"], "system-" + mode, store, "lab"]
        line = json.dumps(dict(op=op, **fields)) + "\n"
        result = subprocess.run(cmd, input=line, text=True, stdout=subprocess.PIPE, check=True)
        reply = json.loads(result.stdout)
        if "ok" not in reply:
            raise RuntimeError((op, reply))
        return reply["ok"]

    def write(op, **fields):
        return call("open", op, **fields)

    print(call("init", "status"))
    write("enroll", id="u", kind="user")
    write("enroll", id="d", kind="device")
    write("register", id="stats", device="d", capability="stats.median")
    write("start_service", id="stats")
    write("account", id="a", actor="u", limit=100)
    write("grant", id="g", actor="u", service="stats", task="t")
    write("submit", id="t", actor="u", priority=5, steps=[dict(service="stats", grant="g")])
    claim = write("claim", id="t")
    assert claim == {"service": "stats", "index": 0}
    step = dict(id="t", index=claim["index"])
    call("read", "check", **step)
    key = dict(account="a", task="t", index=claim["index"], invocation="i", binding="a" * 64)
    write("reserve", **key, ceiling=40)
    write("start_hold", **key)
    median = sorted([19, 7, 3, 11, 23])[2]
    write("settle", **key, actual=30)
    write("finish", **step, result=str(median))
    receipt = call("read", "inspect", id="t", receipts=True)
    balance = call("read", "balance", account="a")
    assert receipt["state"] == "DONE" and receipt["steps"][0]["result"] == "11"
    assert balance["remaining"] == 70
    print(receipt, balance)
    write("subscribe", id="audit")
    first = write("poll", id="audit", limit=2)["events"]
    assert first == write("poll", id="audit", limit=2)["events"]
    write("ack", id="audit", seq=first[-1]["seq"])
    assert write("poll", id="audit", limit=2)["events"][0]["seq"] > first[-1]["seq"]
PY
```

预期空库计数全为零，最终任务为 `DONE`，步骤 0 的回执为字符串 `"11"`，
可用额度为 70。未确认的事件会再次送达，确认后从下一条开始。

Expect all initial counts to be zero, a `DONE` task, a step 0 receipt of
`"11"` and 70 units remaining. Unacknowledged events recur until the cursor advances.

## 命令索引 / Command reference

每行用 `op` 指定一个操作。下表列出其余同级 JSON 字段，`?` 表示可选，
`R` 表示可用于 `system-read`。其余操作需要可写连接。

Set `op` to one operation per line. Tables list its sibling JSON fields.
`?` marks optional fields. Only rows marked `R` work with `system-read`.

### 身份、服务与授权 / Identity, services and grants

| op | 字段 / Fields | 约束 / Contract |
| --- | --- | --- |
| `enroll` | `id, kind` | `user` 或 `device` / `user` or `device` |
| `retire` | `id` | 停用身份并撤销相关授权，设备退役还会停止其服务 / Disable a principal, revoke affected grants and stop a retired device's services |
| `register` | `id, device, capability` | 有效设备上登记为 `STOPPED` / Register as `STOPPED` on an active device |
| `start_service`, `stop_service` | `id` | `STOPPED` → `RUNNING` 或反向 / Start or stop |
| `fail_service`, `recover_service` | `id` | `RUNNING` → `FAILED` 或反向 / Fail or recover |
| `uninstall` | `id` | 从 `STOPPED` 或 `FAILED` 进入 `UNINSTALLED`，保留历史 / Preserve history when removing a stopped or failed service |
| `list_services` R | `after?, limit?` | 按 ID 升序，从上一页末项之后读取，默认 100 条，范围 1–100 / Ascending ID, exclusive cursor, 1–100 rows, default 100 |
| `grant` | `id, actor, service, task` | 在提交前为有效用户、运行中服务和未来任务绑定授权 / Bind an active user, running service and future task before submission |
| `revoke` | `id` | 撤销指定授权 / Revoke the grant |

停止或故障会撤销该服务的授权。恢复服务后须重新授权并使用新任务 ID。
已退役的身份和已卸载的服务不能复用原 ID。

Stopping or failing a service revokes its grants. After recovery issue fresh grants
for a new task ID. Retired principal and uninstalled service IDs remain reserved.

### 任务与回执 / Tasks and receipts

| op | 字段 / Fields | 约束 / Contract |
| --- | --- | --- |
| `submit` | `id, actor, priority, steps` | 优先级 0–9，9 最高。1–64 个 `{service, grant}`，每步使用不同授权 / Priority 0–9, highest first. Use 1–64 steps with distinct grants |
| `claim` | `id` | 仅可领取有权执行的队首，返回 `index, service` / Claim only the eligible queue head, returning index and service |
| `check` R | `id, index` | 核验正在执行的步骤及授权 / Check the running step and authority |
| `finish` | `id, index, result` | 再次核验授权，字符串最多 1024 个 UTF-8 字节 / Recheck authority and record up to 1024 UTF-8 bytes |
| `cancel` | `id` | `READY` → `CANCELLED` |
| `interrupt` | `id, index?` | `RUNNING` → `UNKNOWN`，工作线程应总是传入原步骤序号 / Workers should always supply the claimed step index |
| `inspect` R | `id, receipts?` | `receipts:true` 同时返回步骤明细 / Include step details with `receipts:true` |

`READY` 与 `RUNNING` 合计最多 1024 个任务。同优先级按提交顺序，跳过失效授权。
每步从 0 起编号，完成后进入下一步的 `READY` 或最终的 `DONE`。终态撤销任务授权。
Rust 的 `System::claim_next()` 可原子选取并领取队首。

At most 1024 tasks are `READY` or `RUNNING` in total. Equal priorities follow
submission order, skipping invalid grants. Steps are zero-based. Finishing a
step makes the next one `READY` or completes the task as `DONE`. Terminal states
revoke task grants. Rust's `System::claim_next()` selects and claims the head atomically.

### 预算与对账 / Budgets and reconciliation

下表中 K 表示平铺字段 `account, task, index, invocation, binding`。调用 ID 全库
不可复用，绑定值是调用方提供的 64 位十六进制字符串。额度使用非负 64 位有符号整数。

K denotes the flat fields `account, task, index, invocation, binding`.
Invocation IDs are unique for the life of the store. The caller supplies a
64-character hexadecimal binding. Amounts are nonnegative signed 64-bit integers.

| op | 字段 / Fields | 约束 / Contract |
| --- | --- | --- |
| `account` | `id, actor, limit` | 绑定有效用户 / Bind an active user |
| `balance` R | `account` | 返回可用额度 `remaining` / Return available units |
| `reserve` | K + `ceiling` | 账户主体与执行中步骤主体须一致，冻结上限 / Match the running step's actor and hold the ceiling |
| `start_hold` | K | 再验授权，`RESERVED` → `STARTED` / Recheck authority before dispatch |
| `cancel_hold` | K | 仅 `RESERVED` 可释放 / Release only a reservation that has not started |
| `settle` | K + `actual` | `STARTED` → `SETTLED`，不得超过上限，原金额重复结算不重复扣费 / Settle within ceiling, identical repeats debit once |
| `hold` R | `account, invocation` | 查询状态、绑定及额度 / Inspect state, binding and amounts |

存在未决预留时无法 `finish`，零额度也一样。发生崩溃或响应丢失时先查询任务和预留。
`STARTED` 即使撤权或中断也保留额度，须依据实际结果对账。无法确认执行结果时显式
`interrupt`，不要重放有副作用的调用。

An outstanding hold blocks `finish`, even at zero cost. After a crash or lost
response, inspect the task and hold first. A `STARTED` hold remains charged
against availability after revocation or interruption until reconciled against
actual evidence. If the outcome is unknown, explicitly interrupt the running
step and avoid replaying side effects.

### 事件 / Events

| op | 字段 / Fields | 约束 / Contract |
| --- | --- | --- |
| `status` R | — | 返回各类记录数 / Return record counts |
| `events` R | `after, limit` | 读取序号大于 `after` 的事件，首次用 0 / Read after an exclusive sequence, starting at 0 |
| `subscribe` | `id` | 新建持久游标 / Create a persistent cursor |
| `poll` | `id, limit` | 从已确认位置读取并记录送达水位 / Read after the last acknowledgment and record delivery |
| `ack` | `id, seq` | 确认序号须前进且不得超过已送达位置 / Advance only through delivered events |

每页 1–100 条，按 `seq` 去重，处理成功后再确认。
Pages contain up to the requested limit of 1–100 events. Deduplicate by `seq`
and acknowledge only after processing succeeds.

## 部署与数据边界 / Operations and privacy

- 使用本地 Linux 文件系统上的规范绝对路径，直接父目录权限 `0700`，数据库为
  单链接普通文件 `0600`，均归当前有效用户所有。保留 SQLite 回滚日志，禁止切换到
  WAL。不要在运行中替换文件、删除日志或复制裸库。
- 同一进程内只通过 `System` 访问该数据库的同一 inode。即便只打开文件读取文件头，
  随后关闭裸文件描述符也可能释放该进程中其他 SQLite 连接的 POSIX 锁。
- `OWNER` 防止误开其他域，调用者认证由受信 Linux 操作者在接口外完成。
  不要向未受信客户端开放控制管道。标识符、授权关系、回执和事件会留在本地库中。
  避免输入个人数据、密钥或原始提示词。接口不提供数据库加密或服务进程沙箱。
- 线上模型是 PAOS 的常规推理路径，须另行落实外发授权和预算。仅硬件达标时可选本地
  推理。这里的注册和额度操作本身不会部署模型、发起推理或验证跨设备通信。

- Use a canonical absolute path on a local Linux filesystem. The effective user
  must own the immediate parent directory (`0700`) and single-link regular database
  file (`0600`). Preserve SQLite rollback journals. Leave WAL disabled. Avoid
  replacing files, deleting journals or copying the raw store while live.
- Within one process access the database inode only through `System`. Even opening a
  raw descriptor to read the header and then closing it can release another
  SQLite connection's process-wide POSIX locks.
- `OWNER` guards against opening the wrong domain. The trusted Linux operator
  authenticates callers externally. Keep the pipe private. IDs, grants, receipts
  and events persist locally. Exclude personal data, credentials and raw prompts.
  The interface provides neither database encryption nor service process isolation.
- Online models are the usual PAOS inference path, subject to separate data
  transfer approval and budget controls. Local inference is optional on eligible
  hardware. Registry and ledger commands alone do not deploy a model, send an
  inference request or verify cross-device communication.
