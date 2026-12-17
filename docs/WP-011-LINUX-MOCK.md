# Linux local daemon demo | Linux 本地后台演示

The first WP-011 daemon slice runs the built-in temperature simulation on a Unix socket. The OS supplies the connecting account's identity. Core still checks the request's active grant and preprovisioned run before dispatch. Grant changes use the separate local operator CLI. [Decision record](../spec/adr/ADR-023-first-local-daemon.md) · [WP-002 profile](WP-002-LOCAL-TRANSPORT-PROPOSAL.md)

## One-terminal verification | 单终端验证

To try the pilot without a Rust toolchain, download `paos-linux-pilot-x86_64` or `paos-linux-pilot-aarch64` from a [successful main-branch run](https://github.com/JayM0826/PAOS/actions/workflows/ci.yml?query=branch%3Amain). Choose the architecture reported by `uname -m`. Unzip the download, extract its `.tar.gz`, then run the following from the extracted directory as a regular user. CI tests the archived binaries on Ubuntu 24.04 for both architectures. A WSL2 check can help confirm compatibility there.

如果未安装 Rust，可在 [main 分支的成功构建](https://github.com/JayM0826/PAOS/actions/workflows/ci.yml?query=branch%3Amain)中，按 `uname -m` 的结果下载 `paos-linux-pilot-x86_64` 或 `paos-linux-pilot-aarch64`。解开下载的 ZIP，再解开里面的 `.tar.gz`，以普通用户在解压目录执行下列命令。自动检查已在两种架构的 Ubuntu 24.04 中验证归档内的程序，欢迎提交 WSL2 兼容性结果。

```sh
sha256sum -c SHA256SUMS &&
  python3 verify_linux_quickstart.py ./bin
```

From the repo root on Linux or WSL2, run the following as an ordinary user. The script creates a private temporary database, runs both built binaries, checks the receipt, replay, quota, revocation, audit and cancellation, then stops its own daemon and removes the temporary directory. The Ubuntu workflow runs the same script on x86_64 and ARM64.

在 Linux 或 WSL2 的仓库根目录，用普通账号运行以下命令。脚本会创建私有临时数据库，运行构建好的两个程序，核对回执、重放、配额、撤权、审计和取消操作，最后停止本次启动的后台并清理临时目录。Ubuntu 自动检查在 x86_64 和 ARM64 上运行同一脚本。

```sh
cargo build --workspace --locked
python3 tools/verify_linux_quickstart.py
```

## Connection identity and descriptor handoff | 连接身份与描述符转交

After accepting a Unix socket, the daemon checks the kernel peer UID before cloning the descriptor, starting a worker or reserving a session slot. A mismatch or an unavailable credential closes that connection without a handshake. This check identifies the connecting account. It cannot distinguish applications under one UID or detect a later handoff of an open descriptor.

后台接受 Unix 套接字连接后，先检查内核提供的对端 UID，再复制描述符、创建线程和分配会话名额。凭据不匹配或无法读取时直接关闭连接，不进行握手。此检查只识别建立连接的账户，无法区分同一 UID 下的应用，也无法检测已连接描述符的后续转交。

The client checks the connected server UID before sending its handshake. Both sides use Linux `SO_PEERCRED`. Keep connected descriptors private. A process that inherits a handshaken socket can continue that session without another handshake. Core still checks the current grant on every call, including receipt replay.

客户端在发送握手前也会检查已连接的服务端 UID。双方均使用 Linux `SO_PEERCRED`。请妥善保管已连接的描述符。继承已握手套接字的进程可以直接继续会话。核心仍会在每次调用时核验当前授权，包括重放回执时。

Run this test as a regular Linux user. It passes a connected socket to same-UID child processes before and after revocation. It checks for a replay followed by `REVOKED`, one quota charge and the corresponding audit events. It does not test cross-account handoff or isolation between applications.

以普通 Linux 用户运行下列测试。父进程分别在撤权前后将已连接的套接字交给相同 UID 的子进程。测试检查首次重放成功、撤权后返回 `REVOKED`、总共只扣一次配额及相应审计记录。测试不覆盖跨账户转交或应用间隔离。

```sh
cargo test --locked -p paos-local --test local_daemon same_uid_child_inherits_the_session_but_revocation_still_applies -- --exact
```

## Experimental separate-account profile | 实验性分账户配置

Use ASCII decimal digits for `--client-uid`, `--server-uid` and `--socket-gid`. Leading zeros are accepted. Signs, whitespace and values outside 1–4294967294 are rejected.

`--client-uid`、`--server-uid` 和 `--socket-gid` 只接受 ASCII 十进制数字。允许前导零，拒绝正负号、空白和 1–4294967294 范围以外的值。

The separate-account profile is implemented in the main branch and remains opt-in; the same-account profile is still the default ([PR #115](https://github.com/JayM0826/PAOS/pull/115)). An administrator must provision two distinct unprivileged accounts, an access group, a service-owned database directory with mode `0700`, and a service-owned socket directory with the configured group and exact mode `02710`. This pilot has no identity configuration file: the trusted service operator supplies the numeric client UID and access-group GID at daemon launch, so protect the service manager or launcher that owns those arguments. The values are identifiers, not secrets. Do not run the daemon as root. The daemon account remains the trusted database operator. The service and client UIDs, plus the access-group GID, must stay reserved while the daemon is active because the OS presents numeric identities.

分账户配置已在 main 分支实现，但仍须显式启用；默认方式仍是单账户配置（[PR #115](https://github.com/JayM0826/PAOS/pull/115)）。管理员须预先创建两个不同的普通账户、接入组、权限为 `0700` 的后台专属数据库目录，以及属主为后台账户、组为接入组且权限精确为 `02710` 的套接字目录。此原型没有身份配置文件：受信的后台操作者在启动后台时提供客户端 UID 和接入组 GID 数值，因此必须保护保存这些参数的服务管理器或启动器。数字值是标识符，不是秘密。不要以 root 运行后台。后台账户仍是受信数据库操作者。后台 UID、客户端 UID 和接入组 GID 在后台运行期间必须保留，因为操作系统凭据使用数字身份。

Run grant and run preparation commands as the service account. Start the daemon with both explicit account options, then run the client as the separately admitted account with its pinned server UID and socket GID:

授权与执行准备命令应由后台账户运行。启动后台时必须同时提供两项账户参数；客户端应以单独获准的账户运行，并固定后台 UID 与套接字 GID：

```sh
service_uid=$(id -u paos-service)
client_uid=$(id -u paos-client)
socket_gid=$(getent group paos-access | cut -d: -f3)
db=/var/lib/paos/pilot.db
sock=/run/paos/paos.sock

sudo -u paos-service ./target/debug/paos-locald prepare "$db" run:demo
sudo -u paos-service ./target/debug/paos "$db" grant grant:demo 300 1
sudo -u paos-service ./target/debug/paos-locald serve "$db" "$sock" \
  --client-uid "$client_uid" --socket-gid "$socket_gid"
```

In another terminal, as `paos-client`:

在另一个终端中，以 `paos-client` 身份运行：

```sh
service_uid=$(id -u paos-service)
socket_gid=$(getent group paos-access | cut -d: -f3)
sock=/run/paos/paos.sock
./target/debug/paos-locald call "$sock" grant:demo run:demo inv:demo key:demo \
  --server-uid "$service_uid" --socket-gid "$socket_gid"
```

The server checks the kernel-reported client UID before reading a handshake. Membership in the socket group grants path access but does not authenticate a client; another UID in that group is closed before the handshake. The client verifies the socket directory, socket owner/group/mode and the connected server UID. The database remains inaccessible to the client account. Removing a user from the access group blocks new connections; an existing session can continue for up to 30 seconds or 16 requests. Stop the daemon to close existing sessions immediately. Reserve all configured numeric IDs until the daemon is stopped and the socket is removed.

后台在读取握手前核验内核报告的客户端 UID。加入套接字组只赋予路径访问权，并不等于客户端身份认证；组内其他 UID 会在握手前被关闭。客户端核对套接字目录、套接字属主/组/权限，以及连接到的后台 UID。客户端账户不能访问数据库。将用户移出接入组会阻止新连接；已有会话最长可继续 30 秒或 16 个请求。若需立即关闭已有会话，应停止后台。后台停止并移除套接字前，不要复用配置的数字身份。

CI exercises wrong GID startup without a database change, symlink and stale socket preservation, socket and SQLite database/WAL/SHM ownership and modes, wrong server UID/GID pins, first invocation and durable replay, denial after revocation, pre-handshake rejection of a third UID in the access group, and client denial when accessing service files or replacing the socket. These checks run in disposable CI accounts and cover only the simulated local daemon; all canonical system CTS remain tracked separately.

CI 在一次性测试账户中核验错误 GID 启动不会改动数据库、符号链接和陈旧套接字保持原样、套接字及 SQLite 数据库/WAL/SHM 文件的属主和权限、错误后台 UID/GID 固定值、首次调用与持久重放、撤权后拒绝、握手前拒绝接入组中的第三个 UID，以及客户端无法访问后台文件或替换套接字。这些检查只覆盖本地模拟后台；所有规范系统 CTS 仍单独追踪。

## Linux pilot measurements | Linux 原型性能记录

The downloadable archive includes `PERFORMANCE.json`, generated against the two binaries in the package on the stated CI runner. Run `python3 measure_linux_pilot.py ./bin` from the extracted archive to repeat it. The workload measures 100 new invocations followed by 100 matching receipt replays, then checks one denial after revocation and verifies that completions and quota charges remain at 100. Wall time includes spawning the client, the socket round trip and decoding its JSON reply. The report includes raw timings, nearest-rank P50/P95/P99 and the daemon process's peak resident memory from Linux `/proc`. CI runs are observations of this sequential workload on shared runners.

下载包附带 `PERFORMANCE.json`，由报告所列的 CI 运行环境使用包内两个程序生成。在解压目录运行 `python3 measure_linux_pilot.py ./bin` 可复测。先测量 100 次首次调用，再重放这 100 份回执，最后验证撤权后重放被拒绝，并核对成功调用和配额扣减均为 100 次。延迟包含启动客户端、套接字往返和解析 JSON 回执。报告保留原始耗时、按最近秩计算的 P50、P95、P99，以及 Linux `/proc` 记录的后台进程峰值常驻内存。CI 结果反映共享运行环境中的这组串行操作。

## Interactive demo | 交互演示

In a Linux checkout, run the following from the repo root as one unprivileged account. Keep the first terminal open. The command prints the actual socket pathname for the second terminal.

在 Linux 上用同一个普通用户，在仓库根目录运行下面的命令。保留第一个终端。命令会打印第二个终端需要的实际套接字路径。

Use `paos ... init` to initialize the database explicitly. Schema changes and demo records commit together. Repeat the command after an interrupted initialization to retry it while preserving committed records. Other commands that use the database require an existing PAOS pilot database. If the path points to an empty file, they return `VERSION_MISMATCH` before creating any PAOS tables.

使用 `paos ... init` 显式初始化数据库。数据库结构变更和演示记录会一起提交。初始化中断后可重试，已提交的记录会保留。其他使用数据库的命令要求已有的 PAOS 原型数据库。若路径指向空文件，命令会在创建任何 PAOS 表之前返回 `VERSION_MISMATCH`。

```sh
cargo build --workspace --locked
umask 077
demo=$(mktemp -d /tmp/paos.XXXXXX)
db="$demo/pilot.db"
sock="$demo/paos.sock"
./target/debug/paos "$db" init
./target/debug/paos-locald prepare "$db" run:demo
./target/debug/paos "$db" grant grant:demo 300 1
printf 'Socket %s\nDatabase %s\n' "$sock" "$db"
./target/debug/paos-locald serve "$db" "$sock"
```

In the second terminal, set `sock` and `db` to the printed absolute paths. The first call returns a simulated 25.3 °C result. The duplicate uses the same grant, run, invocation ID and key, returns the same receipt marked `replayed`, and leaves one consumed call. Revocation makes a further call fail with `REVOKED`.

在第二个终端，把 `sock` 和 `db` 设为第一个终端打印的绝对路径。首次调用应返回 25.3 摄氏度的模拟读数。重试使用相同授权、执行 ID、调用 ID 和幂等键，返回标有 `replayed` 的原回执，配额仍只扣一次。撤权后再调用，应收到 `REVOKED`。

```sh
./target/debug/paos-locald call "$sock" grant:demo run:demo inv:demo key:demo
./target/debug/paos-locald call "$sock" grant:demo run:demo inv:demo key:demo
./target/debug/paos "$db" status
./target/debug/paos "$db" revoke grant:demo
./target/debug/paos-locald call "$sock" grant:demo run:demo inv:demo key:demo
```

With the printed database path, `./target/debug/paos "$db" run-status run:demo` reports the committed state at the time of the query. A preprovisioned run is `queued` with no committed invocation. It can still appear queued while a call is in flight. After the simulated call commits, both states are `succeeded`. The local operator can recover the receipt by retrying the original invocation under an active grant.

使用打印出的数据库路径，运行 `./target/debug/paos "$db" run-status run:demo` 可查看查询时已提交的状态。预置的执行处于 `queued`，没有已提交的调用。调用进行中也可能暂时显示排队。模拟调用提交后，两个状态均为 `succeeded`。授权仍有效时，本机操作者可重试原调用以取回回执。

To find a run ID, use `./target/debug/paos "$db" runs 20`. The read-only list returns up to 100 entries per page in run ID order. Pass the returned `next_cursor` as the argument after the page size to continue. A null cursor ends the listing. Each page reads current committed state, so start from the first page again to see runs added before your cursor.

要查找执行 ID，可运行 `./target/debug/paos "$db" runs 20`。只读列表按执行 ID 排序，每页最多 100 条。把返回的 `next_cursor` 追加在页大小之后即可继续，游标为 `null` 时已到最后一页。每页读取查询时已提交的状态。如果有新的执行 ID 排在游标之前，从第一页重新查询即可看到它。

To cancel a queued run before dispatch, the local operator can use `./target/debug/paos "$db" cancel-run run:demo`. Cancellation and dispatch compete for the same SQLite writer. If cancellation commits first, the run becomes `canceled` and the daemon rejects dispatch with `CONFLICT`. If the call commits first, cancellation returns `CONFLICT` and the completed run remains available for inspection. Repeating a successful cancellation reports the same state and records just one cancellation event.

本机操作者可用 `./target/debug/paos "$db" cancel-run run:demo` 在派发前取消排队执行。取消与派发使用同一 SQLite 写锁。取消先提交时，执行变为 `canceled`，后台拒绝派发并返回 `CONFLICT`。调用先提交时，取消返回 `CONFLICT`，仍可查询已完成的执行。重复取消返回相同状态，审计只记录一次取消。

Stop the foreground server with Ctrl+C. Use a fresh demonstration directory for reruns. Owner-only file permissions protect this proof of concept from other local accounts. Processes sharing the admitted UID can still access that account's files and are in its trust boundary.

用 Ctrl+C 停止前台后台。重新演示时用新的临时目录。目录及文件权限把这一原型限制在指定本机用户范围。同一 UID 下的进程仍能访问该账户的文件，属于同一信任边界。

On SIGINT or SIGTERM, the daemon stops accepting connections and shuts down existing session sockets so idle workers wake immediately instead of waiting for their five-second read timeout. It then drains the workers within the existing five-second shutdown budget. A request already dispatched may commit while its reply socket closes; if the client loses the reply, retry with the same grant and invocation identifiers while the grant remains active.

收到 SIGINT 或 SIGTERM 时，后台停止接收新连接并关闭已有会话套接字，让空闲工作线程立即醒来，而不是等满五秒读取超时；随后仍在原有五秒退出预算内清理线程。已派发请求可能在回执连接关闭时提交；若客户端丢失回执，应在授权仍有效时用相同授权和调用标识重试。

## Recovery test | 恢复测试

The daemon accepts up to eight live sessions. If the local client's handshake is closed before completion, such as when every session slot is occupied, it reports `UNAVAILABLE` with `retryable: true`. At that point the client has yet to send an invocation. Wait briefly and retry with the same invocation ID and idempotency key.

后台最多同时接纳八个会话。如果本机客户端在握手完成前遇到连接关闭，例如八个会话都已占满，会报告 `UNAVAILABLE` 和 `retryable: true`。此时客户端还未发送调用。稍等后可沿用同一调用 ID 和幂等键重试。

An authenticated request rejected because the dispatch slot is busy receives `RESOURCE_EXHAUSTED` with `retryable: true`. Back off and reuse the same invocation ID and idempotency key. Core still checks the current grant on retry. If a new invocation exceeds its grant quota, it receives `RESOURCE_EXHAUSTED` with `retryable: false`.

已核验连接的请求因派发繁忙被拒绝时，收到 `RESOURCE_EXHAUSTED` 和 `retryable: true`。稍等后可用相同调用 ID 和幂等键重试，Core 会重新检查当前授权。授权配额已用完时，新调用也会收到 `RESOURCE_EXHAUSTED`，此时 `retryable` 为 `false`。

An admitted invocation waits up to three seconds for the SQLite writer. This leaves time to report `UNAVAILABLE` with `retryable: true` before the client's five-second response wait expires. If the write transaction could not begin, quota and audit are unchanged. Once the lock clears, the same invocation can be retried with its original binding.

已受理的调用最多等待 SQLite 写锁三秒，为返回 `UNAVAILABLE` 和 `retryable: true` 留出时间。客户端等待回复的上限是五秒。写事务未能开始时，配额和审计记录保持原样。写锁释放后，调用可沿用原绑定重试。

The Linux integration suite includes an abrupt shutdown while an admitted invocation is waiting for the SQLite write lock. An independent connection holds the lock, and a concurrent request observes busy dispatch. The test stops the daemon process before releasing the lock, then restarts on the same database. It checks that the interrupted invocation consumed no quota and that an authorized retry commits once.

Linux 集成测试包含一种突然退出的情况。已受理调用正在等待 SQLite 写锁，独立连接占有写锁，并发请求观察到派发繁忙。测试在释放写锁前终止后台，再用原数据库启动。检查中断的调用没有扣额，获准重试只提交一次。

A separate Linux test disables reply delivery on the client socket before sending the request. It confirms that the invocation commits, restarts the daemon, and retries with the same invocation ID and idempotency key. The stored receipt is replayed, quota is consumed once, and the audit log records authorization, completion, and replay in order.

另一项 Linux 测试在发送请求前关闭客户端套接字的接收方向。测试确认调用已提交，重启后台，再以相同调用 ID 和幂等键重试。后台返回已保存的回执，配额只扣一次，审计日志依次记录授权、完成和重放。

If `paos-locald call` receives a committed receipt but cannot write to stdout, it returns exit status 1 and reports a retryable `UNAVAILABLE` on stderr when available. Keep the same grant, run, invocation ID and idempotency key on retry. With an active grant, the stored receipt is returned without using more quota.

如果 `paos-locald call` 已收到提交回执但写不出标准输出，会退出并返回状态码 1。若标准错误可写，会报告可重试的 `UNAVAILABLE`。重试时沿用相同的授权、执行 ID、调用 ID 和幂等键。授权仍有效时，后台返回原回执，配额不会再扣。

```sh
cargo test -p paos-local --locked --test local_daemon
```
