# 未决启动只读诊断 / Read-only diagnosis of interrupted launches

[诊断模块 / Diagnostic](reconcile.py) · [测试 / Tests](test_reconcile.py) · [提交顺序 / Commit order](run.py) · [故障测试 / Faults](FAULTS.md) · [账本审计 / Ledger audit](AUDIT.md)

在普通 Linux 账号下，选择同一账号拥有的、已停机的私有卷对目录。使用独立保存的可信构建清单 SHA-256。保持目录和输出在本机。下列命令不会启动来宾或修改任何检查点。

Use an ordinary Linux account and its private directory for a stopped pair. Supply a trusted build manifest SHA-256 retained separately. Keep the directory and output local. This command starts no guests and changes no checkpoints.

```sh
python3 -B -m distribution.unified.reconcile "$PAIR_ROOT" "$BUILD_SHA256"
```

Python 接口 `diagnose(root: Path, pin: str) -> dict` 只返回固定状态和 `automatic_retry: false`。输出不含路径、设备标识、任务内容或摘要。退出码 0 仅表示无未决标记时检查点与双卷字节相符。退出码 1 表示其余诊断结果，2 表示参数数量错误。**任何结果均不授予启动、重试或清除标记的权限。**

The Python API `diagnose(root: Path, pin: str) -> dict` returns only a fixed state and `automatic_retry: false`. No paths, device labels, task data or digests are printed. Exit 0 means only that the checkpoint matches both images with neither marker present. Other diagnostic results return 1 and wrong argument counts return 2. **No result authorizes boot, retry or marker removal.**

`PAIR_ROOT` 指含有 `lock` 和 `volumes/` 的绝对路径。[冷重启脚本](restarts.sh)使用 `$RESTART_ROOT/pair`，长测使用传给[启动器](run.py)的根目录。保留原目录、两卷、标记和启动记录。遇到 `busy` 先核对是否已停机，遇到其余异常时停止派发并人工检查。禁止清除标记、重写摘要或上传私有卷。

Set `PAIR_ROOT` to the absolute directory containing `lock` and `volumes/`. For [cold restarts](restarts.sh) this is `$RESTART_ROOT/pair`. For endurance use the root passed to the [launcher](run.py). Preserve the directory, both images, markers and launch evidence. If busy, check that the trial has stopped. Other failures require a dispatch hold and manual review. Do not clear markers, rewrite digests or upload private volumes.

## 状态 / States

| `state` | 中文 | English |
|---|---|---|
| `checkpoint_match` / `checkpoint_mismatch` | 无未决标记，卷摘要与检查点相符或不符。 | No markers. Both images match the checkpoint or at least one differs. |
| `no_checkpoint` | 无检查点，不能据此推定从未运行。 | No checkpoint. Prior execution cannot be ruled out. |
| `pending_initial` | 首次启动未决，无已知检查点。 | First boot pending without a known checkpoint. |
| `pending_unchanged` / `pending_changed` | 下一次启动未决，无候选检查点。双卷仍匹配旧记录或至少一个已改变。 | Next boot pending without a candidate. The pair matches the prior record or at least one image changed. |
| `pending_staged` | `next` 与未决轮次及双卷匹配，尚未发布。 | The unpublished candidate matches the pending boot and both images. |
| `pending_published` | 检查点与未决轮次及双卷匹配，标记仍在。 | The published checkpoint matches the pending boot and pair. The marker remains. |
| `pending_mismatch` | 对应未决轮次的记录与卷指纹不符。 | The record for the pending boot disagrees with the image digests. |
| `orphan_launch` | 未发现未决标记，但有后续或非规范启动目录项，可能在写标记前中断。 | A later or malformed launch entry exists without a pending marker. The host may have stopped before writing one. |
| `orphan_next` / `inconsistent` | 孤立候选，或启动序号、设备绑定、任务进度、候选卷关系冲突。 | Orphaned candidate or conflicting boot sequence, device binding, task progress or image transition. |
| `invalid_pending` / `invalid_checkpoint` / `invalid_next` | 标记或记录损坏、截断或格式不规范。 | Malformed, truncated or noncanonical marker or record. |
| `invalid_volumes` / `build_mismatch` | 双卷指纹不独立，或记录与给定构建标识不符。 | Duplicate image digests or a record for a different build. |
| `busy` / `unavailable` | 锁冲突，或平台、权限、文件、读取稳定性不符合要求。 | Lock conflict or an unsupported platform, unsafe metadata, missing files or unstable reads. |

## 证据边界 / Evidence limits

遵守[配发](PROVISION.md)的路径限制，逐层打开绝对路径并拒绝符号链接。使用支持 `flock` 和 `O_NOATIME` 的 Linux 本地文件系统。根目录和 `volumes` 须为 0700，受检文件须为 0600、单一硬链接，均由当前用户拥有。以只读描述符和非阻塞共享锁检查已有的空 `lock`、可选的 `pending`、`next`、`checkpoint.json` 及 `volumes` 中仅有的两份 32 MiB 普通镜像。流式计算摘要，退出前再次核对路径和文件元数据。为限制目录扫描，判定匹配时根目录最多检查 128 项。跳号或名称异常的后续启动也会阻断匹配。

Follow the [provisioning](PROVISION.md) path restrictions. Each absolute path component is opened without following symlinks. Use a local Linux filesystem supporting `flock` and `O_NOATIME`. The current user must own the root and `volumes` directories (0700) and all checked files (0600, one link). The diagnostic takes nonblocking shared locks on read-only descriptors for the directories, an existing empty `lock`, any `pending`, `next` and `checkpoint.json` records and exactly two regular 32 MiB images in `volumes`. It streams digests and rechecks names and metadata before exit. A match requires at most 128 root entries to bound scanning. Later launches, even across gaps, and malformed launch names prevent a match.

可检查第 32 次启动的最终检查点。任务数须符合当前启动器的可达范围。常规启动每次完成一或两项，首次也可长测完成 49 项。只有完成两项的冒烟测试会在撤权后结束。诊断不挂载或解析卷，不验证证书、来宾回执、任务效果或完整历史。字节未变也无法排除外部效果。整组回滚及恶意宿主不在保障范围。

The terminal checkpoint at boot 32 remains inspectable. Counts must be reachable under the current launcher. Ordinary launches complete one or two tasks. Only the first launch can instead complete 49 endurance tasks. Only the two-task smoke test ends with authorization revoked. The diagnostic never mounts or interprets an image. It does not verify credentials, guest receipts, task effects or complete history. Unchanged bytes cannot rule out external effects. Whole-set rollback and a hostile host remain outside this check.

[联合核验](AGREEMENT.md)使用 `with locked_diagnosis(root, pin) as report` 持锁读取证据，正常退出后才可采用结果。报告字段与 `diagnose` 相同。获取锁或复检失败会抛出异常，调用方应丢弃结果并对外隐藏异常详情。目录及证据必须保持静止，协作锁无法阻止绕过锁的写入者。

The [joint check](AGREEMENT.md) uses `with locked_diagnosis(root, pin) as report` to retain locks while reading evidence. The fields match `diagnose`. Use results only after a normal exit. Failure to acquire locks or revalidate raises an exception. Discard results and suppress exception details. Keep directories and evidence stationary throughout. Advisory locks cannot prevent uncooperative writes.

## 轻量测试 / Lightweight tests

```sh
python3 -B -W error -m unittest -v distribution.unified.test_reconcile
```

测试在源码树外新建合成稀疏文件，复用启动器的写入、互斥及读取函数，检查访问时间、路径替换及联验期间的锁。未使用历史私有卷、实机、虚机或模型服务。文件与锁测试要求 Linux 非 root 用户，其他平台仅验证分类与输出。

Tests create synthetic sparse files outside the source tree, use the launcher's writer, lock and reader and check access times, path replacement and joint lock coverage. They use no prior private images, hardware, guests or model services. File and lock tests require an unprivileged Linux account. Other platforms exercise classification and output only.
