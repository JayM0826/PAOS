# Recover a memory task after interruption / 中断后恢复内存任务

[Core apps / Core 应用](CORE-APPS.md) · [Journal / 双槽日志](journal.py) · [Checkpoint / 检查点](checkpoint.py) · [Transaction / 事务](transaction.py) · [Results / 实测记录](../../PROGRESS.md)

**Scope.** This offline QEMU exercise checks five items in one committed generation on a dedicated 1 MiB synthetic disk. The two scenarios use separate disks. They do not restore a Full installation, a filesystem, the F8 document collection or a whole disk. Stopping a VM at a known boundary does not establish physical power-loss behavior.

**范围。** 本离线 QEMU 演练核对一块 1 MiB 合成专用盘上同一提交代次的五项数据。两个场景各用一块独立的盘。演练不恢复 Full 安装、文件系统、F8 文档集合或整块磁盘。在指定边界终止虚拟机也不能证明实机断电时的行为。

## 1. Prepare the lab / 准备台架

Use an ordinary Linux account and Bash in the PAOS repository root with [QEMU x86-64 and OVMF](BUILD.md). Set `image` to the absolute path of a reviewed Unified Full image with the recovery entry point. Set `image_sha` to the independently approved SHA-256 of that **image file**. The app declaration has its own digest. Use only generated test data. Never supply a physical disk, a personal volume or a previous run directory.

在 PAOS 仓库根目录，用 Linux 普通账户和 Bash 操作，准备 [QEMU x86-64 和 OVMF](BUILD.md)。将 `image` 设为已审查且含恢复入口的统一 Full 镜像绝对路径，`image_sha` 取独立核准的**镜像文件** SHA-256。应用声明包另有摘要。仅使用生成的测试数据，不要传入物理磁盘、个人卷或上一次运行目录。

~~~bash
set -euo pipefail
umask 077
python3 -B -W error -m unittest distribution.unified.test_journal distribution.unified.test_checkpoint
lab=$(mktemp -d /tmp/paos-recovery.XXXXXXXX)
evidence="$lab/run"
printf '%s\n' "$evidence"
python3 -B -m distribution.standalone.recovery_vm "${image:?}" "$evidence" --sha256 "${image_sha:?}"
python3 -B -m json.tool "$evidence/recovery_vm.json"
~~~

The first command with Python checks host logic only. The VM runner creates a new evidence path under the private directory. Allow it to stop the guest at the two scheduled boundaries. Keep the directory private, including both images and the JSON report. The steps below describe expected behavior. Check the results record for actual runs.

第一条 Python 命令仅检查宿主逻辑。虚拟机运行器在私有目录下新建证据路径，并在两个预定边界主动终止来宾。请妥善保管该目录内的两份盘镜像和 JSON 报告。以下描述预期行为，实际运行情况见实测记录。

## 2. Read the eight boots / 核对八次启动

Read the `boots` entries in order. On `recovery.img`, the update revokes the delegation, cancels the pending task and replaces the text together. On `execute.img`, a new task runs through Core. Each `check` reads state without executing a task.

按顺序查看 `boots` 各项。`recovery.img` 上的一次更新同时撤销委托、取消待执行任务并替换文本。`execute.img` 上的新任务经 Core 执行。每次 `check` 只读状态，不执行任务。

| Boot / 次序 | Mode / 模式 | Expected observation / 预期观察 |
|---|---|---|
| 1 | `seed` | Generation 1, `pending`, `allowed=true`, `demo=before` / 第 1 代，待执行，已授权，原文为 `before` |
| 2 | `prepare` | Stop after writing the next payload, before publishing it / 新数据写入后、发布前终止 |
| 3 | `check` | Same as boot 1, including the original text / 与第 1 次一致，保留原文 |
| 4 | `commit` | Stop after publishing the update / 更新发布后终止 |
| 5 | `check` | Generation 2, `cancelled`, `allowed=false`, `demo=after` / 第 2 代，已取消，已撤权，正文为 `after` |
| 6 | `seed` | Independent disk, generation 1, `pending`, `allowed=true`, `demo=before` / 独立盘，第 1 代，待执行，已授权，原文为 `before` |
| 7 | `execute` | Consume delegation in generation 2, then record the result in generation 3 / 第 2 代消耗委托，第 3 代记录结果 |
| 8 | `check` | Same generation 3, `done`, `allowed=false`, same integer reading and original text / 第 3 代，已完成，授权已消耗，读数与原文不变 |

## 3. Compare all five items / 逐项核对

Compare receipts **within each disk**. At boots 2 and 4 expect `guest_poweroff=false` and `cut` equal to `prepared` and `committed` respectively. The guest emits no final receipt at these stops. The [runner](../standalone/recovery_vm.py) derives the report's `receipt` from disk. Check it against the following read-only boot. On the other six boots expect a matching guest receipt and `guest_poweroff=true`.

**在每块盘内**比较回执。第 2、4 次启动预期 `guest_poweroff=false`，`cut` 分别为 `prepared` 和 `committed`。这两次来宾未发出最终回执，报告中的 `receipt` 由[运行器](../standalone/recovery_vm.py)读取盘上状态生成。用下一次只读启动的结果核对它。其余六次启动应收到内容匹配的来宾回执，且 `guest_poweroff=true`。

Check each boot's I/O counts. The read-only checks must preserve `disk_sha256` from the immediately preceding boot. A prepared write can change this disk digest while leaving the selected generation unchanged. The two disks must have distinct identity hashes.

逐次检查读写计数。每次只读检查的 `disk_sha256` 必须与紧邻的上一次启动一致。准备写入可能改变盘摘要，但选中的代次仍保持不变。两块盘的身份摘要必须不同。

| Item / 项目 | What to compare / 核对内容 |
|---|---|
| Declaration / 声明包 | `pin` binds the original manifest bytes and must remain stable / `pin` 对应原始清单字节，应保持不变 |
| Delegation / 委托 | `allowed` is true only while pending / 仅待执行时为真 |
| Task / 任务 | Compare `task` and `result`. Only `done` has an integer value in MiB. All other results are `null` / 对照任务与结果，仅已完成时有整数 MiB 读数，其余均为空值 |
| Identity / 身份 | `identity_hash` stays stable through each disk's reboots / 各盘重启前后身份摘要保持不变 |
| Text / 文本 | `file_hash` tracks the synthetic `demo` text. It changes with the cancellation and stays stable through execution / 文本摘要随取消操作一同改变，执行任务时保持不变 |

The [guest](recovery_guest.py) embeds the reviewed `org.demo.meter` declaration for `available_mib`. No external app file is needed. Compare the receipt's `pin` with the approved declaration digest. To reproduce the two expected `file_hash` values independently, hash the ASCII text without a newline.

[来宾](recovery_guest.py)内置经审核的 `org.demo.meter` 声明，读取 `available_mib`，无需另传应用文件。将回执中的 `pin` 与核准的声明摘要核对。要独立计算两种预期 `file_hash`，请对不含末尾换行符的 ASCII 文本求摘要。

~~~bash
printf '%s' before | sha256sum
printf '%s' after | sha256sum
~~~

## 4. Handle uncertainty / 处理未决结果

The [journal](journal.py) alternates between two slots. A prepared payload alone cannot replace the committed state. Treat a rejected journal, a mixed generation, a missing report or an unexpected exit as a stop condition. Preserve the evidence. Avoid rewriting the disk or rerunning the task to obtain a missing receipt.

[日志](journal.py)交替使用两个槽。仅写入准备数据不能替换已提交状态。遇到日志被拒绝、代次混杂、报告缺失或意外退出时应停止并保留证据。不要为了补回执而重写磁盘或重跑任务。

Only an all-zero slot marker indicates an unpublished slot. The reader still requires a verifiable commit. A malformed nonzero marker, damaged committed data or a recorded high-water generation ahead of all valid slots must stop recovery. Never select an older slot manually to bypass a rejection.

只有全零槽标记才表示该槽尚未发布。读取时仍须找到可验证的提交。非零标记损坏、已提交数据损坏或记录的最高提交代次高于所有有效槽时，恢复必须停止。不得手动选取旧槽绕过拒绝。

Before calling Core, the execution path commits `uncertain` and clears `allowed`. A lost receipt may leave that state in place. Inspect it without replay. Core and the journal commit separately. A checksum can detect corruption but cannot authenticate the source or authorize access.

调用 Core 前，执行路径先提交 `uncertain` 并清除授权。回执丢失时可能保留此状态，只核查，不重放。Core 与日志分别提交。摘要可检测损坏，不能认证来源或授予访问权限。
