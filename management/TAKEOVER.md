# Move PAOS development to a new machine / 换机接管 PAOS

[Rules / 规则](BATCHES.md) · [Handover / 交接](HANDOVER.md) · [QA / 验证](QA.md) · [Modules / 模块](MODULES.md)

## First start / 首次使用

Install Git and Python 3.11+ with venv and pip. Use a trusted full clone in a private directory. A ZIP has no Git ancestry. Native Windows supports the portable checks. Use a separate native Linux checkout for Linux Core and QEMU. Under WSL2 use the Linux home filesystem. Check free space on the Windows disk backing WSL as well.

安装 Git、Python 3.11 以上版本及 venv 和 pip。请在私有目录完整克隆可信仓库。ZIP 缺少 Git 历史。Windows 原生支持跨平台检查。Linux Core 与仿真使用独立的 Linux 原生检出。WSL2 请在 Linux 家目录克隆，另核对虚拟磁盘所在的 Windows 分区余量。

~~~sh
git clone https://github.com/JayM0826/PAOS.git
cd PAOS
~~~

Open the root in Codex and ask **“Take over PAOS. Check the environment and report the handover.”** The agent follows [AGENTS.md](../AGENTS.md). This starts inside a user session. Cloning starts no agents, services, VM or batch.

在 Codex 打开根目录，输入 **「接管 PAOS，检查环境，汇报当前交接。」** Agent 按根目录规则在本次会话执行。克隆本身不会启动 Agent、系统服务、虚拟机或批次。

| Goal / 目的 | Windows PowerShell | Linux Bash |
|---|---|---|
| Local report / 离线报告 | `./bootstrap.ps1 --json` | `bash bootstrap.sh --json` |
| Live public check / 核验公开主线 | `./bootstrap.ps1 --check-main` | `bash bootstrap.sh --check-main` |
| Private Python, no downloads / 只初始化独立 Python | `./bootstrap.ps1 --init` | `bash bootstrap.sh --init` |
| Install and test / 联网安装并验证 | `./bootstrap.ps1 --install --verify` | `bash bootstrap.sh --install --verify` |
| Reuse and test / 复用并验证 | `./bootstrap.ps1 --init --verify` | `bash bootstrap.sh --init --verify` |
| Offline wheels / 离线安装并验证 | `./bootstrap.ps1 --wheels D:\wheels --verify` | `bash bootstrap.sh --wheels "$HOME/wheels" --verify` |

If local policy blocks PowerShell scripts, replace `./bootstrap.ps1` with `py -3 -I -B -S tools/takeover.py` from the root. Use `python` if the launcher is absent. No policy change is needed. On Linux the equivalent prefix is `python3 -I -B -S tools/takeover.py`.

PowerShell 策略限制脚本时，在根目录将表中入口换成 `py -3 -I -B -S tools/takeover.py`，参数不变。无 Python 启动器时使用 `python`。保持执行策略不变。Linux 也可直接使用上表对应的 Python 入口。

## How to read the result / 解读报告

Exit 0 covers requested checks only. Exit 1 means blocked, exit 2 indicates bad arguments or a missing launcher prerequisite. Use `--json` for `paos.takeover.1`. It reports CPU availability, a memory snapshot, checkout and home disk space, a conservative build-job hint, virtualization indicators, missing lab tools, Git revision and the bounded next-batch brief. CPU count is not agent capacity. Tool discovery cannot establish that WSL, KVM, Dot, Cloud, a login or a particular model works. Check those capabilities in the current session and follow [QA](QA.md) for an independent replacement if necessary. Record untested facilities explicitly.

退出码 0 仅表示请求的检查通过，1 为阻塞，2 表示参数或启动条件错误。JSON 报告给出 CPU、可用内存快照、仓库与家目录余量、建议构建并发、虚拟化线索、台架缺项、Git 提交及下一批摘要。CPU 数量不能推断 Agent 槽位。发现命令不代表 WSL、KVM、Dot、云端、登录或模型可用。请在当前会话分别核实，必要时按 QA 指派独立替补，列明未测项。

Default checks run locally. A clean feature branch can be inspected but cannot pass `--check-main`. This option compares the local handover baseline and exact clean main with the fixed public JayM0826/PAOS GitHub API, independently of local remotes. It checks the latest main push for ci.yml, the run attempt, required jobs and all job conclusions, then reads the attempt and ref again. No access token is required. Windows uses the system curl.exe. Linux uses Python TLS. Review the configured push destination, open PRs, issues and previous writer separately. Recheck at the time of writing. The new bootstrap does not fetch Git refs, switch branches or claim write ownership.

默认只做本地检查。干净功能分支可供查看，但无法通过主线核验。联网模式独立于本地远端，核对交接基线及干净主线与固定公开仓库提交，检查 ci.yml 最新主线推送、运行轮次、必需作业及所有作业结论，再次读取轮次和主线。无需访问令牌。Windows 使用系统 curl.exe，Linux 使用 Python TLS。另查推送目的地、未合并 PR、任务与原协调者状态，写入前再次核验。工具不自动拉取 Git 引用、切换分支或接管写入权。

## Environment boundaries / 环境边界

`--init` creates or reuses a private venv under the user's `.paos-dev/<checkout hash>`. Trust the local account and its home. The marker checks interpreter and configuration continuity, not hostile modification of installed packages. Inspect failed or mismatched environments and preserve them. A new checkout path gives a separate environment. No global Python installation, shell profile or Codex settings are modified. `--verify` alone checks the invoking Python. It runs handover, layout, bilingual, pilot, headless, specification and standalone SDK checks.

独立环境位于当前用户家目录的 `.paos-dev/<检出路径摘要>`。本机用户与家目录须可信。标记检查解释器和配置连续性，不防恶意篡改包内容。初始化中断或标记不符时请保留现场并核查，换检出路径可隔离重建。不改全局 Python、启动配置或 Codex 设置。单用 `--verify` 验证当前解释器，包括交接、布局、双语、原型、无界面依赖、规范与独立 SDK。

`--install` uses binary distributions of jsonschema (4.22 to below 5) and Pillow (10+) from PyPI. Versions are ranges. With older Windows venv pip, system pip 24.2+ can install into the private target using system certificate support. Never disable TLS verification. For offline installation prepare a reviewed local directory on a machine with the same OS, architecture and Python version. The offline installer requests the current dependency set without resolving additional URLs and runs pip check. Do not supply network drives or symlinked package sources.

联网安装使用 PyPI 二进制包，版本范围如上，未锁定完整依赖树。Windows 可用支持系统证书的新版系统 pip 安装到指定的独立环境。禁止关闭 TLS 核验。离线使用相同系统、架构与 Python 版本预先准备并审查本地包目录。离线模式显式选取当前依赖，不继续解析其他下载地址，并检查依赖完整性。禁用网络盘和链接目录作为包源。

~~~sh
python -m pip download --only-binary=:all: -d wheels "jsonschema>=4.22,<5" "Pillow>=10"
~~~

## Linux Core and lab / Linux 核心与台架

Use non-root x86-64 Linux, a native filesystem, at least 3 GiB free in the lab and additional build space. Provision the OS tools and kernel from the reviewed [PC build environment](../distribution/pc/Dockerfile) in a dedicated lab. Install a trusted rustup or the exact compiler in rust-toolchain.toml. The script does not install system packages, kernels, WSL or firmware. It creates private ~/qa-lab and runs directories, checks tools, OVMF, storage and Pillow, builds the locked workspace with Cargo frozen, then exercises the Python SDK against the built Rust Core. Build cache is under the managed environment. The first command below permits PyPI, rustup toolchain installation and Cargo dependency downloads. The second uses the prepared cache.

使用普通用户、x86-64 Linux、原生文件系统，台架至少预留 3 GiB，另留编译空间。按上述 PC 环境准备系统工具和内核，提供可信 rustup 或精确版本的编译器。脚本不自动安装系统包、内核、WSL 或固件。它建立私有台架及运行目录，检查工具、固件、存储和 Pillow，使用冻结依赖构建工作区，并用真实 Rust Core 联验 SDK。构建缓存位于独立环境下。下列首条允许下载 Python 包、Rust 工具链及 Cargo 依赖，第二条复用缓存。

~~~sh
bash bootstrap.sh --install --verify --lab --fetch
bash bootstrap.sh --lab --verify
~~~

`core_sdk_passed_no_vm` does not count as a guest boot. For an independently authorized VM run use [QA](QA.md) with its dedicated Python and native lab. The lab runner has its own release target. No credentials, media, old sessions, caches or service connections are imported.

核心联验不计作来宾启动。获准仿真时另按 QA 使用专用 Python 和原生台架，台架脚本使用独立发布缓存。工具不导入凭据、介质、旧会话、缓存或服务连接。

## Recovery by failed_stage / 按失败阶段恢复

| Stage / 阶段 | Action / 处理 |
|---|---|
| clean_checkout, checkout_changed | Verify Git and preserve local work. Recheck a stable clean clone. / 核对 Git，保留改动，在稳定干净副本复验。 |
| handover, checkpoint | Check the tracked brief, main branch, full history and record-only checkpoint. / 核对交接、主线分支、完整历史与基线后的记录变更。 |
| github_main_ci | Check network, rate limits, TLS and current CI. Pending or unverifiable means wait. / 核对网络、限流、证书及 CI，未完成或未核验时暂缓集成。 |
| private_venv, python_dependencies | Check venv support, permissions, disk space and trusted wheel inputs. / 检查 venv、权限、磁盘与离线包。 |
| linux_lab, lab_tools, native_filesystem, lab_free_space, native_linux_x86_64_nonroot, cargo_frozen_build | Check lab prerequisites, pinned compiler, Cargo cache and private directories. / 检查台架前置条件、编译器版本、依赖缓存和私有目录。 |
| Script or SDK / 脚本或 SDK | Run the named check separately in the same environment. Keep diagnostics private. / 在同一环境单独复验失败项，原始日志保留在本地。 |

No automatic continuation. `launch_authorized` remains false. A new batch requires an explicit scope. / 不自动续跑，启动授权恒为假。新批次需明确范围。
