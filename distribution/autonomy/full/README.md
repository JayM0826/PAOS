# Full · Signed delegation / 签名委托

A temporary x86-64 UEFI guest uses a local Rust Core and one [provisioned identity](../trust/trust.h). On each boot, the trusted lab operator selects either delegation or receipt lookup. The serial interface accepts one operation. The [earlier unsigned exercise](../../triad/full/README.md) remains a separate image.

临时 x86-64 UEFI 来宾使用本地 Rust Core 与一份[预配身份](../trust/trust.h)。每次启动时受信实验操作者选择委托或回执查询，串口只接受一项操作。[原有未签名实验](../../triad/full/README.md)继续使用独立镜像。

| Input / 输入 | Core service / 本地服务 | Signed request and expected reply / 签名请求与应答 | Completion / 完成 |
|---|---|---|---|
| `START` | `light.delegate` | `DELEGATE` → `ACCEPT` | `FULL OFFLINE` |
| `RESUME` | `light.fetch` | `FETCH` → `RESULT` | `FULL DONE 1 12 ON` |

The controller loads a root-only key record, drops to UID and GID 65534, and sets no-new-privileges. It binds a fresh Core store to the public session digest. The Core child clears its inherited signing context before executing the CLI. The controller submits one fixed task and signs only after a successful claim and local authorization check. It verifies the peer, session, scope, operation and expected response, checks the time window again, then records the result in Core. Only a successful readback and a clean Core exit permit completion. A bad or interrupted reply stops the session without retry. A new boot for retrieval issues only a query.

控制器读取仅 root 可读的密钥记录，切换至用户及组 65534，禁止获取新权限。新建的 Core 数据库绑定公开会话摘要。Core 子进程执行 CLI 前清除继承的签名上下文。控制器提交一个固定任务，领取并通过本机授权核验后才签名。应答需通过对端、会话、范围、操作和预期结果核验，再次确认时间窗口后才写入 Core。回读成功且 Core 正常退出后才能报告完成。错误或中断时结束会话，不重试。重启后的查询路径仅发送查询。

## Local checks / 本地检查

Use a trusted non-root Linux workspace. Set `PAOS_CLI` to a local release build and `PAOS_SODIUM` to the prefix containing `include/sodium.h` and `lib/x86_64-linux-gnu/libsodium.a`. Run from the repository root.

在可信 Linux 实验环境用普通用户运行。将 `PAOS_CLI` 设为本机编译的发布版 CLI，将 `PAOS_SODIUM` 设为包含上述头文件和静态库的前缀目录。在仓库根目录执行。

```sh
python3 -B -m unittest -v distribution.autonomy.full.test_full
```

For the integrated run, the orchestrator creates a private directory (0700) with `bzImage` and a fresh `full.key`. It calls `bash distribution/autonomy/full/build.sh "$OUT"` and boots `full.img` read-only with the same QEMU and OVMF settings as the [Triad runner](../../triad/run.py). Keep the emulator RTC on UTC. The worker has a 120-second deadline. The boot image **contains the signing key**. Keep all generated material inside the private temporary directory, remove it after testing and never publish it.

集成时协调器在私有目录（0700）中准备 `bzImage` 和新生成的 `full.key`，执行 `bash distribution/autonomy/full/build.sh "$OUT"`，沿用[三规格联验程序](../../triad/run.py)的 QEMU 与 OVMF 参数只读引导 `full.img`。仿真时钟使用 UTC，工作进程限时 120 秒。启动镜像**含有签名私钥**，生成物仅保存在临时私有目录中，测试结束后清理，禁止发布。

## Limits / 边界

The host provisions the clock and both test identities. The UART is observable. A valid, previously signed result can confirm the same fixed outcome again within that session. It cannot prove the peer is currently online. Full has no persistent local store in this exercise. The Edge journal guards execution under one provisioned session. Independent user authentication, trusted hardware time, production key custody, live network transport and physical actuation remain outside this lab.

实验主机提供时钟和双方测试身份，串口内容可见。会话有效期内，以前签发的同一结果仍可确认固定任务的既有结果，无法据此断言对端当前在线。此次 Full 本地库不跨启动保留，由 Edge 日志约束一次预配会话内的执行。独立用户认证、硬件可信时间、生产密钥托管、真实网络传输与物理执行仍需另验。
