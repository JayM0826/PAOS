#!/usr/bin/env bash
set -euo pipefail
umask 022
export LC_ALL=C

: "${GITHUB_SHA:?Set GITHUB_SHA to the checked-out commit}"
: "${PAOS_ARCH:?Set PAOS_ARCH to x86_64 or aarch64}"
evidence=${1:?Usage: record-host.sh EVIDENCE_DIR}
mkdir -p -- "$evidence"

runner_os=${RUNNER_OS:-$(uname -s)}
runner_arch=${RUNNER_ARCH:-$(uname -m)}
runner_image_os=${ImageOS:-not-reported}
runner_image_version=${ImageVersion:-not-reported}
github_actions=${GITHUB_ACTIONS:-false}
host_os=$(. /etc/os-release; printf '%s' "${PRETTY_NAME:-unknown}")
kernel=$(uname -srmo)
bash_version=$(bash --version | sed -n '1p')
rustc_version=$(rustc --version)
cargo_version=$(cargo --version)
cc_version=$(cc --version | sed -n '1p')
libc_version=$(ldd --version | sed -n '1p')
git_version=$(git --version)
docker_client_version=$(docker --version)
docker_server_version=$(docker version --format '{{.Server.Version}}')
python3_version=$(python3 --version)
jq_version=$(jq --version)
setpriv_version=$(setpriv --version | sed -n '1p')

temporary=$(mktemp "$evidence/.host-provenance.XXXXXX")
trap 'rm -f -- "$temporary"' EXIT
{
    printf 'source_commit=%s\n' "$GITHUB_SHA"
    printf 'target_arch=%s\n' "$PAOS_ARCH"
    printf 'machine_arch=%s\n' "$(uname -m)"
    printf 'runner_os=%s\n' "$runner_os"
    printf 'runner_arch=%s\n' "$runner_arch"
    printf 'runner_image_os=%s\n' "$runner_image_os"
    printf 'runner_image_version=%s\n' "$runner_image_version"
    printf 'host_os=%s\n' "$host_os"
    printf 'kernel=%s\n' "$kernel"
    printf 'bash=%s\n' "$bash_version"
    printf 'rustc=%s\n' "$rustc_version"
    printf 'cargo=%s\n' "$cargo_version"
    printf 'cc=%s\n' "$cc_version"
    printf 'libc=%s\n' "$libc_version"
    printf 'git=%s\n' "$git_version"
    printf 'docker_client=%s\n' "$docker_client_version"
    printf 'docker_server=%s\n' "$docker_server_version"
    printf 'python3=%s\n' "$python3_version"
    printf 'jq=%s\n' "$jq_version"
    printf 'setpriv=%s\n' "$setpriv_version"
    printf 'github_actions=%s\n' "$github_actions"
} > "$temporary"
mv -- "$temporary" "$evidence/host-provenance.txt"
trap - EXIT
