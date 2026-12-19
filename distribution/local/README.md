# Parallel host checks / 并行宿主检查

Run from a trusted checkout as a regular user on Linux with Python 3.11 or newer. The helper uses the standard library. The tests also compile and run local programs. Prepare the dependencies for the suites you select, including Bash, GCC, Clang and LLD with ARM support, mtools, dosfstools, Pillow and the WQY Micro Hei font. See the [PC lab environment](../pc/Dockerfile) for the Linux packages. Use a writable local temporary filesystem that allows execution.

在可信检出目录的仓库根目录，以 Linux 普通用户运行 Python 3.11 或更新版本。工具本身只使用标准库。测试还会编译和执行本地程序，须为所选套件备齐依赖，包括 Bash、GCC、支持 ARM 的 Clang 与 LLD、mtools、dosfstools、Pillow 和文泉驿微米黑字体。Linux 软件包见 [PC 实验环境](../pc/Dockerfile)。本地临时文件系统须允许写入和执行。

```sh
python3 -B distribution/local/verify.py
python3 -B distribution/local/verify.py -j 2 --suite forge --suite indicator --json
python3 -B distribution/local/verify.py --suite pc --timeout 600 --fail-on-skip
python3 -B -m unittest discover -s distribution/local -v
```

The first command runs `unittest` discovery in `distribution/{forge,indicator,constellation,pc}` and includes `distribution/mesh` when present. Repeat `--suite` to select specific suites. Explicitly selecting an absent suite fails. The last command tests the helper itself.

第一条命令在 `distribution/{forge,indicator,constellation,pc}` 分别执行 `unittest` 测试发现。若已有 `distribution/mesh`，一并执行。可多次使用 `--suite` 指定范围，显式选择缺失的套件会失败。最后一条命令验证工具本身。

## Scheduling and results / 调度与结果

- `-j` / `--jobs` sets a positive upper bound. The worker count also respects the suite count, available CPUs and an estimate of free RAM. Linux considers CPU affinity, `MemAvailable` and visible cgroup v2 limits under `/sys/fs/cgroup`. The estimate reserves 512 MiB and allows another 512 MiB per worker. Low or unknown memory falls back to one worker. This estimates concurrency and imposes no hard memory quota.
- `-j` / `--jobs` 以正整数设定并发上限。实际并发还受套件数、可用 CPU 与剩余内存估计值限制。Linux 读取 CPU 亲和性、`MemAvailable` 以及 `/sys/fs/cgroup` 下可见的 cgroup v2 限额。预留 512 MiB 后，每个进程按 512 MiB 估算。内存不足或未知时串行运行。估算只决定并发度，不强制内存配额。

- Each suite runs in a separate interpreter with a private `TMPDIR`, `TMP` and `TEMP`. All share the checkout and operator privileges. Set `--timeout` to 1–3600 seconds per suite, including startup. The default is 300. Linux stops the worker's process group on timeout or cancellation. Windows portability runs use best-effort process tree cleanup. No sandbox is provided.
- 每组测试使用独立解释器和私有临时目录，分别设置 `TMPDIR`、`TMP` 和 `TEMP`。各组共享检出目录和操作者权限。每组的 `--timeout` 含启动时间，可设为 1 至 3600 秒，默认 300 秒。超时或取消时 Linux 停止对应进程组，Windows 移植性测试尽力清理进程树。工具不提供沙箱。

- Exit 0 requires each selected suite to run tests and succeed. Exit 1 indicates a failure, error, timeout, empty or entirely skipped suite, missing result or temporary workspace problem. Partial skips are counted and fail with `--fail-on-skip`. Invalid arguments exit 2. A failed suite does not cancel the others.
- 所有选定套件均执行测试且成功时退出码为 0。测试失败、异常、超时、空套件、整组跳过、结果缺失或临时目录出错时退出码为 1。部分跳过会单独计数，指定 `--fail-on-skip` 时也算失败。参数错误返回 2。单组失败后仍执行其余套件。

- `--json` prints one report on stdout in selection order. Totals count test methods run and skip events, which can include subtests. Only completed reports contribute counts. Stderr includes up to the last 16 KiB of each failed suite's log. Keep diagnostics private. Temporary logs are removed on normal cleanup. These checks supply host evidence only. Guest boots, physical hardware and formal CTS results require separate verification.
- `--json` 在标准输出按选择顺序打印一份报告。总数分别统计运行的测试方法和跳过事件，后者可能包含子测试。仅汇总已返回完整结果的套件。标准错误输出各失败套件日志末尾至多 16 KiB，请妥善保管诊断信息。正常清理会移除临时日志。这些检查只提供宿主证据，来宾启动、实机与正式 CTS 均需另验。
