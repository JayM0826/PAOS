#!/usr/bin/env bash
# From a reviewed checkout on the Debian 13 Full builder. No fetch or mounts.
# 在已审核的 Debian 13 Full 构建环境执行，不下载、不挂载。
set -euo pipefail
umask 077
[[ $EUID != 0 && $# == 1 && $1 == /* && ! -e $1 && ! -L $1 ]] || exit 2
cd "$(dirname "$0")/../.."
mkdir -m 0700 -- "$1"
dest=$(realpath "$1")
mkdir "$dest"/{full,packages,bundle}
export CARGO_NET_OFFLINE=true
: "${CARGO_TARGET_DIR:=$dest/target}"
[[ $CARGO_TARGET_DIR == /* ]] || exit 2
export CARGO_TARGET_DIR
cargo build --workspace --locked --release
CARGO_HOME=${PAOS_RUNNER_CARGO_HOME:-${CARGO_HOME:-$HOME/.cargo}} \
  cargo build --manifest-path runtime/paos-runner/Cargo.toml --release --locked
flags=()
if [[ -n ${PAOS_WASM_SYSROOT:-} ]]; then
    flags+=(--sysroot "$PAOS_WASM_SYSROOT" --linker "${PAOS_WASM_LINKER:?missing rust-lld}")
fi
for app in inspector monitor; do
    python3 -IB sdk/preview/paos.py build "examples/developer420/$app" "$dest/packages/$app.paos" "${flags[@]}"
done
bash examples/developer430/build.sh "$PWD/sdk/preview" "$dest/probes"
bash distribution/pc/build.sh "$dest/full" "$CARGO_TARGET_DIR/release/paos" \
    --developer "$CARGO_TARGET_DIR/release/paos-runner" "$dest/packages/monitor.paos" "$dest/probes/process.paos"
bash distribution/preview/bundle.sh "$dest/bundle" "$dest/full/paos-live-x86_64.img" "$dest/packages" "$dest/probes"
