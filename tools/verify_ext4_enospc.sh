#!/usr/bin/env bash
set -euo pipefail
ulimit -c 0

repo_root=$(git rev-parse --show-toplevel)
cd "$repo_root"

for command in cargo df fallocate findmnt mkfs.ext4 mountpoint printenv sudo truncate; do
  command -v "$command" >/dev/null 2>&1 || {
    printf 'Required command is missing: %s\n' "$command" >&2
    exit 2
  }
done

work_parent=$(printenv RUNNER_TEMP || true)
if [[ -z "$work_parent" ]]; then work_parent=$(printenv TMPDIR || true); fi
if [[ -z "$work_parent" ]]; then work_parent=/tmp; fi
case "$work_parent" in
  /*) ;;
  *) printf 'Temporary parent must be absolute: %s\n' "$work_parent" >&2; exit 2 ;;
esac
work_dir=$(mktemp -d "$work_parent/paos-ext4-enospc.XXXXXX")
case "$work_dir" in
  "$work_parent"/paos-ext4-enospc.*) ;;
  *) printf 'Unexpected temporary directory: %s\n' "$work_dir" >&2; exit 2 ;;
esac

block_size=${PAOS_EXT4_BLOCK_SIZE:-4096}
case "$block_size" in
  1024|2048|4096) ;;
  *) printf 'Unsupported ext4 block size: %s\n' "$block_size" >&2; exit 2 ;;
esac

mount_profile=${PAOS_EXT4_MOUNT_PROFILE:-default}
case "$mount_profile" in
  default) mount_options=loop ;;
  noatime) mount_options=loop,noatime ;;
  *) printf 'Unsupported ext4 mount profile: %s\n' "$mount_profile" >&2; exit 2 ;;
esac

image="$work_dir/ext4.img"
mount_dir="$work_dir/mount"
mkdir "$mount_dir"

cleanup() {
  if mountpoint -q "$mount_dir"; then
    sudo umount "$mount_dir"
  fi
  rm -rf -- "$work_dir"
}
trap cleanup EXIT

truncate -s 128M "$image"
mkfs.ext4 -q -F -b "$block_size" "$image"
sudo mount -t ext4 -o "$mount_options" "$image" "$mount_dir"
sudo chown "$(id -u):$(id -g)" "$mount_dir"
chmod 0700 "$mount_dir"
printf 'PAOS disposable ext4 fixture v1\n' > "$mount_dir/.paos-ext4-enospc-fixture"
sync -f "$mount_dir/.paos-ext4-enospc-fixture"

mount_type=$(findmnt --noheadings --output FSTYPE --target "$mount_dir" | tr -d '[:space:]')
observed_mount_options=$(findmnt --noheadings --output OPTIONS --target "$mount_dir" | tr -d '[:space:]')
test "$mount_type" = "ext4"
if [[ "$mount_profile" == noatime ]]; then
  case ",$observed_mount_options," in
    *,noatime,*) ;;
    *) printf 'Requested noatime profile is absent from mounted options: %s\n' "$observed_mount_options" >&2; exit 1 ;;
  esac
fi
printf 'Disposable ext4 image mounted at %s with %s-byte blocks (%s; options: %s)\n' \
  "$mount_dir" "$block_size" "$mount_profile" "$observed_mount_options"

# Keep CI artifact names stable. Local runs retain a fresh private report directory.
report_dir=${RUNNER_TEMP:-}
if [[ -z "$report_dir" ]]; then report_dir=$(mktemp -d "$work_parent/paos-ext4-reports.XXXXXX"); fi
trace_artifact_prefix="$report_dir/paos-ext4-allocation-$mount_profile-$block_size"
sudo --preserve-env=PATH,HOME,CARGO_HOME,RUSTUP_HOME \
  python3 tools/trace_ext4_allocations.py \
  --mount "$mount_dir" \
  --mount-profile "$mount_profile" \
  --artifact-prefix "$trace_artifact_prefix" \
  -- env SQLITE_TMPDIR="$mount_dir" PAOS_EXT4_ENOSPC_ROOT="$mount_dir" \
  cargo test --locked --package paos-core --lib \
  capacity_tests::physical_ext4_enospc_rolls_back_invocation \
  -- --ignored --exact --nocapture
