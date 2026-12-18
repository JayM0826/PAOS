# Cargo input cache in PAOS CI / PAOS 持续集成的 Cargo 输入缓存

The [Rust pilot](../.github/workflows/ci.yml) and [QEMU boot lab](../.github/workflows/qemu-boot.yml) can reuse public crates.io source archives. Both build and run their checks on each tested revision. A cache hit says nothing about the result of a build, a boot or a CTS check.

[Rust 原型](../.github/workflows/ci.yml)和 [QEMU 启动实验](../.github/workflows/qemu-boot.yml)可以复用 crates.io 的公开源码包。每次仍针对受测提交重新构建并执行检查。缓存命中无法证明构建、启动或 CTS 检查通过。

## Scope / 使用范围

| Event in `JayM0826/PAOS` / 事件 | Restore / 读取 | Save after a verified miss / 未命中且校验通过后保存 |
| --- | --- | --- |
| Push to `main` / 推送至主线 | Yes / 是 | Yes / 是 |
| Push to another branch / 推送至其他分支 | Yes / 是 | No / 否 |
| Same-repository pull request / 同仓库拉取请求 | Yes / 是 | No / 否 |
| Fork pull request, manual dispatch or other event / 来自派生仓库的拉取请求、手动运行或其他事件 | No / 否 | No / 否 |

These rules apply to the [shared action](../.github/actions/paos-input-cache/action.yml) in the native `x86_64` and `aarch64` jobs. The workflow triggers and path filters still decide whether a job runs. Fork pull requests and manual runs skip this action, including its custom fetch and verification steps. Keep credentials, private dependencies, extracted sources, `target/`, binaries, boot images, test results and logs out of the cache.

以上规则适用于两个原生架构 `x86_64`、`aarch64` 对应作业的[共用操作](../.github/actions/paos-input-cache/action.yml)。工作流的触发条件和路径过滤仍决定是否执行作业。来自派生仓库的拉取请求与手动运行会跳过整个共用操作，包括其中的下载与校验步骤。凭据、私有依赖、解压源码、`target/`、二进制文件、启动镜像、测试结果和日志均不得写入缓存。

## Keys and validation / 缓存键和校验

The [validator](../tools/paos_input_cache.py) builds `paos-public-crates-v1-<target>-<main|legacy>-<SHA-256>`. The target is `x86_64-unknown-linux-gnu` or `aarch64-unknown-linux-gnu`. The middle label identifies the lock files in scope, independent of the Git branch.

[校验工具](../tools/paos_input_cache.py)生成 `paos-public-crates-v1-<target>-<main|legacy>-<SHA-256>`。目标为 `x86_64-unknown-linux-gnu` 或 `aarch64-unknown-linux-gnu`。中间的标记表示纳入校验的锁文件范围，与当前 Git 分支无关。

- `main` uses the current [Cargo.lock](../Cargo.lock) for the Rust pilot. Its later migration check builds the pinned historical pilot separately.
- `legacy` includes both that lock file and the pinned `legacy-pilot/Cargo.lock` for the QEMU job.
- The digest covers the validator, the selected lock files and [rust-toolchain.toml](../rust-toolchain.toml). CI also supplies a fingerprint of `rustc -vV`, `cargo -V`, the toolchain file and the shared action. Changes to these inputs select a different key.

- `main` 用于 Rust 原型，读取当前 [Cargo.lock](../Cargo.lock)。之后的迁移检查单独构建已固定版本的历史原型。
- `legacy` 用于 QEMU 作业，读取当前锁文件及固定历史版本的 `legacy-pilot/Cargo.lock`。
- 摘要覆盖校验工具、选定的锁文件和 [rust-toolchain.toml](../rust-toolchain.toml)。CI 还会提供由 `rustc -vV`、`cargo -V`、工具链文件和共用操作生成的指纹。上述输入变化会产生不同的键。

1. Restore the exact key into `$RUNNER_TEMP/paos-cargo-inputs/registry/cache`. Only public `.crate` archives listed in the selected lock files are eligible. An exact hit needs at least one valid archive. The validator checks each SHA-256 and rejects links, unknown files, unsupported sources and digest mismatches. / 按精确键将归档恢复到 `$RUNNER_TEMP/paos-cargo-inputs/registry/cache` 暂存目录。仅允许选定锁文件中列出的公开 `.crate` 源码包。命中时至少要有一个有效归档。工具逐包核验 SHA-256，拒绝链接、未知文件、不支持的来源和摘要不符的文件。
2. On a hit, copy verified archives to `$RUNNER_TEMP/paos-cargo/registry/cache` in a fresh Cargo home and verify the copy. On a miss, require an empty restore with no matched key. A partial restore or fallback key stops the job. / 命中时，将已校验的归档复制到新建的独立 Cargo 目录 `$RUNNER_TEMP/paos-cargo/registry/cache`，再核验副本。未命中时必须没有匹配键，暂存区也没有恢复内容。部分恢复或匹配后备键均会阻止作业继续。
3. For either result, `cargo fetch --locked --target "$TARGET"` retrieves missing inputs. QEMU also fetches the pinned historical dependencies. Verify the resulting archives again. A target may use only a subset of the locked dependencies. / 两种情况均执行 `cargo fetch --locked --target "$TARGET"` 补齐缺失输入。QEMU 还会获取固定的历史依赖。随后再次逐包校验。单个目标可能只需要锁文件中的部分依赖。
4. On a miss, copy the verified archives back to the staging directory and validate them before any eligible save. A failed check stops the job. Investigate rejected inputs before retrying. / 未命中时将校验后的归档复制回暂存目录，复验后才可按上表条件保存。检查失败时停止作业，重试前先排查被拒绝的输入。

## Reproduce and record / 复验与记录

Run the [offline tests](../tools/test_paos_input_cache.py) from the repository root with Python 3.11 or later. They exercise the validator with local fixtures. To establish an actual cache hit, inspect the corresponding GitHub Actions run.

在仓库根目录使用 Python 3.11 或更高版本执行[离线测试](../tools/test_paos_input_cache.py)。测试用本地样例检查校验工具。确认实际命中须查看对应的 GitHub Actions 运行记录。

```sh
python -B -m unittest discover -s tools -p test_paos_input_cache.py
```

Record the commit, run and attempt, job, target and key. Check which job step succeeded, `PAOS_INPUT_CACHE hit` or `PAOS_INPUT_CACHE miss`. The step summary also shows `result`, `target` and `legacy`. If neither marker succeeded, check whether the action was skipped or failed. A successful save alone cannot prove a later hit. Assess any speed change on comparable workloads, keeping queue time separate from job execution.

记录提交、运行编号与尝试次数、作业、目标及缓存键。查看 `PAOS_INPUT_CACHE hit` 与 `PAOS_INPUT_CACHE miss` 中哪一步执行成功。步骤摘要还提供 `result`、`target` 和 `legacy`。若两步均未成功，核对操作是跳过还是失败。单次保存成功无法证明后续命中。评估提速时使用可比任务，并将排队时间与作业执行时间分开。
