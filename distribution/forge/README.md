# Build and verify PAOS lab images / 构建与核验 PAOS 实验镜像

[Selections / 可选组合](PROFILES.md) · [Record format / 清单格式](RECORD.md) · [CI recipe / CI 构建流程](../pc/ci.sh)

To inspect who can pass data to whom, run `python3 -B -m distribution.forge.policy`. The [offline policy example](POLICY.md) exercises one local decision. Selecting a build never grants access.

运行 `python3 -B -m distribution.forge.policy` 可查看数据允许发往哪些端点。[离线策略示例](POLICY.md)演示一次本地决策，构建选项不会授予操作权限。

Use Bash, Git, GNU coreutils and Python 3.11+ from the root of a trusted checkout. Forge is a local experiment with fixed recipes. It provides no external build SDK. Keep all outputs in files and leave physical devices untouched.

在可信检出目录的根目录使用 Bash、Git、GNU coreutils 和 Python 3.11 以上版本。Forge 按固定配方开展本地实验，不提供对外构建 SDK。产物仅存为文件，不操作实机。

## Choose a build / 选择方案

```bash
python3 -B -m distribution.forge list
python3 -B -m distribution.forge plan --profile edge --target qemu-x86_64 --role collector --ui none
python3 -B -m distribution.forge plan --profile micro --target mps2-an385 --role indicator --ui none --omit diagnostics
```

`required_behaviors` lists obligations. Full requires trusted consent, Edge requires local recovery and Micro requires a firmware boundary. The plan selects prototype components. The headless collector omits the panel and display drivers. The trimmed indicator keeps status handling and removes optional version reporting. Conformance stays `unverified`.

`required_behaviors` 列出规格要求。Full 需要可信确认，Edge 需要本地恢复，Micro 需要固件边界。构建计划只选择原型组件。无屏采集节点不含面板和显示驱动。精简指示器保留状态处理，移除可选版本查询。规格合规性保持 `unverified`。

## Check two CI archives offline / 离线核验两份 CI 归档

From the same successful x86_64 [workflow](../../.github/workflows/ci.yml) attempt, get **paos-constellation** and **pc-live-x86_64**. Check both ZIP digests independently before extraction. Set `PAOS_LAB` and `PAOS_PC` to the respective absolute extraction roots and `PAOS_COMMIT` to the tested 40-character commit from CI. Use the matching checkout and stop all writers.

从同一次成功的 x86_64 工作流尝试获取上述两份归档。先独立核实两个 ZIP 的摘要，再分别解压。将 `PAOS_LAB` 和 `PAOS_PC` 依次设为实验包和 PC 包的解压根目录绝对路径，将 `PAOS_COMMIT` 设为 CI 实测的 40 位提交号。使用对应版本的源码并停止写入。

```bash
set -euo pipefail
test "$(git rev-parse HEAD)" = "${PAOS_COMMIT:?}"
(cd "${PAOS_LAB:?}" && sha256sum --check --strict SHA256SUMS)
(cd "${PAOS_PC:?}" && sha256sum --check --strict SHA256SUMS)
grep -Fx "commit=$PAOS_COMMIT" "$PAOS_PC/source.txt"
grep -Fx 'exit_code=0' "$PAOS_PC/result.txt"
python3 -B -m distribution.forge.bundle "$PAOS_LAB" "$PAOS_PC/paos-live-x86_64.img" --revision "$PAOS_COMMIT"
```

Expect `PASS 6 build records`. The lab archive holds all six records in `plans/`, the shared kernel and three initramfs files in `images/`, and two firmware variants in `indicator/` and `minimal/`. The PC image comes from the separate PC archive. Bundle verification runs no guests. For a single headless check, copy only the collector files and restore the record name.

预期输出 `PASS 6 build records`。实验包的 `plans/` 存放六份清单，`images/` 存放共享内核与三份内存根文件系统，`indicator/` 和 `minimal/` 各存一版固件。PC 镜像取自单独的 PC 包。整包核验不会运行来宾。若只核对无屏采集节点，单独复制所需文件并恢复清单原名。

```bash
one=$(mktemp -d /tmp/paos-collector.XXXXXXXX)
cp "$PAOS_LAB/images/"{vmlinuz,edge.gz} "$one/"
cp "$PAOS_LAB/plans/collector.json" "$one/build.json"
python3 -B -m distribution.forge verify "$one" --revision "$PAOS_COMMIT" \
  --profile edge --target qemu-x86_64 --role collector --ui none
```

## Build one target at a time / 逐目标构建

Use Bash as a regular user on Linux x86_64 with a local Docker engine. Follow the [cache preparation](../constellation/README.md) for the pinned Rust toolchain, locked Cargo dependencies and local `PAOS_PC_BUILDER` image ID from the same [Dockerfile](../pc/Dockerfile). Keep one shell open. The source archive mounts read-only at `/src`.

在 Linux x86_64 上用普通账户、Bash 和本机 Docker 引擎执行。按缓存准备说明备好锁定的 Rust 工具链、Cargo 依赖与同版本 Dockerfile 生成的本地镜像 ID `PAOS_PC_BUILDER`。在同一终端继续。源码归档只读挂载到 `/src`。

```bash
set -euo pipefail
test "$(id -u)" -ne 0
[[ ${PAOS_PC_BUILDER:?} =~ ^sha256:[0-9a-f]{64}$ ]]
rev=$(git rev-parse HEAD)
work=$(mktemp -d /tmp/paos-forge.XXXXXXXX)
mkdir "$work"/{src,inputs,headless,trimmed}
git archive "$rev" | tar -xf - -C "$work/src"
box=(docker run --rm --pull=never --platform linux/amd64 --user "$(id -u):$(id -g)"
     --network none --cap-drop=ALL --security-opt no-new-privileges --workdir /src
     --env "GITHUB_SHA=$rev" --env "SOURCE_DATE_EPOCH=$(git show -s --format=%ct "$rev")"
     --mount "type=bind,source=$work/src,target=/src,readonly")
printf '%s\n' "$work"
```

Prepare the regular CLI for PC and the isolated headless CLI for Server. Skip this block for Desktop on QEMU, Edge and Micro.

为 PC 准备常规命令行程序，为 Server 单独编译无界面版本。只构建 QEMU 桌面、Edge 或 Micro 时可跳过本段。

```bash
(cd "$work/src" && cargo build --workspace --locked --offline --target-dir "$work/full")
(cd "$work/src" && CARGO_TARGET_DIR="$work/rust-lab" python3 -B tools/verify_core_headless.py --build "$work/headless")
strip --strip-debug -o "$work/inputs/paos" "$work/full/debug/paos"
strip --strip-debug -o "$work/trimmed/paos" "$work/headless/paos"
chmod 0555 "$work/inputs/paos" "$work/trimmed/paos"
```

Define the helper, then run the desired rows. Each uses a fresh directory and checks it offline with the same selection. Keep `build.json` alongside its files.

先定义函数，再执行所需行。每次使用新目录并以同一组选项离线复核。保留产物和同目录中的 `build.json`。

```bash
forge_one() {
    local key=$1 dest="$work/$1"
    local -a args=(--profile "$2" --target "$3" --role "$4" --ui "$5" --revision "$rev" "${@:6}")
    local -a mounts=()
    case "$key" in
        pc)     mounts+=(--mount "type=bind,source=$work/inputs,target=/inputs,readonly") ;;
        server) mounts+=(--mount "type=bind,source=$work/trimmed,target=/inputs,readonly") ;;
    esac
    mkdir -m 0700 "$dest"
    "${box[@]}" "${mounts[@]}" --mount "type=bind,source=$dest,target=/selected" \
        "$PAOS_PC_BUILDER" python3 -B -m distribution.forge build /selected "${args[@]}"
    python3 -B -m distribution.forge verify "$dest" "${args[@]}"
}

forge_one collector edge  qemu-x86_64 collector none
forge_one desktop   full  qemu-x86_64 desktop   panel
forge_one server    full  qemu-x86_64 server    none
forge_one pc        full  x86_64-pc   desktop   panel
forge_one indicator micro mps2-an385  indicator none
forge_one minimal   micro mps2-an385  indicator none --omit diagnostics
```

The Linux roles produce `vmlinuz` plus `edge.gz`, `desktop.gz` or `server.gz`. PC produces `paos-live-x86_64.img`. Both Micro builds produce `indicator.elf`. Compare their sizes as CI does. Verifying the smaller build without `--omit diagnostics` must fail. See the [emulator check](../indicator/README.md) for actual `VERSION` replies.

Linux 各角色生成 `vmlinuz` 和对应的 `edge.gz`、`desktop.gz` 或 `server.gz`。PC 生成 `paos-live-x86_64.img`。两种 Micro 配方均生成 `indicator.elf`。按 CI 方法比较大小。核验精简版时漏掉 `--omit diagnostics` 必须失败。实际的 `VERSION` 应答见仿真验证。

```bash
test "$(stat -c %s "$work/minimal/indicator.elf")" -lt "$(stat -c %s "$work/indicator/indicator.elf")"
python3 -B -m distribution.forge verify "$work/minimal" --revision "$rev" \
  --profile micro --target mps2-an385 --role indicator --ui none --omit diagnostics
```
