# One median per process / 每次计算独占一个进程

[Supervisor / 监管](SUPERVISOR.md) · [ADR-038](../../spec/adr/ADR-038-continuity.md) · Batch 68 / 第 68 批

The trusted Linux operator builds [worker.c](worker.c) in a private directory and passes its absolute path to the supervisor. Only the samples come from the request. Never take the executable, arguments or environment from a task. Keep the directory and its ancestors protected against replacement. [worker.py](worker.py) checks the name, owner, mode, canonical path and ELF prefix. Those checks cannot authenticate code. Review the build, loader and libraries separately. All three run before the filter can constrain the worker.

受信 Linux 操作者在私有目录构建 [worker.c](worker.c)，把绝对路径交给监管模块。请求仅提供样本，任务不得指定可执行文件、参数或环境。防止他人替换部署目录及其上级目录。[worker.py](worker.py) 检查文件名、属主、权限、规范路径和 ELF 前缀。这些检查无法认证代码，须另行审核构建产物、加载器和依赖库。过滤器启用之前已有这些代码运行。

## Local check / 本机验证

From the repository root, use an ordinary account without capabilities on Linux x86-64 with seccomp filters, `close_range`, GCC, glibc and Python 3.11+. Keep tests in an isolated network namespace. Use a private executable temporary filesystem. The direct call below checks the computation only. For task authorization and receipt submission use the supervisor.

在仓库根目录使用无特权、无附加能力的普通账户。环境为支持 seccomp 过滤器和 `close_range` 的 Linux x86-64，安装 GCC、glibc 和 Python 3.11 以上版本。测试在隔离网络命名空间内运行，临时目录须私有且可执行。以下直接调用只验证计算，任务授权和回执提交须经监管模块。

```sh
set -eu
umask 077
lab=$(mktemp -d)
cc -std=c11 -O2 -Wall -Wextra -Werror distribution/continuity/worker.c -o "$lab/worker"
python3 -B -c 'from pathlib import Path
from sys import argv
from distribution.continuity.worker import run
print(run(Path(argv[1]).resolve(), [19, 7, 3, 11, 23]))' "$lab/worker"
python3 -B -m unittest -v distribution.continuity.test_worker
```

Expect `11`. Tests compare the result with Python's median, inspect live kernel limits, reject malformed requests and replies, check process cleanup and observe `SIGSYS` when a separate probe invokes forbidden system calls under the same filter. The probe opens no connection.

预期输出为 `11`。测试与 Python 中位数函数比对，读取实际内核限额，验证错误输入和回复遭拒以及进程回收。独立探针使用相同过滤器发起被禁系统调用，预期收到 `SIGSYS`。探针不建立网络连接。

## Limits / 限制

- One new process per call, empty environment, working directory `/`. Before reading any input, the worker verifies the pipes, closes all other descriptors, disables dumps and enables `no_new_privs`. The kernel permits only `read(0)`, `write(1)` and `exit_group`. Setup failure aborts the request. / 每次调用启动新进程，环境为空，工作目录为 `/`。读取前检查管道、关闭其余描述符、禁用转储并启用 `no_new_privs`。内核仅放行 `read(0)`、`write(1)` 和 `exit_group`。初始化失败即中止。
- Hard and soft limits are one CPU second, 16 MiB of address space, two descriptors and zero for new processes, regular file growth and core dumps. The parent enforces a positive timeout of at most three seconds and kills and reaps a stalled child. / 软硬限额均为 CPU 一秒、地址空间 16 MiB、两个描述符。进程数限额、普通文件增长及核心转储限额均为零。父进程设置不超过三秒的正超时时间，终止并回收卡住的子进程。
- An odd list of 1–31 integers from 0 to 1,000,000 inclusive becomes little-endian unsigned 32-bit words followed by EOF. Both sides check the bounds. Success requires a clean exit and exactly one word with the correct median rank. All other outcomes fail without retry. / 输入为 1 至 31 个整数，数量为奇数，取值含两端 0 至 1,000,000。按小端无符号 32 位编码，以 EOF 结束。两端均检查边界。只有正常退出且恰好返回一个符合中位数次序的整数才算成功，其他情况均失败且不重试。

This lab covers one reviewed, pure service on the host. It shares the operator UID and provides no per-service namespaces, cgroup or protection from a malicious deployment. Keep third-party code out. File and socket denial give partial evidence for REQ-003 and REQ-015. CTS-003 remains `not_run` because the full untrusted harness, grant and audit scenario is outside this test. Remove the optional worker only after stopping dispatch and draining active work.

本实验只覆盖宿主上一个经审核的纯计算服务。进程与操作者共用 UID，不提供逐服务命名空间、控制组或恶意部署防护。禁止接入第三方代码。文件和套接字拒绝测试只为 REQ-003 和 REQ-015 提供局部证据。测试未覆盖完整的不受信任 Harness、授权和审计场景，CTS-003 仍为 `not_run`。移除可选程序前先停止派发并等待在途任务结束。
