# Preview a file inspection / 预览文件检查请求

Copy [paos_resource.py](paos_resource.py) to an empty directory outside PAOS. You need only Python 3.11+ and its standard library. The client prints a proposal for the trusted operator. It has no transport, credentials or authority.

将 [paos_resource.py](paos_resource.py) 复制到仓库外的空目录。只需要 Python 3.11 及以上版本和标准库。客户端只打印供可信操作员核对的建议，不连接服务、不持有凭据、没有授权能力。

## Discover / 发现

In the Full domain console on a fresh test volume, run the two commands below. Save only the single JSON response to the second command as `resources.json` beside the client. Keep the inventory local because it includes filenames.

在全新测试卷的 Full 域控制台依次输入两条命令，只将第二条返回的单行 JSON 保存为客户端旁的 `resources.json`。清单含文件名，请留在本机。

```text
file put note hello
resource list
```

For an offline preview you can instead save this sample as `resources.json`. / 仅做离线预览也可以直接将以下样例保存为 `resources.json`。

```json
{"ok":true,"data":[{"cap":"memory.read","name":"","version":0},{"cap":"file.inspect","name":"note","version":1},{"cap":"file.protect","name":"note","version":1}]}
```

## Preview / 预览

Run in the external directory. / 在仓库外的示例目录运行。

```sh
python3 -I -S -B paos_resource.py alpha note < resources.json
```

```powershell
Get-Content -Raw resources.json | py -3 -I -S -B paos_resource.py alpha note
```

```text
Review only | resource grant alpha file.inspect note 1 1 300
After approval | resource call alpha G
```

## Review and verify / 审核与验证

1. Compare the actor, exact file name and version with the live console. This requests one byte-count inspection within 300 seconds. Enter only the grant command after the separator if you approve. Never pipe the output into a console.
2. Replace `G` with the grant reply's `data.id` after checking `grant list`. Enter the call command in Full. For `hello`, expect `done` and result `5`. Use the call reply's task ID `T` for `task access T` and `task receipt T`.
3. To test revocation, issue a fresh approved grant, run `grant revoke G` **before** the call, then check that `resource call alpha G` is denied. If the outcome is uncertain, inspect state after reboot and never replay the request.

1. 在实时控制台核对代理、完整文件名和版本。示例只请求 300 秒内检查一次字节数。同意后才手动输入分隔符右侧的授权命令，切勿将输出通过管道传给控制台。
2. 用 `grant list` 复核授权，将 `G` 替换为授权回复的 `data.id`，在 Full 手动输入调用命令。`hello` 的预期状态为 `done`，结果为 `5`。用调用回复的任务号 `T` 查看 `task access T` 和 `task receipt T`。
3. 验证撤销时，另行审核并签发新授权，**调用前**先执行 `grant revoke G`，再验证 `resource call alpha G` 被拒绝。若结果未决，重启后核查状态，切勿重放请求。
