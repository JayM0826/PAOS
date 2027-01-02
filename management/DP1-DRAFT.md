# PAOS Full · Developer Preview 1 · RC1

**Private review draft · 内部评审草稿**

No public binary or signature. Only use a candidate obtained through an approved private channel.

尚无公开二进制或签名。仅使用经授权私下取得的候选包。

Try a two-step task in a bootable x86-64 guest. Inspect two apps and their requested permissions before granting one run. Then build a WebAssembly app outside the PAOS repository.

启动 x86-64 来宾系统，查看一项任务如何分配给两款应用，核对权限并授权一次。随后在 PAOS 仓库外构建 WebAssembly 应用。

![Guest result from batch 452 / 第 452 批来宾结果](https://raw.githubusercontent.com/JayM0826/PAOS/657a9119b228f28daf4f920dc28c83868b163fee/assets/paos-chinese-452.png)

## Before you start / 开始前

Use a private empty directory, Python 3.11+, a regular account and QEMU x86 with TCG. Allow two virtual CPUs and 1.5 GiB for the guest. Linux graphical launch needs GTK or SDL and a display. Windows needs Python with Tk and py launcher plus a prepared WSL2 Linux distribution with Python and QEMU. No model key needed.

使用空的私有目录、Python 3.11 以上、普通账号及支持 TCG 的 x86 QEMU。为来宾预留两个虚拟 CPU 和 1.5 GiB 内存。Linux 图形启动需 GTK 或 SDL 和显示环境。Windows 需 Python、Tk、py 启动器和已装 Python 与 QEMU 的 WSL2 发行版。无需模型密钥。

Confirm this SHA-256 independently before extraction. Stop on any mismatch. A digest alone cannot identify the publisher.

解包前通过独立可信渠道核对下列摘要，任何不符都应停止。摘要本身不能认证发布者。

~~~text
86342708c0d3eafa206734790f1f49ae93ab190d3deb4be00e36ee9ac650a52e  PAOS-Full-x86_64-dp1-rc.1.tar.gz
~~~

### Windows

~~~powershell
$f = "PAOS-Full-x86_64-dp1-rc.1.tar.gz"
if ((Get-FileHash -LiteralPath $f -ErrorAction Stop).Hash -ne "86342708c0d3eafa206734790f1f49ae93ab190d3deb4be00e36ee9ac650a52e") { throw "SHA-256" }
tar -xzf $f
if ($LASTEXITCODE) { throw "Extraction failed" }
Set-Location bundle
.\Start.cmd
~~~

### Linux

~~~bash
set -eu
f=PAOS-Full-x86_64-dp1-rc.1.tar.gz
echo "86342708c0d3eafa206734790f1f49ae93ab190d3deb4be00e36ee9ac650a52e  $f" | sha256sum --check -
tar -xzf "$f"
cd bundle
python3 -IB sdk/launch453.py
~~~

For automated checks use `Start.cmd --check` or `python3 -IB sdk/launch453.py --check`. If startup fails, see CLEAN.md inside the package.

自动检查用 `Start.cmd --check` 或 `python3 -IB sdk/launch453.py --check`。启动失败请看包内 CLEAN.md。

## First task / 首个任务

Press **T**, type `memory and processes`, press Enter and review both reads. **Esc** cancels. **Y** approves once. On Windows you can also enter **查看内存和进程** and click **预览计划**. Results describe the guest. This offline vocabulary is limited. RAM sessions lose changes at shutdown.

按 **T**，输入 `neicun he jincheng` 后回车，核对两项读取。**Esc** 取消，**Y** 授权一次。Windows 也可输入 **查看内存和进程** 并点击 **预览计划**。结果来自来宾。离线词表有限，关机后内存会话不保留变更。

## First application / 首个应用

From the extracted bundle on Linux, choose an unused destination. The first three commands need no Rust. Before building, provide rustc with the wasm32-unknown-unknown standard library. Inspecting a package does not execute it. See sdk/README.md in the original bundle to run it.

在 Linux 解包目录中选一个未使用的目标路径。前三条命令无需 Rust。构建前准备 rustc 和 wasm32-unknown-unknown 标准库。检查包不会执行应用，运行步骤见原包 sdk/README.md。

~~~bash
python3 -IB sdk/install453.py "$HOME/paos-dev"
cd "$HOME/paos-dev"
python3 -IB sdk/paos.py inspect examples/monitor.paos
python3 -IB sdk/paos.py new snapshot
python3 -IB sdk/paos.py build snapshot snapshot.paos
python3 -IB sdk/paos.py inspect snapshot.paos
~~~

For private QEMU testing only. Do not write the archive to a USB device, attach personal disks, use real documents or connect model credentials.

仅限私有 QEMU 测试。不要将归档写入 U 盘、挂接个人磁盘、使用真实文档或接入模型凭据。
