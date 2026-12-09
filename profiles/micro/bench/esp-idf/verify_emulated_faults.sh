#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail

emulator=$1
image=$2

check_fault() {
  local label=$1
  shift
  local output
  output=$(timeout 30s "$emulator" --chip esp32s3 --firmware "$image" \
    --timeout 15s --exit-on "Returned from app_main()" "$@" 2>&1) || {
    printf '%s\n' "$output" >&2
    return 1
  }
  printf '[%s]\n%s\n' "$label" "$output"
  grep -Fq "Returned from app_main()" <<<"$output"
  grep -Eq 'paos_sensor_bench: sensor_init_failed error=ESP_FAIL' <<<"$output"
  if grep -Fq 'temperature_c=' <<<"$output"; then
    printf '%s produced an unexpected temperature\n' "$label" >&2
    return 1
  fi
}

check_fault "unpopulated I2C address"
check_fault "non-BME280 chip ID" --i2c-dev 0:0x76,reg=0xd0=0x58
