#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail

profile=$1
emulator=$2
image=$3

case "$profile" in
  esp-idf)
    failure_end="Returned from app_main()"
    failure_pattern='paos_sensor_bench: sensor_init_failed error=ESP_FAIL'
    success_end="main_stack_min_free_bytes="
    sample_pattern='paos_sensor_bench: temperature_c='
    ;;
  zephyr)
    failure_end="check the driver initialization logs for errors."
    failure_pattern='Error: Device ".*" is not ready;'
    success_end="main_stack_min_free_bytes="
    sample_pattern='^temp: '
    ;;
  *)
    printf 'Unknown bench profile: %s\n' "$profile" >&2
    exit 2
    ;;
esac

check_numeric_contract() {
  local output
  output=$(boot "temperature_contract_vectors=PASS") || {
    printf '%s\n' "$output" >&2
    return 1
  }
  grep -Fq 'temperature_contract_vectors=PASS' <<<"$output"
  if grep -Fq 'temperature_contract_vectors=FAIL' <<<"$output"; then
    printf 'numeric contract vectors failed on %s\n' "$profile" >&2
    return 1
  fi
}

boot() {
  local stop=$1
  shift
  timeout 30s "$emulator" --chip esp32s3 --firmware "$image" \
    --timeout 15s --exit-on "$stop" "$@" 2>&1
}

check_fault() {
  local label=$1
  shift
  local output
  output=$(boot "$failure_end" "$@") || {
    printf '%s\n' "$output" >&2
    return 1
  }
  printf '[%s]\n%s\n' "$label" "$output"
  grep -Fq "$failure_end" <<<"$output"
  grep -Eq "$failure_pattern" <<<"$output"
  test "$(grep -Ec 'paos_micro_temperature status=UNAVAILABLE[[:space:]]*$' <<<"$output")" -eq 1
  if grep -Eq "$sample_pattern|paos_micro_temperature.*centi_celsius=" <<<"$output"; then
    printf '%s produced an unexpected temperature\n' "$label" >&2
    return 1
  fi
}

check_fault "unpopulated I2C address"
check_fault "unsupported chip ID" --i2c-dev 0:0x76,reg=0xd0=0x42
check_numeric_contract

# BME280 chip ID, little-endian temperature calibration words
# (27504, 26435, -1000), and the 20-bit raw temperature 519888.
# Bosch's temperature compensation equations give 25.08 degrees Celsius.
fixture="0:0x76,fill=0,reg=0xd0=0x60"
fixture+=",reg=0x88=0x70,reg=0x89=0x6b,reg=0x8a=0x43,reg=0x8b=0x67"
fixture+=",reg=0x8c=0x18,reg=0x8d=0xfc,reg=0xfa=0x7e,reg=0xfb=0xed"
# The upstream Zephyr sample requires valid pressure compensation to report a reading.
fixture+=",reg=0x8e=0x7d,reg=0x8f=0x8e,reg=0x90=0x43,reg=0x91=0xd6"
fixture+=",reg=0x92=0xd0,reg=0x93=0x0b,reg=0x94=0x27,reg=0x95=0x0b"
fixture+=",reg=0x96=0x8c,reg=0x98=0xf9,reg=0x99=0xff,reg=0x9a=0x8c"
fixture+=",reg=0x9b=0x3c,reg=0x9c=0xf8,reg=0x9d=0xc6,reg=0x9e=0x70,reg=0x9f=0x17"
fixture+=",reg=0xf7=0x65,reg=0xf8=0x5a,reg=0xf9=0xc0"

# The same calibration with raw 300000 yields about -44.36 C, below the
# BME280's operating range. The device responds but must not emit a reading.
invalid_fixture=${fixture/reg=0xfa=0x7e,reg=0xfb=0xed/reg=0xfa=0x49,reg=0xfb=0x3e}
output=$(boot "paos_micro_temperature status=INVALID_READING" --i2c-dev "$invalid_fixture") || {
  printf '%s\n' "$output" >&2
  exit 1
}
printf '[driver sample outside operating range]\n%s\n' "$output"
test "$(grep -Ec 'paos_micro_temperature status=INVALID_READING[[:space:]]*$' <<<"$output")" -eq 1
if grep -Eq "$sample_pattern|paos_micro_temperature.*centi_celsius=" <<<"$output"; then
  printf 'out-of-range fixture produced an unexpected reading\n' >&2
  exit 1
fi

output=$(boot "$success_end" --i2c-dev "$fixture") || {
  printf '%s\n' "$output" >&2
  exit 1
}
printf '[calibrated I2C temperature]\n%s\n' "$output"
test "$(grep -Ec 'paos_micro_temperature status=OK centi_celsius=2508[[:space:]]*$' <<<"$output")" -eq 5
test "$(grep -c 'paos_micro_temperature status=' <<<"$output")" -eq 5
case "$profile" in
  esp-idf)
    test "$(grep -Ec 'paos_sensor_bench: temperature_c=25\.08[[:space:]]*$' <<<"$output")" -eq 5
    awk '/paos_sensor_bench: internal_heap_free_bytes=/ {
           sub(/\r$/, "")
           for (i = 1; i <= NF; i++) {
             split($i, field, "=")
             if (field[2] ~ /^[0-9]+$/) bytes[field[1]] = field[2] + 0
           }
           free = bytes["internal_heap_free_bytes"]
           minimum = bytes["internal_heap_min_free_bytes"]
           largest_block = bytes["internal_heap_largest_free_block_bytes"]
           stack_min = bytes["main_stack_min_free_bytes"]
           if (minimum > 0 && minimum <= free && largest_block > 0 &&
               largest_block <= free && stack_min > 0) valid++
         }
         END { exit (valid != 1) }' <<<"$output"
    ;;
  zephyr)
    awk '/^temp: [0-9]+\.[0-9]+; press:/ {
           if ($2 + 0 >= 25.075 && $2 + 0 < 25.085) samples++
         }
         /^paos_memory: libc_heap_free_bytes=[0-9]+ libc_heap_allocated_bytes=[0-9]+ libc_heap_max_allocated_bytes=[0-9]+ main_stack_min_free_bytes=[0-9]+[[:space:]]*$/ {
           for (i = 2; i <= NF; i++) {
             split($i, field, "=")
             bytes[field[1]] = field[2] + 0
           }
           if (bytes["libc_heap_free_bytes"] > 0 &&
               bytes["libc_heap_max_allocated_bytes"] >= bytes["libc_heap_allocated_bytes"] &&
               bytes["main_stack_min_free_bytes"] > 0) valid++
         }
         END { exit (samples != 5 || valid != 1) }' <<<"$output"
    ;;
esac
