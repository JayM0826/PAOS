#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail

mkdir -p "$1"
cd "$1"
archive=esp-emu-1.5.0-x86_64-unknown-linux-gnu.tar.gz
curl --fail --silent --show-error --location \
  "https://github.com/espressif/esp-emulator/releases/download/v1.5.0/$archive" -o "$archive"
printf '6913e0dca08023ed0e298499a05ef05518feecfca8c6812ca93ebd9fe5adb9c9  %s\n' "$archive" | sha256sum -c - >&2
tar -xzf "$archive"
emulator=$(find "$PWD" -type f -name esp-emu -print -quit)
test -x "$emulator"
printf '%s\n' "$emulator"
