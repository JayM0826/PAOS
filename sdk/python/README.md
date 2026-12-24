# PAOS Python SDK preview / PAOS Python SDK 预览版

## Run outside the checkout / 在仓库外运行

Copy [paos_sdk.py](paos_sdk.py) and [example.py](example.py) to an empty directory. Run the command there with Python 3.11+ and only its standard library. The example uses a synthetic transport. It creates a sample task and demonstrates refusal when the caller asks to run without approval. No system task or credential is involved.

将 [paos_sdk.py](paos_sdk.py) 和 [example.py](example.py) 复制到空目录，在该目录使用 Python 3.11 及以上版本和标准库执行下列命令。示例通过模拟传输创建样例任务，演示未经批准请求执行时的拒绝。全程不调用系统任务，不使用凭据。

~~~console
$ python -E -S -B example.py
task 1
denied
~~~

To run the contract checks, also copy [test_paos_sdk.py](test_paos_sdk.py) and run `python -I -B -m unittest discover -s . -v` there. The suite launches a fresh interpreter with only the two example files in a temporary directory. This tests source portability. Guest installation, third-party isolation and end-to-end Core access need independent evidence.

若要验证契约，再复制 [test_paos_sdk.py](test_paos_sdk.py)，在同一目录运行 `python -I -B -m unittest discover -s . -v`。测试会在临时目录仅放置上述两个示例文件，用新解释器执行，验证源码可移植性。来宾系统安装、第三方应用隔离和 Core 端到端访问仍须独立举证。

## Optional Linux Core integration / 可选 Linux Core 联验

From the checkout root, point `PAOS_CORE_CLI` to an already reviewed local Rust Core executable. Replace the example path below. The test skips explicitly without the variable or outside Linux. An invalid configured Linux path fails the test. The standalone SDK and example need neither this variable nor the repository.

在仓库根目录将 `PAOS_CORE_CLI` 设为已审核的本地 Rust Core 可执行文件绝对路径，请替换示例路径。未配置变量或系统为非 Linux 时，该测试明确跳过。Linux 下配置无效路径会导致测试失败。独立 SDK 与示例均不依赖此变量或仓库。

~~~console
$ PAOS_CORE_CLI=/absolute/path/to/paos python3 -I -B sdk/python/test_core_bridge.py -v
~~~

[The bridge test](test_core_bridge.py) loads a single-file SDK copy from a temporary directory. The trusted harness supplies `Service.agent` as the transport and starts a private Rust Core. The client discovers local capabilities, requests inspection of a synthetic document and cannot approve its own task. The owner grants one execution and revokes a second task. A third task protects the document against overwrites. Reopening the temporary volume checks receipt recovery, write protection, owner-only unlocking and denial of replay and revoked execution. This exercises a local host integration. It does not boot a guest, isolate arbitrary SDK code or contact a model.

[联验测试](test_core_bridge.py)从临时目录载入单文件 SDK 副本。可信测试宿主提供 `Service.agent` 传输并启动独立 Rust Core。客户端查询本地能力，申请检查合成文档，自批请求被拒。所有者批准一次执行，并撤销第二项任务。第三项任务保护文档，防止覆盖。新运行时重新打开同一临时卷，核验回执恢复、写保护和仅所有者可解除保护，并拒绝重复执行及已撤权任务。此项只验证本地宿主集成，未启动来宾系统、隔离任意 SDK 代码或访问模型。

## Run with a scoped grant / 使用限定委托执行任务

The second [Linux test](test_core_bridge.py) uses a fresh domain volume. The trusted host binds a separate transport to each local agent. The owner saves a synthetic file and authorizes `alpha` to inspect that version twice within one hour. Only the owner receives the grant identifier from `grant.issue` and hands the reference to the intended client. In this example the host already has a `Domain` instance named `domain`.

第二项 [Linux 测试](test_core_bridge.py)使用新的域卷。可信宿主为每个本地智能体分别绑定传输函数。所有者保存合成文件，允许 `alpha` 在一小时内检查该版本两次。所有者通过 `grant.issue` 获取授权编号，再把引用交给指定客户端。本例假设宿主已有名为 `domain` 的 `Domain` 实例。

~~~python
from paos_sdk import Client

# Trusted owner only / 仅可信所有者
def data(reply):
    if not reply["ok"]:
        raise RuntimeError(reply["error"])
    return reply["data"]

data(domain.user({"op": "file.put", "name": "note", "text": "hi"}))
grant = data(domain.user({"op": "grant.issue", "actor": "alpha", "cap": "file.inspect",
                          "name": "note", "uses": 2, "seconds": 3600}))["id"]
alpha = Client(lambda req: domain.as_agent("alpha", req))

# Client receives only the bound interface and grant reference.
# 客户端仅接收绑定好的接口和授权编号。
def inspect(client, grant_id):
    task_id = data(client.task_create("file.inspect", "note"))["id"]
    data(client.task_run(task_id, grant=grant_id))
    return data(client.task_receipt(task_id))

receipt = inspect(alpha, grant)
data(domain.user({"op": "grant.revoke", "id": grant}))
~~~

The host owns the service lifecycle. At shutdown, close the domain before releasing Core and storage, including on exceptions. The test uses `contextlib.closing` so worker threads exit even if an assertion fails.

宿主管理服务生命周期。关闭时先结束域服务，再释放 Core 和存储，异常退出也应保持此顺序。测试使用 `contextlib.closing`，确保断言失败时也能结束工作线程。

Use `grant` only with a transport that supports delegation. A grant ID is an integer from 1 to 32, excluding booleans. Omit it or pass `None` to preserve the original request. The SDK never adds an actor, changes a grant or retries without one. A denial cannot be bypassed by sending another agent's ID. The trusted host enforces identity and scope. Python callbacks in a shared process do not isolate untrusted code.

仅在支持委托的传输上使用 `grant`。授权编号须为 1 至 32 的整数，布尔值无效。省略或传入 `None` 时保留原请求格式。SDK 不添加主体字段，不修改授权，也不会在失败后去掉授权编号重试。提交其他智能体的编号不能绕过拒绝。可信宿主负责校验身份和范围。同一进程内的 Python 回调无法隔离不可信代码。

The test checks that `beta` cannot use the grant or read `alpha`'s task and receipt. It reopens the same volume with a fresh Core to check the saved receipt, revocation and remaining use count. This assumes a trusted local clock and volume and does not exercise remote authentication, guest boot or hostile rollback.

测试核验 `beta` 不能使用上述委托，也不能读取 `alpha` 的任务与回执。测试随后启动新的 Core 打开同一卷，核对已保存的回执、撤销状态和剩余次数。联验假定本地时钟及卷可信，不涉及远端认证、来宾启动或恶意回滚。

## Call contract / 调用契约

Import `Client` from `paos_sdk`. Construct `Client(transport)` with a trusted synchronous function that takes one request dictionary and returns one response dictionary. The preview opens no socket. Service discovery uses only the supplied transport. The host must bind the caller's identity, validate every request and enforce permissions even when the SDK is bypassed. Only run trusted code in this process.

从 `paos_sdk` 导入 `Client`，用可信的同步函数构造 `Client(transport)`。函数接收一个请求字典，返回一个响应字典。预览版不开启套接字，仅通过传入的传输函数查询服务。宿主必须绑定调用者身份、校验每条请求并强制执行权限检查，即使调用者绕过 SDK 也一样。进程内仅可运行受信代码。

| Method / 方法 | Exact request / 完整请求 |
| --- | --- |
| `system_status()` | `{"op":"system.status"}` |
| `service_list()` | `{"op":"service.list"}` |
| `file_list()` | `{"op":"file.list"}` |
| `task_list()` | `{"op":"task.list"}` |
| `task_create("file.inspect", "demo")` | `{"op":"task.create","cap":"file.inspect","name":"demo"}` |
| `task_create("file.protect", "demo")` | `{"op":"task.create","cap":"file.protect","name":"demo"}` |
| `task_create("memory.read")` | `{"op":"task.create","cap":"memory.read"}` |
| `task_show(1)` | `{"op":"task.show","id":1}` |
| `task_run(1)` | `{"op":"task.run","id":1}` |
| `task_run(1, grant=2)` | `{"op":"task.run","id":1,"grant":2}` |
| `task_receipt(1)` | `{"op":"task.receipt","id":1}` |

Use a document name matching `[a-z][a-z0-9]{0,11}` and a task ID from 1 to 128 (integer, excluding booleans). Invalid values raise `ValueError` before transport. A successful creation returns the task ID in `data.id`. The host handles approval separately. No SDK method grants authority. Review the task with `task_show` and request execution only under a user approval or a valid delegation. Inspect the receipt separately.

文档名须符合 `[a-z][a-z0-9]{0,11}`，任务编号须为 1 至 128 的整数，布尔值无效。传入非法值时，客户端在调用传输函数前抛出 `ValueError`。创建成功后从 `data.id` 读取任务编号。宿主单独处理批准，SDK 不提供授权方法。通过 `task_show` 核对任务，仅在用户批准或有效委托范围内请求执行，另行查看回执。

A completed `file.protect` task returns integer `1` in `data.result`. The receipt records a past operation, even after the owner unlocks the document. Only the owner's separate interface can list protected names with `{"op":"file.protected"}` or remove protection with `{"op":"file.unprotect","name":"demo"}`. The Agent channel rejects both requests.

`file.protect` 任务完成后在 `data.result` 返回整数 `1`。回执记录历史操作，所有者日后解除保护时仍保留。仅所有者可通过独立接口发送 `{"op":"file.protected"}` 查询受保护名称列表，或发送 `{"op":"file.unprotect","name":"demo"}` 解除保护。Agent 通道拒绝这两项请求。

A valid reply contains exactly `{"ok":true,"data":...}` with JSON data or `{"ok":false,"error":"denied"}` with a nonempty error string. Inspect `ok` before reading data. Malformed replies raise `ProtocolError`. Transport exceptions propagate. There are no automatic retries. If the outcome is unknown, reconcile task history and receipts before deciding what to do next.

有效响应仅含 `{"ok":true,"data":...}` 或 `{"ok":false,"error":"denied"}` 所示字段。前者携带 JSON 数据，后者的错误码为非空字符串。先检查 `ok` 再读数据。响应格式非法时抛出 `ProtocolError`，传输异常原样抛出。客户端不自动重试。若结果未知，先核对任务历史和回执，再决定后续操作。
