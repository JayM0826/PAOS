# PAOS Full · Developer Preview 1 RC / 开发者预览候选

Private offline lab, x86-64 QEMU only. No physical installation, personal data, NIC, model key or hosted service. Use a private directory. Verify the archive digest from your coordinator **before** executing code. In the extracted directory, check SHA256SUMS and review the applications. A local digest cannot authenticate a publisher.

私有离线实验包，仅限 x86-64 QEMU。不要写入实机、导入私人文件、配置网络或密钥。先独立核对交付归档摘要，解包后核验 SHA256SUMS 并审阅应用。摘要不能认证发布者。

## Quick start / 快速启动

After verifying the archive, extract it fully. On Windows with Python 3.11+, py launcher, Tk and a prepared WSL, double-click **Start.cmd**. Select your trusted Linux distribution if prompted. On graphical Linux run `python3 -IB sdk/launch453.py`. For automated testing use `Start.cmd --check` or append `--check` on Linux. See CLEAN.md for dependencies. RAM sessions discard changes on exit.

核验后完整解包。Windows 需 Python 3.11+、py 启动器、Tk 和已备好的 WSL，双击 **Start.cmd**，如有提示请选择可信发行版。图形 Linux 运行 `python3 -IB sdk/launch453.py`。自动检查用 `Start.cmd --check` 或在 Linux 命令后加 `--check`。依赖见 CLEAN.md。关闭后内存会话不保留变更。

Windows toolbar buttons relay guest keys for selection, tasks, history, revocation and shutdown. Check the displayed scope and press **G** or **Y** yourself when requested. **Esc** returns or cancels.
Windows 工具栏可选应用、发起任务、查看历史、撤权与关机。核对范围后按提示亲自按 **G** 或 **Y**，**Esc** 返回或取消。

## Independent SDK / 独立安装开发工具

Use a new path outside the bundle under a trusted private directory. Use Python 3.11+ (python on Windows). This copies tools and examples only. Build needs Rust and the Wasm target per sdk/README.md. No checkout or admin rights needed.
选取包外可信私有目录下的新路径，使用 Python 3.11+（Windows 用 python）。仅复制工具与示例，无需源码仓库或管理员权限。编译需要 sdk/README.md 所列 Rust 和 Wasm 目标。

~~~sh
python3 -IB sdk/install453.py "$HOME/paos-dev"
cd "$HOME/paos-dev"
python3 -IB sdk/paos.py inspect examples/monitor.paos
python3 -IB sdk/paos.py new snapshot
python3 -IB sdk/paos.py build snapshot snapshot.paos
python3 -IB sdk/paos.py inspect snapshot.paos
~~~

Run SDK tests and console sessions from the original bundle. / SDK 测试及控制台会话请回到原包运行。

## Native desktop / 原生桌面

[Environment check / 环境检查](CLEAN.md) · [Release limits / 发行边界](RELEASE.md)

The guest now draws the screen and handles USB keyboard events directly. RAM mode needs no application disk, host command port, model or network. Closing the VM discards RAM reports. On a graphical Linux system run the following from this verified bundle. Add --persistent for a separate private virtual volume. Use --check with a fresh path to test headless.

来宾直接绘制屏幕、处理 USB 键盘事件。内存模式无需应用盘、宿主命令通道、模型或网络。关闭后内存报告消失。在带图形环境的 Linux 中进入已核验的包目录运行。加 --persistent 使用独立私有虚拟卷。无显示测试使用新会话目录并加 --check。

~~~sh
python3 -IB sdk/doctor.py .
python3 -IB sdk/native_vm.py . "$HOME/paos-seat"
~~~

For Windows with Python 3.11+, Tk and a prepared WSL distribution, use the RAM viewer. Replace PAOS-Lab with your distribution name. The viewer relays guest frames and keyboard input only. / Windows 安装 Python 3.11+、Tk 并备好 WSL 后，可通过内存模式查看器转发画面和按键。请换成实际发行版名称。

~~~powershell
python -IB sdk/view450.py --distribution PAOS-Lab
~~~

1 and 2 switch applications. G grants five minutes of owner read access to the selected application. R runs it. V revokes access. H cycles the last eight reports. Q powers off. Grants expire at shutdown. The separate developer console below retains installation and planning features. / 1、2 切换应用，G 仅给当前应用授予五分钟所有者读取权限，R 执行，V 撤权，H 浏览最近八份报告，Q 关机。授权不跨启动。下方独立开发控制台保留安装和规划功能。

### Ask PAOS in the guest / 来宾任务输入

Press **T**, type `memory and processes`, then press **Enter**. Check the two installed tools, read scopes and digest prefixes. **Esc** cancels without running. **Y** authorizes the displayed reads once. On the results screen press **Esc** to return. Delegation ends after each read. Existing manual owner grants retain their original expiry. Completed reports remain if a later step fails. This synchronous keyboard path accepts up to 48 ASCII letters and spaces, uses offline rules and does not contact a model.

按 **T**，输入 `memory and processes` 并回车。核对两款应用、读取范围和摘要前缀。**Esc** 取消，**Y** 单次授权并执行，结果页按 **Esc** 返回。每步结束即回收临时委托，已有手动授权按原期限保留。后续步骤失败不回滚已保存的报告。原生键盘入口接受最多 48 个英文字母及空格，按离线规则同步执行，不调用模型。

### Chinese tasks / 中文任务

In the Windows RAM viewer, click the input box, enter **查看内存和进程** with your system IME, then click **预览计划**. On a USB keyboard press **T**, type `neicun he jincheng` and press Enter. Both routes send keys to the guest. Check the Chinese goal and both read scopes before pressing **Y**. **Esc** cancels or returns. The offline vocabulary covers memory and process queries, not free-form dictation. The 48-key limit applies to the encoded draft.

Windows 内存查看器中，点击输入框，用系统输入法输入 **查看内存和进程**，点击 **预览计划**。直接使用 USB 键盘时按 **T**，输入 `neicun he jincheng` 后回车。两种方式都由来宾处理按键。检查中文目标及两项读取范围后，再按 **Y**。**Esc** 取消或返回。离线词表限于内存、进程等查询，编码后最多 48 键，不提供通用输入法或自由问答。

## First report / 第一次生成报告

Use a fresh session with this bundle. After a restart, installed apps and saved reports remain, while grants expire. In interactive mode enter commands one at a time. **Piped input stops with exit code 1 on the first denied request.** The PowerShell launcher reports this as an error. To script the successful path, omit the deliberately denied commands below.

使用此包新建会话。重启保留应用和已保存报告，授权失效。交互模式下逐条输入命令。**使用管道时，首次拒绝即停止，退出码为 1。** PowerShell 启动器会报错。编写成功路径脚本时，请跳过下文故意触发拒绝的命令。

Use Python 3.11+ and QEMU with qemu-system-x86_64 on the Linux PATH. No Rust is required for the included programs. Choose one startup method below.

在 Linux 中准备 Python 3.11+ 和 PATH 中的 qemu-system-x86_64。运行预构建包无需安装 Rust。任选下列一种启动方式。

### Windows with WSL / 使用 WSL

Extract to a private folder on a local Windows drive. In PowerShell there, replace Ubuntu with an installed WSL distribution that has the prerequisites above, including python3 and an ordinary default user. The launcher installs nothing. It verifies the copied files against SHA256SUMS and displays the monitor package details before startup.

解压至 Windows 本地盘的私有目录，在该目录打开 PowerShell。将 Ubuntu 换成已备好上述工具、可运行 python3 且默认用户为普通用户的 WSL 发行版。启动器不安装软件，将按 SHA256SUMS 校验副本，并在启动前显示监控应用包信息。

~~~powershell
.\Start-PAOS.ps1 -Distribution Ubuntu -Session first
~~~

The WSL working directory is ~/.paos-first/bundle. Use Linux paths for local inputs. The volume and logs persist under ~/.paos-first/session. After quit, repeat the same PowerShell command with -Resume to reopen it. A fresh launch requires an unused session name. Keep the original extraction unchanged.

WSL 工作目录为 ~/.paos-first/bundle，本地输入请使用 Linux 路径。状态卷和日志保存在 ~/.paos-first/session。执行 quit 后在同一条 PowerShell 命令末尾加 -Resume 可继续使用原会话。新会话需换用未使用的名称。请保持原解包目录不变。

### Linux from the extracted folder / Linux 解包目录

~~~sh
python3 -I -B sdk/paos.py inspect examples/monitor.paos
python3 -I -B sdk/paos.py console . session
~~~

### Interactive console / 交互式控制台

After READY, replace PIN with the reviewed 64-character SHA-256. The first run should be denied. Quit cleanly and reopen the same session. Check logs before granting again.

看到 READY 后，替换 PIN 为审阅过的 64 位 SHA-256。首次运行应被拒绝。正常退出后用同一目录重开，先查历史，再重新授权。

~~~text
install examples/monitor.paos PIN
run org.example.monitor
grant org.example.monitor owner - 300
run org.example.monitor
logs org.example.monitor
quit
~~~

## Try a delegated tool / 试用委托工具

Before launching the console again, inspect the process package from the extracted directory. On Windows use the first command in PowerShell with Python installed, or run the second command from `~/.paos-first/bundle` in WSL. On Linux run the second command. Review its own SHA-256 separately from the monitor digest.

重新打开控制台前，在解包目录检查进程应用。Windows 已安装 Python 时在 PowerShell 执行第一条命令，也可在 WSL 的 `~/.paos-first/bundle` 执行第二条。Linux 使用第二条。单独核对进程应用的 SHA-256，不要复用监控应用的摘要。

~~~powershell
python -I -B sdk/paos.py inspect examples/process.paos
~~~

~~~sh
python3 -I -B sdk/paos.py inspect examples/process.paos
~~~

Reopen the console, replacing PROCESS_PIN with the reviewed digest. Find `probe.process` in `tools`. The first call should return a guest process count. After revocation, the second call should be denied and the earlier report should remain in history.

重开控制台，将 PROCESS_PIN 换成已审核的摘要。在 `tools` 中查找 `probe.process`。首次调用应返回来宾内可见进程数。撤权后第二次调用应被拒绝，先前报告保留在历史中。

~~~text
install examples/process.paos PROCESS_PIN
tools
grant org.example.process owner - 300
grant org.example.process ai - 300
call probe.process
revoke org.example.process ai
call probe.process
logs org.example.process
quit
~~~

## One plan in the desktop or CLI / 桌面和命令行执行同一计划

After the two installs above, quit the CLI and reopen **the same session**. Use one interface at a time. For the desktop on Windows, use PowerShell 7 with Windows Python 3.11+ and Tk, keeping the WSL prerequisites above. For Linux, use Python with Tk and a graphical display.

按上文装好两个应用后退出命令行，重新打开**同一会话**。同一时间只用一个界面。Windows 桌面需要 PowerShell 7、Windows 版 Python 3.11+ 和 Tk，并保留上文的 WSL 环境。Linux 桌面需安装 Python 的 Tk 组件并具备图形显示环境。

~~~powershell
.\Start-PAOS.ps1 -Distribution Ubuntu -Session first -Resume -Desktop
~~~

~~~sh
python3 -IB sdk/paos.py desktop . session
~~~

The graphical console runs on the operator's computer. Both interfaces use the same controller and VM. At the command prompt or in the desktop command bar, verify the installed tools and their pins before granting access. The final command previews two steps without executing them. You can also use `plan 查看进程数量和可用内存`.

图形控制台运行在操作员电脑上。两个入口共用控制器和虚拟机。在命令行或桌面命令栏中先核对已安装工具及摘要，再授权。最后一条命令只预览两步计划，也可以输入 `plan 查看进程数量和可用内存`。

~~~text
tools
grant org.example.process owner - 300
grant org.example.process ai - 300
grant org.example.monitor owner - 300
grant org.example.monitor ai - 300
plan Count processes and show memory
~~~

Review the order and package digests. Type `next` once. Replace N with the returned task number and poll only `task N` until its status is `done`. Check the process report. Then submit the second step, using its own number M. Stop on any error or uncertain reply and inspect `tasks` and the reports.

检查顺序及包摘要。只输入一次 `next`，用返回的任务编号替换 N，仅重复查询 `task N`，直到状态为 `done`。核对进程报告后再提交第二步，使用新编号 M。如有错误或结果不明，先停止提交，查看 `tasks` 与报告。

~~~text
next
task N
logs org.example.process
next
task M
logs org.example.monitor
~~~

Try planning again and enter `abort` before `next`. No step should start. During execution, abort requests cancellation of the active step and discards pending steps. It cannot undo a completed operation. Review `tasks` and `logs` after cancellation. On restart, recheck history and grant again only if needed.

重新规划，在 `next` 前输入 `abort`，应没有新任务启动。执行中使用此命令会请求取消当前步骤并丢弃待办步骤，已完成的操作无法撤回。取消后核对 `tasks` 和 `logs`。重启后先检查历史，按需重新授权。

The bundle uses offline rules for supported read requests. The separate online test adapter requires explicit approval and checks verified rates and a spending cap by default. Only for a single fixed public sample of unknown cost may the operator explicitly enable `--allow-unpriced-test` for one request. This option is off by default. Neither interface sends these prompts to a model. Never put credentials in the bundle or the guest.

包内用离线规则解析受支持的读取请求。独立线上测试适配器须单独授权，默认核验费率和费用上限。仅在固定公开样本的费用未知时，操作员可显式启用 `--allow-unpriced-test` 进行一次请求。此选项默认关闭。两个界面都不会将这里的提示词发送给模型。不要将凭据放入包内或来宾系统。

## Five read scopes / 五种读取范围

Each example in `examples/` needs its own reviewed digest. Install before granting. Replace `process` in the example's package, ID and tool with the matching name below. For the file example, first import a synthetic sample with `put work note.txt note.txt` and use `work/note.txt` for both grants. The local file must exist in the Linux working directory.

每个示例包均须单独核对摘要，先安装再授权。按下表同时替换包名、应用标识和工具名中的 `process`。单文件示例先在 Linux 工作目录准备合成样本，再执行 `put work note.txt note.txt`，两次授权都使用 `work/note.txt`。

| Package / 包 | Capability / 能力 | Scope / 范围 | Snapshot / 快照 |
|---|---|---|---|
| `process.paos` | `process.read` | `-` | Visible process count / 可见进程数 |
| `network.paos` | `network.read` | `-` | Interface counts only, no connections / 仅统计接口，不发起连接 |
| `devices.paos` | `devices.read` | `-` | Block device count / 块设备数量 |
| `events.paos` | `events.read` | `-` | Up to 32 session changes from `put` / 本次会话最近至多 32 条写入变更 |
| `files.paos` | `files.read` | `work/note.txt` | One UTF-8 file / 单份 UTF-8 文件 |

To rebuild all five packages from the bundle on Linux, prepare Rust with `wasm32-unknown-unknown`. Use a fresh output directory outside the bundle. Review each new digest again.

在 Linux 准备 Rust 和 `wasm32-unknown-unknown`，从解包目录执行下列命令重建五个包。生成物置于包外新目录，需重新审核各自摘要。

~~~sh
out=$(mktemp -d)
bash examples/developer430/build.sh "$PWD/sdk" "$out/probes"
python3 -IB sdk/paos.py inspect "$out/probes/process.paos"
~~~

[Build your own / 开发新应用](sdk/README.md) · [Inspector and monitor / 两个应用](examples/developer420/README.md)

The offline call command (alias invoke) tests explicit delegation to an AI role. No model is included or contacted. Watch responds to console puts only. A competing edit can stop a watch. Inspect tasks, then reauthorize and rearm as needed. Installation clears session grants. Each app gets selected snapshots, never a host path or socket. Reports may contain sensitive data. Use forget before removal to clear current history. Keep the private session out of release archives.

call（别名 invoke）用于测试明确授予 AI 角色的权限，不包含或调用模型。watch 仅响应控制台 put，执行中再次编辑可能导致订阅停止。先检查 tasks 再按需重新授权和订阅。安装会清除会话授权。应用只能接收批准的快照。报告可能包含敏感数据，卸载前可用 forget 清除当前版本历史。禁止分发已使用的会话卷。

The candidate is unsigned. Do not redistribute this binary bundle pending dependency, firmware and corresponding-source review. / 候选包未签名，依赖、固件及对应源码分发审核完成前不得转发二进制包。
