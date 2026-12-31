# PAOS Full · Developer Preview 1 RC / 开发者预览候选

Private offline lab, x86-64 QEMU only. No physical installation, personal data, NIC, model key or hosted service. Use a private directory. Verify the archive digest from your coordinator **before** executing code. In the extracted directory, check SHA256SUMS and review the applications. A local digest cannot authenticate a publisher.

私有离线实验包，仅限 x86-64 QEMU。不要写入实机、导入私人文件、配置网络或密钥。先独立核对交付归档摘要，解包后核验 SHA256SUMS 并审阅应用。摘要不能认证发布者。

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
