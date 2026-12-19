#!/usr/bin/env bash
# Isolated direct-kernel guests. No PC image is read or modified.
# 只构建独立直启访客，不读取或修改 PC 启动盘。
set -euo pipefail
shopt -u nocasematch
umask 022
export LC_ALL=C TZ=UTC
if [[ $# -eq 2 ]]; then
    roles=(edge server desktop)
elif [[ $# -eq 3 && $3 == --headless ]]; then
    roles=(edge server)
elif [[ $# -eq 4 && $3 == --role && ( $4 == edge || $4 == server || $4 == desktop ) ]]; then
    roles=("$4")
else
    echo 'usage: bash distribution/constellation/build.sh ABS_EMPTY_OUT /inputs/paos [--headless | --role edge|server|desktop]' >&2
    exit 2
fi
[[ $EUID -ne 0 && $(uname -sm) == 'Linux x86_64' && $2 == /inputs/paos ]] || {
    echo 'expected nonroot Linux x86_64 builder and literal /inputs/paos argument' >&2
    exit 1
}

python3 -B - "$1" "$2" "${roles[@]}" <<'PY'
import gzip
from pathlib import Path, PurePosixPath
import stat
import sys
import tempfile

# Reuse pure archive and dependency helpers only. Never extend a PC initrd.
# 复用归档和依赖检查函数，每个角色从空目录清单开始。
from distribution.pc.state_pack import (driver_plan, libraries, original, regular,
                                        require, run, write_newc)


SOURCE = Path("distribution/constellation")
DIR = (stat.S_IFDIR | 0o755, b"")


def desktop_drivers(release):
    # AT keyboard and console may be built in. Bochs provides DRM framebuffer
    # support for QEMU standard VGA. / 内核内建的键盘和控制台不重复装载。
    config = Path("/boot/config-" + release).read_text(encoding="utf-8").splitlines()
    drivers = ["bochs"]
    for option, name in (("SERIO_I8042", "i8042"), ("KEYBOARD_ATKBD", "atkbd"),
                         ("FRAMEBUFFER_CONSOLE", "fbcon")):
        if "CONFIG_" + option + "=m" in config:
            drivers.append(name)
        else:
            require("CONFIG_" + option + "=y" in config, "missing " + option)
    plans = [run("modprobe", "--show-depends", "-S", release, "--ignore-install", d).decode("ascii")
             for d in drivers]
    load = []
    for path, name in driver_plan(release, "", plans):
        tool = {".xz": "xz", ".gz": "gzip", ".zst": "zstd"}.get(path.suffix)
        data = run(tool, "-dc", path) if tool else regular(path)
        require(data.startswith(b"\x7fELF"), "invalid kernel module")
        dest = "drivers/" + Path(name).name
        yield dest, data
        load.append("/" + dest + "\n")
    yield "load", "".join(load).encode("ascii")


def archive(role, release, cli, work):
    entries = {name: DIR for name in ("dev", "proc", "sys", "state")}

    def put(name, data, mode):
        for parent in PurePosixPath(name).parents:
            if parent != PurePosixPath("."):
                entries.setdefault(str(parent), DIR)
        require(name not in entries, "duplicate guest file")
        entries[name] = (stat.S_IFREG | mode, data)

    def compile_guest(name):
        output = work / name
        run("gcc", "-std=gnu11", "-static", "-O2", "-Wall", "-Wextra", "-I", work,
            SOURCE / (name + ".c"), "-o", output)
        return regular(output)

    put("init", regular(SOURCE / "init.sh"), 0o700)
    put("busybox", regular(Path("/bin/busybox").resolve(strict=True)), 0o700)
    put("bin/node", compile_guest(role), 0o700)
    if role == "server":
        put("bin/paos", regular(cli), 0o755)
        # Resolve on the builder but preserve the exact guest loader names.
        # 在构建端解析符号链接，保留访客加载器要求的绝对路径。
        for name in libraries(run("ldd", cli).decode("ascii")):
            put(name, regular(Path("/" + name).resolve(strict=True)), 0o755)
    elif role == "desktop":
        run(sys.executable, "-B", "distribution/pc/font.py", work / "font.h")
        put("bin/panel", compile_guest("panel"), 0o755)
        for name, data in desktop_drivers(release):
            put(name, data, 0o600)

    target = work / (role + ".gz")
    with target.open("xb") as f:
        with gzip.GzipFile(fileobj=f, filename="", mode="wb", mtime=0) as zipped:
            write_newc(zipped, entries)
    require(original(regular(target)) == entries, "archive verification failed")
    return target


def main():
    out, roles = Path(sys.argv[1]), sys.argv[3:]
    require(out.is_absolute() and out.resolve() == out and out.is_dir() and not any(out.iterdir()),
            "expected an empty absolute output directory")
    # Only Server needs the CLI mount. / 只有 Server 需要挂载命令行程序。
    cli = None
    if "server" in roles:
        cli = Path(sys.argv[2])
        require(cli.resolve() == cli and cli.is_file() and cli.stat().st_mode & 0o111, "missing CLI")
    for name in roles + (["panel"] if "desktop" in roles else []):
        regular(SOURCE / (name + ".c"))
    kernels = list(Path("/boot").glob("vmlinuz-*-amd64"))
    require(len(kernels) == 1, "expected one amd64 kernel")
    kernel, = kernels
    release = kernel.name.removeprefix("vmlinuz-")
    with tempfile.TemporaryDirectory(dir="/tmp") as temp:
        outputs = {"vmlinuz": kernel}
        for role in roles:
            outputs[role + ".gz"] = archive(role, release, cli, Path(temp))
        for name, source in outputs.items():
            with (out / name).open("xb") as f:
                f.write(regular(source))
    print("Built direct-boot guests:", *roles)


main()
PY
