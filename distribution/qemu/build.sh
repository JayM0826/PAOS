#!/usr/bin/env bash
# Host entry point. Guest boots require --console or --ci.
set -euo pipefail
umask 022
export LC_ALL=C

fail() { printf 'PAOS build: %s\n' "$*" >&2; exit 1; }
interactive=false
ci=false
if [[ $# == 1 && $1 == --console ]]; then
    interactive=true
elif [[ $# == 2 && $1 == --ci ]]; then
    ci=true
elif [[ $# != 0 ]]; then
    fail 'usage: bash distribution/qemu/build.sh [--console | --ci ARCH]'
fi
[[ $(uname -s) == Linux && $EUID != 0 ]] || fail 'use an ordinary Linux user'
export PAOS_ARCH
PAOS_ARCH=$(uname -m)
case $PAOS_ARCH in
    x86_64) platform=linux/amd64 ;;
    aarch64) platform=linux/arm64 ;;
    *) fail "unsupported host architecture $PAOS_ARCH" ;;
esac
target=$PAOS_ARCH-unknown-linux-gnu
cd -- "$(dirname -- "$0")/../.."
legacy=5afe9c6d8f441269bc3c197099b3279987e5dfaa
if "$ci"; then
    [[ $2 == "$PAOS_ARCH" && ${GITHUB_ACTIONS:-} == true ]] || fail 'expected a matching CI runner'
    [[ ${RUNNER_TEMP:-} == /* ]] || fail 'expected an absolute RUNNER_TEMP'
    temp=$RUNNER_TEMP
else
    temp=${TMPDIR:-/tmp}
fi
[[ $temp == /* && -d $temp && -w $temp && ! $temp =~ [[:cntrl:]] ]] ||
    fail 'expected a writable absolute temporary directory'
temp=$(cd -- "$temp" && pwd -P)
[[ $temp != *[,\"]* && ! $temp =~ [[:cntrl:]] ]] || fail 'unsupported Docker mount path'
for tool in git cargo rustc cc ldd setpriv docker jq python3; do
    command -v "$tool" >/dev/null || fail "missing $tool"
done
source_commit=$(git rev-parse HEAD)
verify_checkout() {
    local changes historical_changes
    local -a paths=(.)
    [[ $(git rev-parse HEAD) == "$source_commit" ]] || fail 'source commit changed during the build'
    if "$ci"; then
        [[ $source_commit == "$GITHUB_SHA" && $(git -C legacy-pilot rev-parse HEAD) == "$legacy" ]] ||
            fail 'unexpected source or historical checkout'
        historical_changes=$(git -C legacy-pilot status --porcelain --untracked-files=normal)
        [[ -z $historical_changes ]] || fail 'modified historical checkout'
        paths+=(':(exclude)legacy-pilot')
    fi
    changes=$(git status --porcelain --untracked-files=normal -- "${paths[@]}")
    [[ -z $changes ]] || fail 'use a clean checkout'
}
verify_checkout
rustc -vV | grep -Fx "host: $target" >/dev/null || fail "expected Rust host $target"
# The packaging phase uses local bind mounts. Check the endpoint before
# contacting the daemon or sending a build context to it.
[[ -z ${BUILDX_BUILDER:-} && -z ${BUILDKIT_HOST:-} ]] ||
    fail 'use the local engine without a builder override'
if [[ -n ${DOCKER_HOST:-} && -z ${DOCKER_CONTEXT:-} ]]; then
    endpoint=$DOCKER_HOST
else
    endpoint=$(docker context inspect --format '{{.Endpoints.docker.Host}}')
fi
[[ $endpoint == unix:///* ]] || fail 'expected a local Docker Unix socket'
[[ $(docker version --format '{{.Server.Os}}/{{.Server.Arch}}') == "$platform" ]] ||
    fail "expected a local Docker engine for $platform"
export GITHUB_SHA=$source_commit
SOURCE_DATE_EPOCH=$(git show -s --format=%ct "$source_commit")
export SOURCE_DATE_EPOCH

if "$ci"; then
    lab=$temp/paos-qemu
    mkdir -m 0700 -- "$lab" || fail 'refusing to reuse a lab directory'
else
    lab=$(mktemp -d -- "$temp/paos-qemu.XXXXXXXX")
fi
printf 'PAOS disposable lab: %s\n' "$lab"
work=$lab/work
mkdir -- "$work"
trap 'rm -rf -- "$work"' EXIT
evidence=$lab/evidence
iso=$lab/images/paos-$PAOS_ARCH.iso
mkdir -- "$evidence" "$lab/images"
fixture=distribution/qemu
python3 -B "$fixture/lab_target.py" "$PAOS_ARCH" "$evidence"
bash "$fixture/record-host.sh" "$evidence"
{
    printf 'Source=%s\n' "$source_commit"
    rustc --version
    cargo --version
    cc --version
    ldd --version
} > "$evidence/build.txt"

printf 'Building and staging two independent locked releases\n'
for stage in staged rebuilt; do
    cargo build --workspace --release --locked --target "$target" --target-dir "$work/$stage-target"
    bash "$fixture/stage.sh" "$work/$stage-target/$target/release" "$work/$stage"
done
printf 'Packaging and checking the QEMU lab ISO\n'
docker build --pull --platform "$platform" --iidfile "$evidence/environment-image.txt" "$fixture"
builder=$(cat "$evidence/environment-image.txt")
[[ $builder =~ ^sha256:[0-9a-f]{64}$ ]] || fail 'missing Docker image ID'
container=(docker run --rm --pull=never --platform "$platform" --user "$(id -u):$(id -g)"
    --network none --cap-drop=ALL --security-opt no-new-privileges --env SOURCE_DATE_EPOCH
    --mount "type=bind,source=$work/staged,target=/staged,readonly"
    --mount "type=bind,source=$evidence,target=/evidence")
"${container[@]}" --mount "type=bind,source=$work/rebuilt,target=/rebuilt,readonly" \
    --mount "type=bind,source=$lab/images,target=/images" "$builder" --build-only
python3 -B "$fixture/verify.py" "$evidence" "$PAOS_ARCH" --build-only --iso "$iso" > "$work/build-image.json"
verify_checkout
mv "$work/build-image.json" "$evidence/build-image.json"
cat "$evidence/build-image.json"
printf 'Verified lab ISO: %s (build only, no guest boot yet)\n' "$iso"

console_args=(--mount "type=bind,source=$lab/images,target=/images,readonly" "$builder" --console)
if "$interactive"; then
    "${container[@]}" -it "${console_args[@]}"
    verify_checkout
fi
if "$ci"; then
    python3 -B "$fixture/console_driver.py" "$PAOS_ARCH" "$evidence" \
        "${container[@]}" -i "${console_args[@]}"
    printf 'Preparing the historical CLI and fault probes for the full boot lab\n'
    cargo build --manifest-path legacy-pilot/Cargo.toml --release --locked --target "$target" \
        --target-dir "$work/legacy-target" --package paos-cli
    bash "$fixture/stage.sh" "$work/legacy-target/$target/release" "$work/legacy" "$legacy"
    probe=$(cargo test --release --locked --target "$target" --target-dir "$work/staged-target" \
        --package paos-core --lib --no-run --message-format=json |
        jq -er 'select(.reason == "compiler-artifact" and .target.name == "paos_core" and .profile.test) | .executable')
    install -D -m 0755 "$probe" "$work/probe/paos-migration-probe"
    account_compiler=(rustc -D warnings --edition=2021 --target "$target" "$fixture/account_probe.rs")
    "${account_compiler[@]}" --test -o "$work/account-tests"
    "$work/account-tests"
    "${account_compiler[@]}" -o "$work/probe/account-probe"
    install -m 0644 "$fixture/accounts.sh" "$work/probe/accounts.sh"
    "${container[@]}" --mount "type=bind,source=$work/legacy,target=/legacy,readonly" \
        --mount "type=bind,source=$work/probe,target=/probe,readonly" \
        --mount "type=bind,source=$lab/images,target=/images,readonly" "$builder" --boot-existing
    python3 -B "$fixture/accounts.py" "$PAOS_ARCH" "$evidence"
    python3 -B "$fixture/verify.py" "$evidence" "$PAOS_ARCH" --database-upgrade --migration-cut \
        --invocation-cut --iso "$iso" | tee "$evidence/result.txt"
    verify_checkout
fi
