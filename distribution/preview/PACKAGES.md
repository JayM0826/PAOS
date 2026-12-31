# Full local application packages / Full 本地应用包

The preview targets an offline, trusted Linux operator and a private QEMU guest. The SDK builds a local package, the operator reviews its exact SHA-256 through a trusted source, and the guest checks it independently. An application ID, digest or tool name cannot authenticate a publisher or grant access. Existing API 1 packages use the earlier console.

预览版供可信操作员在离线 Linux 开发机与私有 QEMU 来宾中使用。SDK 生成本地包，操作员从可信渠道独立核对 SHA-256，来宾再次校验。应用标识、摘要和工具名都不能证明发布者身份或授予权限。API 1 包继续使用原控制台。

## Create a blank volume / 创建空卷

Use an unprivileged Linux account with Python 3.11+ and e2fsprogs. From the repository root run the commands below. The path must be new and the directory private. Do not attach the template itself to the guest. The SDK uses a session copy.

在仓库根目录用普通 Linux 账户、Python 3.11+ 和 e2fsprogs 执行以下命令。使用私有目录中的新路径。SDK 使用会话副本，请勿把模板本身接入来宾。

~~~sh
stage=$(mktemp -d)
python3 -B -m distribution.preview.make_disk "$stage/blank.img"
python3 -B -m distribution.preview.make_disk --verify "$stage/blank.img"
~~~

The tool creates a 256 MiB ext4 file labeled `PAOS420` without mounting it. It checks the filesystem, the root-owned marker `/.paos420` and empty `/apps` (UID/GID 1101, mode 0700) before publication. Only verify fresh, detached templates. Never supply a device or a session in use.

工具创建标签为 `PAOS420` 的 256 MiB ext4 文件，无需挂载。发布前核对文件系统、root 所有的标记文件 `/.paos420` 和空目录 `/apps`（UID/GID 1101，权限 0700）。仅验证新建且未接入的模板，禁止指定设备或运行中的会话。

## Private candidate / 私有候选包

Use the already reviewed preview boot image, Debian OVMF and two packages named `inspector.paos` and `monitor.paos`. Set `image` to the boot image and `examples` to the directory containing those two packages. Use absolute paths. Build five additional read probes with Rust and the wasm32-unknown-unknown target. Create a fresh output directory for each attempt. A failed assembly is incomplete. Check all inputs and the SDK before running guest tests.

准备已审核的预览版启动镜像、Debian OVMF，以及名为 `inspector.paos` 和 `monitor.paos` 的两个包。使用绝对路径，`image` 指向镜像，`examples` 指向这两个应用所在目录。另用 Rust 和 wasm32-unknown-unknown 目标构建五个读取示例。每次组装都使用新的空目录，失败的产物不可用。来宾测试前核对全部输入及 SDK。

~~~sh
stage=$(mktemp -d)
bash examples/developer430/build.sh "$PWD/sdk/preview" "$stage/probes"
rc=$(mktemp -d)
bash distribution/preview/bundle.sh "$rc" "$image" "$examples" "$stage/probes"
(cd "$rc" && sha256sum --strict -c SHA256SUMS)
~~~

The private directory includes the boot image, fresh template, OVMF files, SDK, seven example packages, source and a GNU checksum manifest. The builder compares package declarations with the source manifests. It cannot attest a source-to-binary relationship, runtime behavior or provenance. Keep the directory private pending license and release review.

私有目录包含启动镜像、空卷模板、OVMF 文件、SDK、七个应用包、示例源码及 GNU 校验清单。组装工具核对包声明和源码清单，不能证明源码与二进制对应、运行行为或制品来源。许可及发布审核前请保持私有。

See [START.md](START.md) for a delegated `call probe.process` and a revocation check. The five new scopes address a single file (`files.read`, e.g. `work/note.txt`) or guest snapshots (`process.read`, `network.read`, `devices.read`, `events.read`, all using `-`). The latter disclose counts or session events. No sockets, arbitrary filesystem paths or device controls are exposed.

委托调用 `call probe.process` 与撤权验证见 [START.md](START.md)。新增读取能力包括单文件 `files.read`（例如 `work/note.txt`），以及使用 `-` 授权的来宾快照 `process.read`、`network.read`、`devices.read`、`events.read`。后四项提供数量或会话事件。应用不能直接使用套接字、任意文件系统路径或设备控制接口。

## Storage model / 存储模型

The wire layout is ASCII `PAOS2` and LF, compact ASCII JSON and LF (up to 1,024 bytes including its LF), raw Wasm then one optional binary asset. The six fields are `id`, `version`, `cap`, `tool`, `wasm` and `asset`. The last two give exact byte lengths. The digest covers every byte, including both LFs. No archive extraction or application-supplied path is involved. The preview stores and verifies the optional asset but does not give Wasm filesystem access.

线格式依次为 ASCII `PAOS2` 加 LF、紧凑 ASCII JSON 加 LF（含该 LF 最多 1,024 字节）、Wasm 原始字节和可选的单份二进制资源。六项字段为 `id`、`version`、`cap`、`tool`、`wasm` 和 `asset`，后两项是精确字节数。摘要覆盖含两个 LF 的全部字节。不解压归档，不使用应用指定的路径。预览版保存并校验资源，不给 Wasm 文件系统访问权。

The owner service serializes all operations. The private store streams 64 KiB chunks, accepts Wasm up to 8 MiB and defaults to a 64 MiB total package budget including active versions, rollback versions and the candidate. The registry has a separate 4 MiB bound. Storage overhead and the upload file also require free space. The owner supplies a no-execution validator for the Wasm ABI. SDK inspection alone does not validate executable code.

所有者服务串行处理操作。私有包存储按 64 KiB 分块处理，Wasm 上限为 8 MiB，默认包总配额 64 MiB，含当前版本、回滚版本与待安装版本。索引单独限制为 4 MiB。文件系统开销与上传文件也需可用空间。所有者提供不执行程序的 Wasm ABI 校验器。SDK 检查封装不能替代代码校验。

A higher version replaces the active version and retains one predecessor. A rollback consumes that predecessor. Active tools must be unique. Uninstall removes code, leaving separately managed reports intact. Installing again requires another approved digest. No publisher identity or trusted anti-rollback counter survives replacement of the entire volume.

仅用更高版本更新并保留一个前版，回滚后消耗该前版。活动工具名不得重复。卸载删除应用代码，保留独立管理的报告；重装需重新核对摘要。替换整个卷后不保证发布者身份或可信防回滚计数。

The index switches by atomic rename after syncing the object. Before cleanup the store syncs the visible index. If a write, sync or acknowledgement fails, reopen and inspect the registry before deciding whether to retry. A failure after rename can leave the new version visible. Tests cover injected faults, not physical power loss.

对象同步后以原子更名切换索引，清理前同步可见索引。写入、同步或确认失败后，重新打开并核对注册表再决定是否重试。更名后发生错误时，新版本可能已经可见。故障注入测试不代表实机断电验收。
