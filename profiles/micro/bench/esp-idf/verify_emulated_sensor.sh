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

# BME280 chip ID, little-endian temperature calibration words
# (27504, 26435, -1000), and the 20-bit raw temperature 519888.
# Bosch's temperature compensation equations give 25.08 degrees Celsius.
temperature_fixture="0:0x76,fill=0,reg=0xd0=0x60"
temperature_fixture+=",reg=0x88=0x70,reg=0x89=0x6b,reg=0x8a=0x43,reg=0x8b=0x67"
temperature_fixture+=",reg=0x8c=0x18,reg=0x8d=0xfc,reg=0xfa=0x7e,reg=0xfb=0xed"

output=$(timeout 30s "$emulator" --chip esp32s3 --firmware "$image" \
  --timeout 15s --exit-on "temperature_c=" --i2c-dev "$temperature_fixture" 2>&1) || {
  printf '%s\n' "$output" >&2
  exit 1
}
printf '[calibrated I2C temperature]\n%s\n' "$output"
grep -Eq 'paos_sensor_bench: temperature_c=25\.08[[:space:]]*$' <<<"$output"
