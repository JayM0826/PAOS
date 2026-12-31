#!/usr/bin/env bash
# One source, five single-capability packages. / 一份源码，五个单能力包。
set -euo pipefail
umask 077
sdk=${1:?SDK directory}
out=${2:?new output directory}
here=$(cd -- "$(dirname -- "$0")" && pwd)
flags=()
if [[ -n ${PAOS_WASM_SYSROOT:-} ]]; then
    flags+=(--sysroot "$PAOS_WASM_SYSROOT" --linker "${PAOS_WASM_LINKER:?missing rust-lld}")
fi
mkdir -- "$out"
for kind in process network devices events files; do
    mkdir -- "$out/$kind"
    printf "%s" "$kind" > "$out/$kind/kind.txt"
    cp -- "$here/main.rs" "$out/$kind/"
    printf '{"id":"org.example.%s","version":1,"cap":"%s.read","tool":"probe.%s"}\n' \
        "$kind" "$kind" "$kind" > "$out/$kind/manifest.json"
    python3 -IB "$sdk/paos.py" build "$out/$kind" "$out/$kind.paos" "${flags[@]}"
done
