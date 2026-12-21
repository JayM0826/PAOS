# 未决启动只读诊断 / Read-only diagnosis of interrupted launches

[诊断模块 / Diagnostic](reconcile.py) · [测试 / Tests](test_reconcile.py) · [提交顺序 / Commit order](run.py) · [故障测试 / Faults](FAULTS.md) · [账本审计 / Ledger audit](AUDIT.md)

在普通 Linux 账号下，选择同一账号拥有的、已停机的私有卷对目录。使用独立保存的可信构建清单 SHA-256。保持目录和输出在本机。下列命令不会启动来宾或修改任何检查点。

Use an ordinary Linux account and its private directory for a stopped pair. Supply a trusted build manifest SHA-256 retained separately. Keep the directory and output local. This command starts no guests and changes no checkpoints.

```sh
python3 -B -m distribution.unified.reconcile "$PAIR_ROOT" "$BUILD_SHA256"
```

Python 接口 `diagnose(root: Path, pin: str) -> dict` 只返回固定状态和 `automatic_retry: false`。输出不含路径、设备标识、任务内容或摘要。退出码 0 仅表示无未决标记时检查点与双卷字节相符。退出码 1 表示其余诊断结果，2 表示参数数量错误。**任何结果均不授予启动、重试或清除标记的权限。**

The Python API `diagnose(root: Path, pin: str) -> dict` returns only a fixed state and `automatic_retry: false`. No paths, device labels, task data or digests are printed. Exit 0 means only that the checkpoint matches both images with neither marker present. Other diagnostic results return 1 and wrong argument counts return 2. **No result authorizes boot, retry or marker removal.**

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
| `orphan_launch` | 无未决标记，下一次启动的目录项已经存在，可能在写标记前中断。 | The next launch path exists without a marker. The host may have stopped before writing one. |
| `orphan_next` / `inconsistent` | 孤立候选，或启动序号、设备绑定、任务进度、候选卷关系冲突。 | Orphaned candidate or conflicting boot sequence, device binding, task progress or image transition. |
| `invalid_pending` / `invalid_checkpoint` / `invalid_next` | 标记或记录损坏、截断或格式不规范。 | Malformed, truncated or noncanonical marker or record. |
| `invalid_volumes` / `build_mismatch` | 双卷指纹不独立，或记录与给定构建标识不符。 | Duplicate image digests or a record for a different build. |
| `busy` / `unavailable` | 锁冲突，或平台、权限、文件、读取稳定性不符合要求。 | Lock conflict or an unsupported platform, unsafe metadata, missing files or unstable reads. |

## 证据边界 / Evidence limits

排除源码、发行包和其他身份存储所在的目录，与[配发](PROVISION.md)的路径要求一致。检查已存在的 `lock`、`pending`、`next`、`checkpoint.json` 及 `volumes` 中两份 32 MiB 普通镜像。诊断使用非阻塞共享锁及只读描述符，校验目录 0700、文件 0600、属主和链接数，流式计算摘要，退出前再次核对名称和文件元数据。可核对第 32 次启动的最终检查点。任务数仅检查范围和相邻记录间的增长，不推断每次启动的运行模式或任务数。诊断不挂载、不解析卷内容，不验证证书、来宾回执、日志、任务效果或完整历史。即使字节未变也无法排除外部效果。保留现场，另行核对可信证据。整组回滚及恶意宿主不在本次保障范围。

The diagnostic follows the [provisioning](PROVISION.md) path restrictions to exclude checkouts, bundles and conflicting state stores. It examines the existing lock, the three records if present and the two 32 MiB regular images under `volumes`. It uses nonblocking shared locks and read-only descriptors, checks 0700 directories, 0600 files, ownership and link count, streams digests and rechecks names and metadata. The terminal checkpoint at boot 32 remains inspectable. Counts are checked for range and increase between records, without reconstructing per-boot modes or workloads. It never mounts or interprets an image and does not verify credentials, guest receipts, logs, task effects or complete history. Unchanged bytes cannot rule out external effects. Preserve all evidence for separate review. Whole-set rollback and a hostile host remain outside this check.

## 轻量测试 / Lightweight tests

```sh
python3 -B -W error -m unittest -v distribution.unified.test_reconcile
```

测试仅新建合成稀疏文件，不使用历史私有卷、实机、虚机或模型服务。文件与锁测试要求 Linux 非 root 用户，其他平台仅验证分类与输出。

Tests create synthetic sparse files without using prior private images, hardware, guests or model services. File and lock tests require an unprivileged Linux account. Other platforms exercise classification and output only.
