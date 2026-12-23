# 144 · Private Linux user files / Linux 私有用户文件

[Host CLI / 宿主命令行](userfs.py) · [Tests / 测试](test_userfs.py) · [Application bridge / 应用接口](package_app.py)

Use an ordinary Linux account and a fresh, disposable local directory. Files are real plaintext files in this directory and survive CLI exit. This host exercise is separate from the Full guest's F8 document store and USB RAM session. Use synthetic inputs. Keep the directory outside repositories, builds, live state and shared or removable storage.

使用 Linux 普通账户，在全新、可丢弃的本地目录内操作。文件以明文实际保存在该目录，退出命令后仍保留。宿主演练与 Full 来宾的 F8 文档存储、USB 内存会话分开。仅用合成输入，避开代码库、构建目录、运行中的状态卷、共享存储及可移动介质。

## Try it / 操作示例

Run from the checkout in Bash. Keep the same root for the entire sequence. Only `init` creates it. Expect `["copy.txt", "draft.txt"]` in the folder, then `PAOS demo` from the copy. The last command lists the remaining folder as `["docs/"]`.

从代码库根目录用 Bash 执行。全程使用同一个根路径，仅由 `init` 创建。目录中应列出两份文件，读取副本得到 `PAOS demo`。末条命令列出剩余目录 `["docs/"]`。

```bash
set -euo pipefail
umask 077
lab=$(mktemp -d /tmp/paos-userfs.XXXXXXXX)
root="$lab/user"
fs=(python3 -B -m distribution.unified.userfs "$root")
"${fs[@]}" init
"${fs[@]}" mkdir docs
printf 'PAOS demo\n' | "${fs[@]}" write docs/draft.txt
"${fs[@]}" copy docs/draft.txt copy.txt
"${fs[@]}" rename copy.txt docs/copy.txt
"${fs[@]}" list docs
"${fs[@]}" read docs/copy.txt
"${fs[@]}" remove docs/copy.txt
"${fs[@]}" list
python3 -B -W error -m unittest distribution.unified.test_userfs distribution.unified.test_package_app
```

| Operation / 操作 | Behavior / 行为 |
|---|---|
| `init`, `mkdir PATH` | Create one new directory under an existing parent. / 在已有父目录下新建一级目录。 |
| `list [PATH]` | One level, sorted JSON array, directories have a trailing slash. Omit the path for the root. / 输出当前层排序后的 JSON 数组，目录以斜杠结尾。省略路径表示根目录。 |
| `write PATH`, `read PATH` | Write nonempty stdin through a staged replacement. Empty stdin is refused. Only Python accepts explicit empty bytes. Read sends exact bytes to stdout. Redirect binary or untrusted output to a private file. / 暂存并替换标准输入的字节。拒绝空输入，仅 Python 接口可显式写入空字节串。读取时原样输出到标准输出。二进制或不可信内容应重定向到私有文件。 |
| `copy SRC DEST`, `rename SRC DEST` | Copy one file or move a file or directory. Both require an unused destination. / 复制单个文件，或移动文件及目录。两者均要求目标不存在。 |
| `remove PATH` | Delete one file or empty directory. No recursive deletion. / 仅删除单个文件或空目录，禁止递归删除。 |

Each relative path has 1–8 slash-separated components matching `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}`. The tree admits 128 files and directories combined, 64 KiB per file and 1 MiB total logical file bytes. Replacement accounts for the old size. Allow extra free space for a staged file. Directory metadata, the initialization marker and temporary space are outside the logical quota.

相对路径由 1–8 段组成，斜杠分隔，每段须符合上述表达式。文件与目录合计最多 128 项，每个文件最大 64 KiB，文件逻辑总量最多 1 MiB。覆盖时扣除旧文件大小。暂存文件还需额外空间，目录元数据、初始化标记和暂存空间不计入逻辑配额。

## Host boundary and recovery / 宿主边界与恢复

The trusted host uses `UserFS.create(root)` once, then `UserFS(root).read("docs/draft.txt")` to retrieve bytes. `validate_path` checks syntax only. The host must enforce selection and authorization separately. The package bridge consumes a single selection before reading. Never give untrusted code the filesystem object. A path selects current contents at read time. Do not change them during review.

可信宿主首次调用 `UserFS.create(root)`，之后可用 `UserFS(root).read("docs/draft.txt")` 取得字节。`validate_path` 仅检查语法。宿主须独立确认用户选择并核验授权，应用接口在读取前消费单次选择。不得将文件系统对象交给不可信代码。读取的是当时该路径下的内容，审核期间不得修改。

Require an absolute root under a private 0700 parent owned by the caller, Linux procfs, directory locking, directory sync and `renameat2`. Reserved root names such as `volumes` and `manifest.json` are refused. If the umask strips owner access, creation rejects and removes the new empty directory. The root marker binds the device and inode. Each operation checks the tree under a nonblocking exclusive lock. All directories must be 0700 and files 0600. Reject links, special files, nested mounts and unexpected names. This assumes exclusive local control and cooperating processes. It cannot contain hostile same-user code or protect against host rollback.

根目录须指定绝对路径，其父目录须归当前用户所有且权限为 0700。依赖 Linux procfs、目录锁、目录同步和 `renameat2`。拒绝使用 `volumes`、`manifest.json` 等保留根名称。若权限掩码移除了属主权限，创建失败并撤回本次新建的空目录。根标记绑定设备号与 inode。每次操作均持非阻塞独占锁检查目录树。树内目录权限须为 0700，文件为 0600。拒绝链接、特殊文件、嵌套挂载和非法名称。假定本地独占控制且各进程遵守锁约定，无法防御同账户恶意代码或宿主回滚。

Writes sync and read back the stage before publication, then sync its parent. Failure before replacement preserves the previous bytes. Exit 1 or `UserFSError` can also mean that publication occurred but sync failed. Stop and inspect before further changes. A leftover `.paos-next` blocks access. Preserve the entire directory for offline inspection. Never clear a marker or replay automatically.

写入先同步暂存文件并回读校验，发布后同步父目录。替换之前失败会保留原内容。退出码 1 或 `UserFSError` 也可能表示已发布但同步失败，须暂停变更并核验。若遗留 `.paos-next`，访问会被阻断。保留完整目录供离线检查，禁止自动清除标记或重放。
