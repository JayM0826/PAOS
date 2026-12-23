# Core memory apps / Core 内存读数应用

[Manifest / 清单](app_manifest.py) · [Operator CLI / 操作命令](app_tool.py) · [Broker / 代理](app_broker.py) · [Runtime / 运行环境](app_runtime.py) · [Full USB probe / Full USB 探针](../standalone/core_vm.py)

Use these instructions from the PAOS repository root under an ordinary Linux account. The host command measures the host. A separate QEMU boot measures the guest. Both return one reading in MiB. The numbers can differ.

在 PAOS 仓库根目录用 Linux 普通账户操作。宿主命令测量宿主内存，独立的 QEMU 启动测量来宾内存。每次返回一项以 MiB 为单位的读数，两者可能不同。

## 1. Review one declaration / 审核一份声明

Place the separately reviewed PAOS-Meter checkout beside PAOS. Choose one sample. Both original files are ASCII JSON with **no trailing newline**. Use the files directly. Adding a newline or reformatting the JSON changes the digest.

将另行审核的 PAOS-Meter 仓库放在 PAOS 同级目录，选择一份样例。两份原始文件都是 ASCII JSON，**末尾没有换行符**。直接使用原文件，追加换行或重新排版都会改变摘要。

| File / 文件 | ID / 应用标识 | View / 读数 | Bytes / 字节 |
|---|---|---|---|
| `../PAOS-Meter/meter.json` | `org.demo.meter` | `available_mib` · Available memory / 可用内存 | 81 |
| `../PAOS-Meter/total.json` | `org.demo.total` | `total_mib` · Total memory / 内存总量 | 77 |

The available-memory example contains exactly `{"api":1,"id":"org.demo.meter","capability":"memory.read","view":"available_mib"}`. The parser accepts at most 1,024 bytes, exactly these four keys, integer API 1, three dot-separated ID segments of 1–16 lowercase English letters each, capability `memory.read` and one of the two views above.

可用内存样例的原文如上。解析器只接受最多 1,024 字节，四个字段各出现一次。`api` 是整数 1，标识由三段各 1–16 个小写英文字母组成，用英文句点分隔。能力固定为 `memory.read`，读数从表中二选一。

Have a trusted reviewer approve the exact bytes and requested view. Set `app_pin` from that independent approval to the 64 lowercase hexadecimal SHA-256 characters. The bundled checksum file and a hash computed from the incoming file alone cannot establish authorization. Use a separately reviewed `review.py` for the following check.

由可信审核者确认原始字节和申请读取的项目，通过独立渠道取得 64 位小写十六进制 SHA-256 摘要并设为 `app_pin`。仅凭随包校验文件或对收到的文件自行计算的摘要无法确定授权。以下核对使用已另行审核的 `review.py`。

~~~bash
set -euo pipefail
umask 077
meter=$(cd ../PAOS-Meter && pwd -P)
app="$meter/meter.json"
python3 -B "$meter/review.py" "$app" --pin "$app_pin"
~~~

## 2. Install, run and remove on Linux / 在 Linux 安装、运行和卸载

Set `cli` to the absolute path of the reviewed Linux `paos` Core executable. Use a private local filesystem supporting `O_TMPFILE`, hard links and directory sync, with `/proc/self/fd` available. Avoid symbolic links. The new 0700 directory holds a single registration.

将 `cli` 设为已审核的 Linux 核心程序 `paos` 的绝对路径。使用支持匿名临时文件、硬链接和目录同步的本机私有文件系统，确保可访问 `/proc/self/fd`。避免符号链接。新建的 0700 目录只登记一个应用。

~~~bash
lab=$(mktemp -d /tmp/paos-core.XXXXXXXX)
registry="$lab/registry"
mkdir -m 700 "$registry"
python3 -B -m distribution.unified.app_tool install "$registry" "$app" --pin "$app_pin"
python3 -B -m distribution.unified.app_tool run "$registry" --pin "$app_pin" --cli "$cli"
python3 -B -m distribution.unified.app_tool remove "$registry" --pin "$app_pin"
~~~

Expect `installed`, then a result such as `{"status":"done","value":480,"view":"available_mib"}`, then `removed`. The number is illustrative. Installation creates `app.json` with mode 0600 and refuses replacement. Run and removal recheck its bytes against the independently supplied pin. The registry holds a lock during execution. Removal deletes only the registered declaration. For total memory, select `total.json`, obtain its own approval and repeat from step 1.

预期依次为 `installed`、上例所示的读数结果和 `removed`。数值 480 仅作示例。安装以 0600 权限创建 `app.json`，拒绝覆盖。运行和卸载均用独立提供的摘要复核文件字节。执行期间登记目录持锁。卸载只删除已登记的声明。若要读取内存总量，改选 `total.json`，单独审核并从第 1 步重新操作。

## 3. Recheck the guest in QEMU / 用 QEMU 复验来宾

Use the [Linux builder](BUILD.md) with QEMU x86-64 and OVMF. Set `image` to the absolute path of a reviewed Unified Full image containing the Core boot path. Set `image_sha` to the independently retained SHA-256 of that **image file**. The bundle manifest and application use different digests. The probe reads the original approved declaration directly, so it can run after host removal.

使用具备 QEMU x86-64 和 OVMF 的 [Linux 构建环境](BUILD.md)。将 `image` 设为含 Core 启动路径的已审统一 Full 镜像绝对路径，`image_sha` 取独立保存的**镜像文件** SHA-256。制品清单和应用各有不同摘要。探针直接读取获批的原始声明，宿主卸载后仍可复验。

~~~bash
evidence="$lab/core-boot"
python3 -B -m distribution.standalone.core_vm --app "$app" --pin "$app_pin" \
  --sha256 "$image_sha" "$image" "$evidence"
~~~

Expect a receipt with the same ID and view, task `app.1` and an integer value from 0 to 65,536 MiB. Total memory must be positive. Inspect `$evidence/core_vm.json` for both digests, the receipt, guest poweroff, positive USB reads and zero USB writes. This boot uses a read-only virtual USB image, no network, SMBIOS serial `PAOS-CORE-220` and two firmware inputs containing the original declaration and its ASCII pin. The probe grants no physical activation.

预期回执中的标识和读数项目与清单一致，任务为 `app.1`，读数为 0 至 65,536 MiB 的整数，内存总量必须大于零。核对 `$evidence/core_vm.json` 中两项摘要、回执、来宾关机、USB 读取量大于零及写入量为零。此次引导使用只读虚拟 USB 镜像，关闭网络，SMBIOS 序列号为 `PAOS-CORE-220`，两项固件输入分别携带原始声明及其 ASCII 摘要。探针不授予实机激活权限。

## Permissions and failures / 权限与失败处理

A trusted worker interprets a declaration in a fresh private Core domain. The host delegates one memory operation under an actor bound to the pin. The declaration cannot supply executable code, paths or arbitrary commands. The digest alone cannot authenticate a publisher or an application. Process limits do not establish a sandbox for untrusted programs.

可信工作进程在新建私有 Core 域内解释声明。宿主将一次内存操作委托给绑定摘要的主体。声明不能提供可执行代码、路径或任意命令。摘要本身无法认证发布者或应用身份。进程资源限制也不能证明对不可信程序具备沙箱隔离。

Stop on any error. Preserve the registry and evidence. A failed sync can leave publication or removal uncertain. An empty report can indicate interruption. Inspect before another authorized attempt and use a fresh evidence directory. These steps describe expected behavior only.

遇到错误即停止，保留登记目录和证据。同步失败可能导致发布或删除结果未决，空报告可能表示中断。先核查，再按授权使用新的证据目录进行后续尝试。本文仅说明操作步骤和预期行为。
