# Model choice for Full / Full 模型选用工具

The Windows operator runs the HTTPS client in a trusted checkout while a WSL Full VM is running. The guest receives no key or network adapter. Paratera `Qwen3.7-Plus` at `https://llmapi.paratera.com/v1/chat/completions` can receive only the quoted fixed instruction and `How much memory is available?`. No private goals, application metadata, snapshots or reports leave the system. In budgeted mode only a settled, single `memory` label can propose the monitor. Neither the model nor the controller grants authority automatically.

Windows 操作员在可信检出目录内运行 HTTPS 客户端，同时使用 WSL Full 虚拟机。来宾不接收密钥或外联网卡。并行科技上述接口仅接收报价中的固定指令和英文公开样本，不发送私人目标、应用清单、快照或报告。在核价模式下只有已结算的单个 memory 标签能建议选择监控应用，模型和控制器都不会自动授予权限。

## Offline / 离线

Use Python 3.11+ in the checkout. Example rates are synthetic. The first two commands require no VM. The third uses Linux QEMU, an independently verified private bundle and a fresh session path. The response, key reader and operator confirmations are mocked. The rehearsal cannot establish live access.

在源码目录使用 Python 3.11 及以上，示例费率仅供测试。前两条命令无需虚拟机。第三条需要 Linux QEMU、独立核验过的私有包及全新会话路径。模型回复、读密钥和人工确认均使用替身，不能证明线上可用。

~~~sh
python -B -m unittest distribution.inference.test_preview_plan
python -B -m distribution.inference.preview_plan --revision rev1 --input-rate 1000 --output-rate 2000
python3 -B -m distribution.inference.preview_rehearsal "$out/bundle" "$out/rehearsal"
~~~

## Approved interactive check / 获批交互验证

1. On Windows use PowerShell 7, Python and [the WSL launcher](../preview/START.md). Prepare a new session and install only `examples/monitor.paos` and `examples/process.paos` against independently reviewed SHA-256 values. Quit. Keep the same verified bundle. / 使用 PowerShell 7、Python 及 WSL 启动器，在新会话中仅安装已独立审核摘要的上述两个包，退出并保留同一份已核验的启动包。
2. Repeat the quote with verified revision and positive integer micro-USD rates per 1,000 input and output tokens. Check the public messages, destination and ceiling for 256 input and 32 output tokens. Include `--proxy-port PORT --pin CERT_SHA256` in both commands only for an independently verified local CONNECT route. / 使用已核实的版本和每千 token 微美元整数单价重新核算。确认公开消息、目的地以及 256 输入、32 输出 token 的预留上限。仅在已核验本机 CONNECT 路由时，两次命令均添加代理和证书摘要参数。
3. Only after explicit transfer and expense approval, append the following arguments to that verified quote command **once** in an interactive terminal. Use a private absolute ledger path outside the checkout, unique invocation ID and approved total cap in micro-USD. Supply only the absolute path to the current Windows user's desktop key.txt. Never paste or copy the key. / 仅在明确批准外发和费用后，于交互终端将以下参数追加到核准的报价命令，仅执行一次。账本使用仓库外私有绝对路径，调用编号唯一，总预算以微美元计。仅传当前 Windows 用户桌面 key.txt 绝对路径，禁止粘贴或复制密钥。

~~~text
--online --approve-transfer --approve-spend --approve-config DIGEST --calls 1 --cap CAP --invocation ID --ledger ABS_LEDGER --key-file ABS_KEY_PATH --distribution DISTRO --session SESSION --bundle ABS_BUNDLE --monitor-pin MONITOR_SHA256 --process-pin PROCESS_SHA256
~~~

Review the two installed digests. Type each exact command shown before the prompt to grant monitor owner and delegated reads for 300 seconds. The plan command sends the fixed request. Check the proposed tool before typing `next`. The task and local report are displayed, then the VM exits and grants expire. On any cancellation, mismatch or uncertainty, stop and reconcile the ledger and guest history. Never retry automatically. A local spending ceiling cannot enforce provider billing.

核对两个已安装摘要。逐条输入提示符前的完整命令，分别授予监控应用所有者与委托读取权限，有效期 300 秒。plan 命令发送固定请求。确认工具提案后再输入 next。显示任务和本地报告后退出虚拟机，临时权限失效。取消、不匹配或状态未明时停止并核对账本与来宾历史，禁止自动重试。实际计费由服务商控制。

## Optional one-shot public test / 可选的单次公开测试

Default OFF. Without the switch, `python -B -m distribution.inference.preview_public` prints OFF without touching the guest, network or credential. The switch applies only to this invocation. It does not change ordinary pricing checks. It permits an unknown charge with no currency ceiling. One request at most, 32 output tokens maximum. Launching again is a new potentially billable attempt. No billing ledger is settled in this mode. Reconcile any uncertain result with the provider first.

默认关闭。不加开关运行上述命令仅显示关闭状态，不访问来宾、网络或密钥。只影响本次运行，不改变常规核价。金额未知且无金额上限，最多一次请求，输出上限 32 token。再次启动可能再次计费。该模式不结算预算账本，结果不明先向服务商核账。

After step 1 above, verify the approved local CONNECT route and TLS leaf digest. Supply all placeholders locally. The monitor flag preauthorizes owner and AI grants for 300 seconds, the fixed public question, and execution of the pinned monitor only on a validated memory answer. The process probe is an alternative in the catalog and receives no grant. Never copy a credential into a command or guest. Use the existing private key file path only.

完成上述第 1 步后核对获准的本地代理及 TLS 证书摘要，在本机替换占位符。监视器开关预先同意两项 300 秒授权、固定公开问题以及仅在有效 memory 回答下执行已核验的监视器。进程工具不获授权。仅传私有密钥文件路径，不把密钥内容放入命令或来宾。

~~~powershell
python -B -m distribution.inference.preview_public --allow-unpriced-test --approve-transfer --approve-spend --approve-monitor --bundle BUNDLE --distribution DISTRO --session SESSION --process-pin PROCESS_SHA256 --monitor-pin MONITOR_SHA256 --key-file PRIVATE_PATH --proxy-port PORT --pin CERT_SHA256
~~~
