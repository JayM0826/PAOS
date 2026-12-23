# Run a declarative text app / 运行声明式文本应用

[Package runner / 执行器](package_app.py) · [Example / 示例](text_stats.json) · [Private files / 私有文件](userfs.py) · [Tests / 测试](test_package_app.py)

## Preview and approve / 预览与批准

Use an unprivileged Linux account and synthetic text. Run from the repository root. Use a trusted directory for the package and a fresh private local directory for user files. Keep the directories under one operator’s exclusive control. Preview reads only the package. Review its capability, metrics and exact byte digest against an independently approved copy before proceeding.

在 Linux 上使用普通账号和合成文本，从仓库根目录运行。应用包存放在可信目录，用户文件使用全新的本地私有目录。两个目录均由同一操作员独占。预览只读取应用包。继续前，对照独立批准的副本核对权限、统计项和原始字节摘要。

~~~bash
pkg=distribution/unified/text_stats.json
python3 -B -m distribution.unified.package_app preview "$pkg"
~~~

For the reviewed sample, set `pin` to its approved SHA-256 digest. Avoid automatically approving the preview output. Each run requires an explicit user volume and relative path.

复核示例后，将 `pin` 设为获批的 SHA-256 摘要。请勿自动批准预览输出。每次运行须显式指定用户卷和相对路径。

~~~bash
scratch=$(mktemp -d) || exit 1
root="$scratch/volume"
python3 -B -m distribution.unified.userfs "$root" init
python3 -B -m distribution.unified.userfs "$root" mkdir docs
printf 'hello 42' | python3 -B -m distribution.unified.userfs "$root" write docs/demo.txt
python3 -B -m distribution.unified.package_app run "$pkg" --root "$root" --path docs/demo.txt --approve "$pin"
python3 -B -W error -m unittest distribution.unified.test_package_app
~~~

Expect `characters=8`, `words=2`, `lines=1`, `digits=2` and `installed=false`. Only selected counts and manifest metadata are printed. The file stays on the private volume after uninstall. Keep counts private as they can disclose information about short inputs.

预期结果为 8 个字符、2 个词、1 行、2 个数字，且 `installed=false`。仅输出所选统计结果及清单元数据。卸载后文件保留在私有卷内。短文本的统计结果也可能透露信息，须保密。

## Execution limits / 执行边界

The external UTF-8 JSON package is at most 2048 bytes. Version 1 accepts exactly the four fields in the example. The app ID matches `[a-z][a-z0-9-]{0,31}`. The sole capability is `read-selected-text-v1`. Choose one to four distinct metrics from the sample. The trusted interpreter counts Unicode code points, whitespace-separated words, lines using Python splitlines, and Unicode decimal digits. Input is one UTF-8 file of at most 65536 bytes. The package cannot supply a path, program, plug-in, network target or write instruction.

外部 UTF-8 JSON 包最多 2048 字节。第 1 版只接受示例中的四个字段。应用标识符合 `[a-z][a-z0-9-]{0,31}`，唯一权限为 `read-selected-text-v1`。从示例中选一至四个不重复的统计项。可信解释器按 Unicode 码点、空白分隔词、Python splitlines 分行和 Unicode 十进制数字计数。输入限一个不超过 65536 字节的 UTF-8 文件。应用包不能指定路径、程序、插件、网络目标或写入指令。

A trusted single-owner host installs the pinned package in memory. A grant binds the active installation and its UserFS instance to one path at read time. Changing the file at that path changes the input. Grant replacement, revocation and uninstall invalidate old tickets. Reading consumes the ticket even on failure. The CLI uninstalls on exit. This is a separate host exercise outside the F9 built-in catalog. CLI options cannot authenticate the operator. The digest detects changes without proving publisher identity. No arbitrary code, physical devices, provider calls or billing are involved.

可信的单一宿主按摘要在内存中安装应用包。授权绑定当前安装实例、对应的 UserFS 实例和读取时的单一路径。替换该路径下的文件会改变输入。更新授权、撤权和卸载都会使旧票据失效，读取失败也会消耗票据。命令行退出时卸载。此宿主演示独立于 F9 内置应用目录。命令行参数不能认证操作者，摘要可检测变更但不能证明发布者身份。全程不执行任意代码，不操作实机，不调用供应商，不计费。
