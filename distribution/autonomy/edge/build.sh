#!/usr/bin/env bash
# Private session image. Do not publish. / 私有会话镜像，禁止发布。
set -euo pipefail
export LC_ALL=C TZ=UTC
umask 077
[[ $# == 1 && $EUID != 0 && -d $1 && ! -L $1 ]] || {
    echo 'usage (non-root): bash distribution/autonomy/edge/build.sh PRIVATE-DIR' >&2
    exit 2
}
: "${PAOS_SODIUM:?set PAOS_SODIUM to the trusted libsodium prefix}"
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
prefix = Path(os.environ["PAOS_SODIUM"])
directory = out.lstat()
require(directory.st_uid == os.geteuid() and directory.st_mode == stat.S_IFDIR | 0o700,
        "expected private directory")


def provision(name, size):
    path = out / name
    st = path.lstat()
    require(st.st_uid == os.geteuid() and st.st_nlink == 1 and st.st_size == size
            and st.st_mode in {stat.S_IFREG | 0o600, stat.S_IFREG | 0o400},
            "invalid lab input")
    return stat.S_IFREG | 0o400, regular(path, size)


with TemporaryDirectory(dir=out) as temp:
    init = Path(temp) / "init"
    run("aarch64-linux-gnu-gcc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
        "-static", "-s", "-fstack-protector-strong", "-D_FORTIFY_SOURCE=2",
        "-I", prefix / "include", "distribution/autonomy/edge/init.c",
        "distribution/autonomy/journal/journal.c", "distribution/autonomy/trust/trust.c",
        prefix / "lib/aarch64-linux-gnu/libsodium.a", "-o", init)
    data = regular(init, 2 << 20)
    require(data[:6] == b"\x7fELF\x02\x01" and data[18:20] == b"\xb7\0", "expected ARM64")
    require(b"INTERP" not in run("readelf", "-l", init), "dynamic loader not allowed")
    entries = {name: (stat.S_IFDIR | 0o755, b"") for name in ("dev", "proc", "sys")}
    entries.update({"init": (stat.S_IFREG | 0o755, data),
                    "edge.key": provision("edge.key", 129),
                    "journal.key": provision("journal.key", 32)})
    image = Path(temp) / "edge.cpio.gz"
    with image.open("xb") as raw:
        with gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0) as stream:
            write_newc(stream, entries)
    require(original(regular(image)) == entries, "invalid archive")
    os.link(image, out / image.name)
PY
