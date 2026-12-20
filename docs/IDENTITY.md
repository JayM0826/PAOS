# Identity bindings in Core v2 / Core v2 身份绑定

[Local CLI / 本地入口](GENERAL-CORE.md) · [TLS lab / TLS 实验](../distribution/continuity/TRUST.md) · [ADR-038](../spec/adr/ADR-038-continuity.md)

A trusted local operator enrolls each user and device separately. Before binding
a certificate or issuing a grant, the operator must authenticate the corresponding
peer and obtain the SHA-256 fingerprint of its DER certificate from that channel.
Core accepts 64 lowercase hexadecimal digits. It checks the recorded association
and epoch. Anyone able to send arbitrary CLI commands could supply those same
values. Keep the bridge private and the credentials outside Core.

受信本地操作者分别登记用户与设备。绑定证书或签发授权前，操作者须认证对应的
对端，从认证通道取得该对端 DER 证书的 SHA-256 指纹。Core 接受 64 位小写十六进制
字符串，核验已登记的对应关系与代际。能够任意发送命令行请求的人也能提供同样的值。
桥接入口须限制访问，凭据由 Core 之外的组件保管。

## Operations / 操作

Each row lists required fields in addition to `op`. Mutations and successful
verification return `{}` inside the CLI's `ok` response. Use a live v2 store for
verification. A read-only archive supports historical inspection only.

下表列出除 `op` 外的必填字段。写入成功或核验成功时，命令行响应的 `ok` 值为 `{}`。
核验须指向现用 v2 库。只读归档仅供查看历史。

| Command / 命令 | Fields / 字段 | Effect / 效果 |
|---|---|---|
| `bind_identity` | `id, fingerprint` | Bind one active, unbound principal at epoch 1. / 首次绑定有效主体，代际设为 1。 |
| `rotate_identity` | `id, epoch, fingerprint` | Replace the certificate of an active binding. / 更换有效绑定的证书。 |
| `suspend_identity` | `id, epoch` | Suspend an active binding. Stop the device's services and block registration and startup. / 暂停有效绑定，停止该设备上的服务，禁止注册和启动。 |
| `resume_identity` | `id, epoch` | Reactivate a suspended binding. Restart services separately. / 恢复暂停的绑定，服务须另行启动。 |
| `retire` | `id` | Permanently retire a principal. Keep the last binding epoch. / 永久退役主体，保留最后代际。 |
| `identity` | `id` | Read `kind`, `epoch`, `state` (`ACTIVE`, `SUSPENDED`, `RETIRED`). Unbound or absent returns `missing`. / 查看类别、代际、状态，未绑定或不存在时返回 `missing`。 |
| `verify_identity` | `id, epoch, fingerprint` | Require an exact match to an active binding. / 须与有效绑定完全匹配。 |
| `trusted_grant` | `id, actor, service, task, user_epoch, user_fingerprint, device_epoch, device_fingerprint` | Check both the user and the running service's registered device before task submission. / 任务提交前核验用户与运行中服务的登记设备。 |

Rotation, suspension and resumption require the current epoch and advance it by
one. Within this store, a used fingerprint stays reserved across both roles,
even after retirement. The epoch belongs to one principal. It cannot establish
freshness against rollback of the whole store.

轮换、暂停和恢复均须提供当前代际，成功后加一。库内用过的指纹持续占用，主体退役后
用户和设备均不得复用。代际只属于单个主体，无法检测整库回滚。

## Check a transition / 核查状态变更

For an already bound `server` device at epoch 1, run these lines in order through
`system-open`. Expect `SUSPENDED` at epoch 2, a rejected stale resume, then
`ACTIVE` at epoch 3. The service stays stopped.

假设 `server` 设备已绑定且当前为第 1 代，通过 `system-open` 依次提交以下命令。
预期先看到第 2 代已暂停，使用过时代际的恢复请求被拒，随后看到第 3 代已恢复。
服务仍保持停止。

```jsonl
{"op":"suspend_identity","id":"server","epoch":1}
{"op":"identity","id":"server"}
{"op":"resume_identity","id":"server","epoch":1}
{"op":"resume_identity","id":"server","epoch":2}
{"op":"identity","id":"server"}
```

Every identity change, including first binding, revokes the affected grants in
the same transaction as the change and its event. The old `grant` command
works only when both ends are unbound. Once either end is bound, bind both
before issuing a fresh `trusted_grant`. Previously submitted work cannot accept
a replacement grant. Cancel or reconcile it before planning a new task.
Registry changes cannot stop an external process already executing an effect.

每次身份变更（含首次绑定）在同一事务内撤销相关授权并记录事件。仅两端均未绑定时
可使用原有 `grant` 命令。任一端绑定后，须完成两端绑定才能重新签发 `trusted_grant`。
已提交任务不能补发授权。应先取消任务或核清执行结果，再规划新任务。变更注册表
无法中止正在执行外部操作的进程。

Run the Linux regression tests with `cargo test --locked -p paos-core --lib system::registry`.
/ Linux 回归测试可运行上述命令。
