# Unified host evidence / 统一系统主机证据

From the checkout root on unprivileged Linux, use Python 3.11 or newer, OpenSSL, a private writable temporary directory and a trusted executable Rust Core CLI at an absolute path. Run with a fixed checkout and no concurrent writers. These checks create disposable test identities and use local socket pairs. They do not boot a guest or contact a provider.

在 Linux 普通账户下，从仓库根目录执行。使用 Python 3.11 或更高版本、OpenSSL、私有可写临时目录和绝对路径指向的可信 Rust Core CLI。执行期间固定源码与二进制，停止并发写入。检查生成临时身份，使用本地套接字对，不启动来宾，不调用线上服务。

```bash
python3 -B -Werror -m unittest cts.test_unified
PAOS_CORE_CLI=/inputs/paos python3 -B -Werror -m cts.unified
```

On success, stdout carries one JSON report. Test diagnostics go to stderr. The runner checks 13 exact method IDs and rejects omissions, skips, expected failures, a changed selected definition or a changed Core binary. It records the catalog and CLI digests, UTC start and elapsed time. Preserve the checkout revision separately. A failed run supplies no report. Never count cases twice across runners. CTS-049 also has partial evidence in [the earlier boot checks](README.md).

通过时标准输出仅有一份 JSON 报告，测试诊断写到标准错误。执行器逐个匹配 13 个方法名，遇到遗漏、跳过、预期失败、所选定义变化或 Core 文件变化时拒绝出具报告。报告含目录与 CLI 摘要、UTC 开始时间和耗时。另行保管源码版本。跨执行器汇总时按用例去重，CTS-049 也有[早期启动检查](README.md)的局部证据。

| [Case / 用例](../spec/tests/acceptance.json) | What ran / 实际执行 | Remaining gap / 未覆盖 |
|---|---|---|
| CTS-001 · REQ-001, REQ-026 | 3 checks of local admission across restart, identifier rotation, grant removal and retained budget. / 3 项检查跨进程授权、标识轮换、授权清除和预算保留。 | Full-to-Full migration with distinct device keys and preserved user data. / 不同设备密钥下的 Full 间迁移及用户数据保留。 |
| CTS-052 · REQ-048 | 2 checks of build dependency cycles, ownership conflicts, missing service dependencies and rollback after partial startup. / 2 项检查构建依赖环、归属冲突、服务依赖缺失和启动失败回退。 | Version resolution and transactional component installation. / 版本解析和事务化组件安装。 |
| CTS-049 · REQ-045 | 3 report-store checks with injected full storage, synchronization failure and child-process exit on either side of replacement. / 3 项报告存储检查，注入空间不足、同步失败与替换前后子进程退出。 | Physical power loss, disk reclamation and transaction reconciliation. / 实机掉电、空间回收和事务对账。 |
| CTS-041 · REQ-014, REQ-018, REQ-032, REQ-037 | 3 checks of Core exit after a simulated effect, lost committed reply and dropped final peer acknowledgement. / 3 项检查模拟动作后核心退出、提交后回复丢失和对端末次确认丢失。 | External provider reconciliation, complete unknown-outcome state and user notification. / 外部服务对账、完整结果未知状态与用户通知。 |

Two separate lifecycle checks cover independent restart limits and suppression of repeated attempts during one incident. No CTS credit is assigned to them. All 118 system cases remain `not_run`.

另有 2 项生命周期检查，覆盖独立重启上限和单次故障期间抑制重复重试，均不计入 CTS 用例。全部 118 项系统验收保持 `not_run`。
