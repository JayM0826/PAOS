# PAOS · A task outlives its window / 关闭界面后继续执行任务

[Lab build / 实验构建](../distribution/constellation/README.md) · [GUI independence / 图形界面独立](../spec/adr/ADR-032-ui-independence.md) · [PC Live USB](../distribution/pc/LIVE.md)

Start one memory check on Desktop. Close the graphical panel **before Edge takes the sample**. When a new panel opens, it must show the result that the Desktop service stored while no panel was running. This guide covers an isolated experiment with three x86_64 QEMU guests.

在 Desktop 上发起一次内存检查，**在 Edge 采样前关闭图形面板**。重新打开面板时，须能看到 Desktop 后台服务在面板退出期间保存的结果。本指南适用于三个 x86_64 QEMU 来宾组成的隔离实验。

## 1. Follow the task / 观察任务

```text
Desktop panel        Desktop service         Edge                  Server
  S  Start  --------> REQUEST 1
  X  Close  --------> DETACHED 1
  [absent]                                  READ 1
                                            SAMPLE 1 T A --------> Analyze
  [absent]            STORED 1 <---------------------------------- RESULT 1 T A status
  R  Reopen <-------- RESTORED 1 T A status
  Q  Shut down
```

**Figure.** Arrows show the logical flow. The lab host relays fixed serial frames and uses QEMU's control interface (QMP) to send keys and capture the screen. There are no guest network adapters, attached disks or interactive host windows. The script drives the sequence automatically. The keys below explain the recording.

**图示说明。** 箭头表示逻辑流程。实验主机中继固定串口报文，使用 QEMU 控制接口（QMP）发送按键并截屏。来宾不接网卡或磁盘，宿主不弹出交互窗口。脚本自动完成操作，下列按键用于对照记录。

**Why wait for X?** The demonstration delays the relay until the panel exits and the screen clears so reviewers can verify that work continues without a GUI. The Desktop service can also receive the result while the panel stays open. In that case, the same panel updates from pending to complete once. Closing the panel grants no permissions.

**为什么等待 X？** 演示脚本等到面板退出并清屏才放行中继，以便核实后台工作在无界面时仍能继续。面板保持打开时，Desktop 服务也能接收结果，原面板从等待状态直接更新至完成状态一次。关闭面板不授予任何权限。

| Step / 步骤 | Screen in `evidence/` / 画面 | What to verify / 核查要点 |
| --- | --- | --- |
| Ready / 就绪 | `ready.png` | A panel exists. No memory values yet. / 面板已启动，尚无内存读数。 |
| **S** · Start / 发起 | `pending.png` | The original panel shows task 1 pending. / 原面板显示任务 1 等待采样。 |
| **X** · Close / 关闭 | `detached.png` | A fully black frame is expected. The panel PID is zero at both `DETACHED 1` and `STORED 1`. / 此时应为全黑画面。面板退出和结果存入时，面板进程号均为零。 |
| **R** · Reopen / 恢复 | `restored.png` | A new panel PID, the same Desktop service PID and the same values as the Server result. / 面板进程号改变，Desktop 服务进程号不变，数值与 Server 返回结果一致。 |
| **Q** · Shut down / 关机 | No fifth frame / 无第五张图 | Edge and Server receive `STOP` first. Check all three `guest-shutdown` events. / Edge 和 Server 先收到 `STOP`。核对三个来宾的正常关机事件。 |

Edge reads its own `MemTotal` (T) and `MemAvailable` (A) from `/proc/meminfo` in KiB. Server classifies a fixed local question. Only the deterministic calculation uses the sample. Expect `LOW` when `5 × A < T`, otherwise `NORMAL`, including at exactly 20%. Compare the original counts in the transcript before rounding.

Edge 从自己的 `/proc/meminfo` 读取内存总量 `MemTotal`（T）和可用量 `MemAvailable`（A），单位为 KiB。Server 在本地对预置问题做意图分类，样本只用于确定性计算。若 `5 × A < T`，应为 `LOW`，否则为 `NORMAL`，恰好 20% 也归入后者。复算请使用记录中的原始计数。

## 2. Download and verify / 下载与复核

Use the final **batch 35** run linked from [#206](https://github.com/JayM0826/PAOS/issues/206) and the matching source commit. Preview 50501583899 predates Server trimming. Its CLI still embeds the HTML exporter and cannot pass this inventory check.

使用 [#206](https://github.com/JayM0826/PAOS/issues/206) 中的**第 35 批最终工作流**与对应源码提交。预检 50501583899 早于 Server 裁剪，旧 CLI 仍含 HTML 导出模板，无法通过本版清单核验。

Open [GitHub Actions](https://github.com/JayM0826/PAOS/actions/workflows/ci.yml) for the exact tested revision. Check the `rust-local-pilot (x86_64)` job and its guest archive step in the [workflow](../.github/workflows/ci.yml). Download **`paos-constellation`** from that run's artifacts. Record the run, attempt, artifact ID and independently reported ZIP digest. The separate `pc-live-x86_64` archive covers the UEFI USB experiment.

在 [GitHub Actions](https://github.com/JayM0826/PAOS/actions/workflows/ci.yml) 找到目标受测提交，核对[工作流](../.github/workflows/ci.yml)中 `rust-local-pilot (x86_64)` 作业及多机归档步骤。从该次运行的 Artifacts 下载 **`paos-constellation`**。记录运行编号、尝试次数、归档 ID 和独立取得的 ZIP 摘要。另一个 `pc-live-x86_64` 归档用于 UEFI 启动盘实验。

Use Bash on Linux, GNU coreutils, unzip, Python 3.11+ and Pillow. Start at the root of a trusted checkout of the tested commit, including the merge commit for a merge build. In the same shell, set `PAOS_ZIP` to the absolute ZIP path, `PAOS_ZIP_SHA256` to its 64 lowercase hex digits and `PAOS_COMMIT` to the expected 40-character commit SHA. If the reference values are missing, leave verification pending.

使用 Linux 上的 Bash、GNU coreutils、unzip、Python 3.11 以上版本和 Pillow。从可信受测提交的仓库根目录开始，合并构建使用实际受测的合并提交。在同一终端设置 `PAOS_ZIP` 为 ZIP 绝对路径，`PAOS_ZIP_SHA256` 为 64 位小写十六进制归档摘要，`PAOS_COMMIT` 为预期的 40 位提交 SHA。参考值缺失时保留待验状态。

```bash
set -euo pipefail
[[ "${PAOS_ZIP:?}" == /* && "${PAOS_ZIP_SHA256:?}" =~ ^[0-9a-f]{64}$ ]]
[[ "${PAOS_COMMIT:?}" =~ ^[0-9a-f]{40}$ ]]
test "$(git rev-parse HEAD)" = "$PAOS_COMMIT"
printf '%s  %s\n' "$PAOS_ZIP_SHA256" "$PAOS_ZIP" | sha256sum --check --strict -
lab=$(mktemp -d /tmp/paos-constellation.XXXXXXXX)
printf '%s\n' "$lab"
unzip -q "$PAOS_ZIP" -d "$lab"
(cd "$lab" && sha256sum --check --strict SHA256SUMS)
test "$(cat "$lab/source.txt")" = "$PAOS_COMMIT"
python3 -B distribution/constellation/inventory.py "$lab/images"
python3 -B distribution/constellation/headless.py --check "$lab/images" "$lab/headless"
python3 -B distribution/constellation/run.py --check "$lab/images" "$lab/evidence"
```

Stop on any failure. Keep these directories intact and separate. Both checks require ordinary absolute local paths without links or parent traversal.

任何一步失败都应停止。保持下列目录原样且彼此独立。两项检查均使用普通本地绝对路径，不含链接或上级目录跳转。

| Path / 路径 | Scope / 核查范围 |
| --- | --- |
| `images/` | One `vmlinuz` plus `desktop.gz`, `edge.gz` and `server.gz` initial RAM filesystems. / 一个内核与三份独立的内存根文件系统。 |
| `headless/headless.json` | Separate two-guest run with Edge and Server only. Memory can differ between boots. / 单独启动 Edge 和 Server 的无图形双机实验。不同启动的内存读数可有差异。 |
| `evidence/constellation.json` | Three-guest transcript, process IDs, outcome and SHA-256 digests of images and four PNGs. `tx` and `rx` use the host's perspective. / 三机交互记录、进程号、结果、镜像及四张 PNG 的 SHA-256。收发方向以主机为准。 |
| `tests.log` | Inspect individual host tests and skips. Keep their verdicts separate from QEMU. / 核对主机测试及跳过项，与 QEMU 结果分别判定。 |

Exit 0 from both `--check` commands means the records are internally consistent. The tools replay the expected order, recompute the threshold, check file digests and examine the frame changes. They do not boot guests, compare exact glyphs or establish authenticity. Inspect the CI run independently.

两条 `--check` 命令均以 0 退出，表示记录内部一致。工具重放预期顺序、复算阈值、核对文件摘要并检查画面变化。离线检查不启动来宾、不逐字比对字形，也不能证明材料来源。须独立核查 CI 运行。

## 3. Repeat the experiment / 重跑实验

For a fresh build, follow the [lab instructions](../distribution/constellation/README.md) with `mode=full`. To rerun trusted archived images, continue in the same shell as an unprivileged user in an isolated Linux x86_64 environment with `qemu-system-x86_64` and the [builder's font and Pillow](../distribution/pc/Dockerfile). Each guest uses TCG, one virtual CPU and 768 MiB RAM. Give each run a new empty directory outside the archive.

从源码重建请按[实验指南](../distribution/constellation/README.md)设置 `mode=full`。重跑已核验且可信的归档镜像时，在隔离的 Linux x86_64 环境中以普通用户继续使用同一终端，准备 `qemu-system-x86_64` 及[构建环境所用的字体和 Pillow](../distribution/pc/Dockerfile)。每个来宾使用 TCG、一个虚拟 CPU 和 768 MiB 内存。每次运行都在归档外新建空目录。

```bash
test "$(id -u)" -ne 0
fresh=$(mktemp -d /tmp/paos-replay.XXXXXXXX)
mkdir "$fresh/headless" "$fresh/evidence"
python3 -B distribution/constellation/headless.py "$lab/images" "$fresh/headless"
python3 -B distribution/constellation/run.py "$lab/images" "$fresh/evidence"
python3 -B distribution/constellation/headless.py --check "$lab/images" "$fresh/headless"
python3 -B distribution/constellation/run.py --check "$lab/images" "$fresh/evidence"
printf '%s\n' "$fresh"
```

The live run also checks the rendered text and guest shutdown. Reject an early sample, changed service PID, repeated request, wrong result, stale screen, missing shutdown or timeout. Preserve the failing output for diagnosis. Compare each run against its own sample.

实际仿真还检查画面文字和来宾关机。提前采样、服务进程号改变、重复请求、错误结果、旧画面、缺失关机记录或超时均应判为失败。保留失败输出以供排查。每次运行均用本轮样本核对。

## 4. Test a different front end / 换用另一种前端

The [Linux host tests](../distribution/constellation/test_alternate.py) use GCC, a pseudo-terminal, `/proc`, the matching font and Pillow. Each runs one Desktop controller with a private temporary display buffer. Check the named tests in `tests.log` or run them from the same checkout.

[Linux 主机测试](../distribution/constellation/test_alternate.py)需要 GCC、伪终端、`/proc`、配套字体和 Pillow。每项测试运行一个 Desktop 控制器，使用独立的临时显示缓冲。可核对 `tests.log` 中下列用例，或在同一份源码上运行。

```bash
python3 -B distribution/constellation/test_alternate.py -v \
    Replacement.test_graphics_to_text_to_graphics_without_resubmission \
    Replacement.test_text_completes_without_detach
```

Require both tests to run without skips. They use fixed samples. The first checks graphical → ASCII → graphical presentation with one stored result. The second delivers a result to an open text panel and checks that its PID stays the same. The three-guest demo restarts the graphical panel. It does not switch to ASCII or inject a crash. The [controller fault test](../distribution/constellation/test_desktop.py) is separate.

须确认两项均实际执行且没有跳过。两项测试均使用固定样本。第一项核对图形 → ASCII 文本 → 图形三次呈现沿用同一份结果。第二项将结果送到保持打开的文本面板，核对面板进程号不变。三机演示重启的是图形面板，不会切换至文本界面或注入崩溃。[控制器故障测试](../distribution/constellation/test_desktop.py)另行判定。

All state is volatile. The host relay exposes no public RPC. This experiment cannot establish peer authentication, durable recovery, hardware support or system CTS completion. Physical testing remains `not_run`.

状态仅在本次启动内有效。主机中继不开放公共 RPC。实验无法证明对端认证、持久恢复、实机支持或系统 CTS 完成。实机测试保持 `not_run`。
