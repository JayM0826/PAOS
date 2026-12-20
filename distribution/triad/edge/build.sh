#!/usr/bin/env bash
# Run as an ordinary Linux user. / 以普通 Linux 用户身份运行。
set -euo pipefail
export LC_ALL=C TZ=UTC
[[ $# == 1 && -d $1 && $EUID != 0 ]] || {
    echo 'usage (non-root): bash distribution/triad/edge/build.sh OUT' >&2
    exit 2
}
umask 022
out=$(realpath -e -- "$1")
cd "$(dirname -- "$0")/../../.."
python3 -B - "$out" <<'PY'
import gzip
import os
from pathlib import Path
import stat
import sys
from tempfile import TemporaryDirectory

from distribution.pc.state_pack import original, regular, require, run, write_newc

out = Path(sys.argv[1])
with TemporaryDirectory(dir=out) as temp:
    init = Path(temp) / "init"
    run("aarch64-linux-gnu-gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
        "-static", "-s", "-fstack-protector-strong", "-D_FORTIFY_SOURCE=2",
        "distribution/triad/edge/init.c", "-o", init)
    data = regular(init, 2 << 20)
    require(data[:6] == b"\x7fELF\x02\x01" and data[18:20] == b"\xb7\0", "expected ARM64")
    require(b"INTERP" not in run("readelf", "-l", init), "dynamic loader not allowed")
    entries = {"dev": (stat.S_IFDIR | 0o755, b""), "init": (stat.S_IFREG | 0o755, data)}
    image = Path(temp) / "edge.cpio.gz"
    with image.open("xb") as raw:
        with gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0) as stream:
            write_newc(stream, entries)
    require(original(regular(image)) == entries, "invalid archive")
    os.link(image, out / image.name)
PY
