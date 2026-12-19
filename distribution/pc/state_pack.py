"""Extend a copy of the PC initramfs only for the two-boot state experiment.

All inputs come from the offline, pinned PC builder. No module is loaded here.
仅为独立状态实验附加内存文件系统。构建进程不加载模块，不修改生产镜像。
"""
import filecmp
import gzip
import io
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import sysconfig


HERE = Path(__file__).resolve().parent
LIMIT = 128 << 20
MODULES = ("vfat", "nls_cp437", "nls_ascii")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def regular(path, limit=LIMIT):
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_size <= limit, "invalid lab input")
    return path.read_bytes()


def valid(name):
    require(re.fullmatch(r"[a-zA-Z0-9+_.-]+(?:/[a-zA-Z0-9+_.-]+)*", name)
            and not {".", ".."}.intersection(name.split("/")), "unsafe initramfs path")
    return name


def original(data):
    """Read the exact newc layout from build.sh. Never extract into the host."""
    with gzip.GzipFile(fileobj=io.BytesIO(data), mode="rb") as stream:
        raw = stream.read(LIMIT + 1)
    require(len(raw) <= LIMIT, "oversized initramfs")
    entries, offset = {}, 0
    while True:
        header = raw[offset:offset + 110]
        require(re.fullmatch(rb"070701[0-9a-fA-F]{104}", header), "bad original newc header")
        fields = [int(header[i:i+8], 16) for i in range(6, 110, 8)]
        mode, size, length = fields[1], fields[6], fields[11]
        start = offset + 110
        require(1 < length <= 512 and raw[start+length-1:start+length] == b"\0", "bad newc name")
        name = raw[start:start+length-1].decode("ascii").removeprefix("./")
        body = (start + length + 3) & ~3
        offset = (body + size + 3) & ~3
        require(offset <= len(raw), "truncated original initramfs")
        if name == "TRAILER!!!":
            require(not size and not any(raw[offset:]), "unexpected appended data")
            return entries
        if name != ".":
            valid(name)
        require(name not in entries and (stat.S_ISDIR(mode) or stat.S_ISREG(mode)),
                "unsupported original entry")
        entries[name] = (mode, raw[body:body + size])


def write_newc(stream, entries):
    """Write regular files and directories owned by root, with no link records."""
    size = 0
    for ino, name in enumerate([*sorted(entries), "TRAILER!!!"], 1):
        mode, body = entries.get(name, (0, b""))
        if mode:
            valid(name)
            require(stat.S_ISREG(mode) or (stat.S_ISDIR(mode) and not body), "bad lab entry")
        data = name.encode("ascii") + b"\0"
        fields = (ino, mode, 0, 0, 1, 0, len(body), 0, 0, 0, 0, len(data), 0)
        head = b"070701" + b"".join(b"%08x" % n for n in fields) + data
        size += len(head) + (-len(head) % 4) + len(body) + (-len(body) % 4)
        require(size <= LIMIT and len(data) <= 512, "oversized laboratory overlay")
        stream.write(head + bytes(-len(head) % 4))
        stream.write(body)
        stream.write(bytes(-len(body) % 4))
    stream.write(bytes(-size % 512))


def driver_plan(release, loaded, plans):
    """Normalize module names across compressed files, /lib and merged /usr."""
    seen = {}
    for line in loaded.splitlines():
        match = re.fullmatch(r"/drivers/([A-Za-z0-9_+-]+)\.ko", line)
        require(match, "invalid production driver list")
        seen[match[1].replace("-", "_")] = None
    result = []
    for plan in plans:
        require(plan.strip(), "missing filesystem driver plan")
        for line in plan.splitlines():
            # kmod may append a separator even when the module has no options.
            # 空参数时 kmod 也可能保留分隔空格，真实参数仍须拒绝。
            line = line.rstrip(" \t")
            if re.fullmatch(r"builtin [A-Za-z0-9_-]+", line):
                seen.setdefault(line.split()[1].replace("-", "_"), None)
                continue
            item = re.fullmatch(r"insmod ((?:/usr)?/lib/modules/([^/]+)/kernel/"
                                r"(?:[A-Za-z0-9_+.-]+/)*([A-Za-z0-9_+-]+)\.ko(?:\.(?:gz|xz|zst))?)", line)
            require(item and item[2] == release, "unexpected filesystem driver")
            path, name = item[1], item[3]
            valid(path[1:])
            key = name.replace("-", "_")
            canonical = path.removeprefix("/usr")
            if key in seen:
                require(seen[key] in (None, canonical), "ambiguous filesystem driver")
                continue
            seen[key] = canonical
            result.append((Path(path), "lab-drivers/" + name + ".ko"))
    return result


def run(*args):
    return subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          check=True, timeout=45).stdout


def drivers(release, loaded, put):
    plans = [run("modprobe", "--show-depends", "-S", release, "--ignore-install", name).decode("ascii")
             for name in MODULES]
    load = []
    for path, dest in driver_plan(release, loaded, plans):
        tool = {".xz": "xz", ".gz": "gzip", ".zst": "zstd"}.get(path.suffix)
        data = run(tool, "-dc", path) if tool else regular(path)
        require(data.startswith(b"\x7fELF"), "invalid kernel module")
        put(dest, data, 0o600)
        load.append("/" + dest + "\n")
    put("lab-load", "".join(load).encode("ascii"), 0o600)


def libraries(text):
    """Keep the loader's requested absolute names, including /lib64 aliases."""
    result = set()
    for line in text.splitlines():
        line = line.strip()
        if (not line or line.endswith(":") or line.startswith("linux-vdso.so.")
                or line == "statically linked"):
            continue
        path = re.split(r"\s+=>\s+", line)[-1].split()[0]
        require(re.fullmatch(r"/(?:usr/)?lib(?:64)?/[A-Za-z0-9_.+/-]+", path),
                "unresolved Python dependency")
        result.add(valid(path[1:]))
    require(result, "missing dynamic runtime")
    return sorted(result)


def runtime(put):
    binary = Path("/usr/bin/python3")
    stdlib = Path(sysconfig.get_path("stdlib"))
    require(binary.resolve() == Path(sys.executable).resolve()
            and re.fullmatch(r"/usr/lib/python3\.\d+", str(stdlib)), "unexpected builder Python")
    put("usr/bin/python3", regular(binary.resolve(strict=True)), 0o755)
    # Copy sources and binary extension modules, never bytecode, packages,
    # virtual environments or site overrides. Never follow directory links.
    skip = {"__pycache__", "test", "tests", "site-packages", "dist-packages",
            "idlelib", "tkinter", "turtledemo", "venv", "ensurepip"}
    elf = []
    for base, dirs, names in os.walk(stdlib, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in skip and not d.startswith("config-"))
        for name in sorted(names):
            if (not name.endswith((".py", ".so")) or name.startswith(("_test", "xxlimited"))
                    or name == "sitecustomize.py"):
                continue
            path = Path(base) / name
            real = path.resolve(strict=True)
            require(real.is_relative_to(stdlib), "external Python source link")
            if name.endswith(".so"):
                elf.append(path)
            put(path.as_posix()[1:], regular(real), 0o755 if name.endswith(".so") else 0o644)
    require(any(p.name.startswith("_sqlite3.") for p in elf), "missing SQLite extension")
    # An extension may have no DT_NEEDED entries. Check the interpreter
    # separately so no extension can stand in for its dynamic loader.
    # 扩展允许没有动态依赖，解释器自身仍须提供可解析的装载器。
    names = set(libraries(run("ldd", binary).decode("ascii")))
    names.update(libraries(run("ldd", *elf).decode("ascii")))
    for name in sorted(names):
        real = Path("/" + name).resolve(strict=True)
        require(real.is_relative_to("/usr/lib") or real.is_relative_to("/usr/lib64"),
                "external dynamic dependency")
        put(name, regular(real), 0o755)


def additions(base, release):
    require(all(name in base for name in ("busybox", "load", "dev", "proc", "sys")),
            "unexpected primary initramfs")
    require("lab-data" not in base and stat.S_ISREG(base["load"][0])
            and stat.S_ISREG(base["busybox"][0]), "invalid base components")
    loaded = base["load"][1].decode("ascii")
    require(loaded and all(line[1:] in base for line in loaded.splitlines()), "missing primary driver")
    extra = {"lab-data": (stat.S_IFDIR | 0o700, b"")}

    def put(name, payload, mode):
        valid(name)
        for parent in PurePosixPath(name).parents:
            key = str(parent)
            if key == ".":
                continue
            if key not in base:
                extra.setdefault(key, (stat.S_IFDIR | 0o755, b""))
            require(stat.S_ISDIR((base.get(key) or extra[key])[0]), "directory collision")
        if name in base:
            require(name.startswith(("lib/", "lib64/", "usr/lib/")) and base[name][1] == payload,
                    "refusing to replace a primary file")
            return
        require(name not in extra, "duplicate lab entry")
        extra[name] = (stat.S_IFREG | mode, payload)

    for name in ("lab-init", "lab_guest.py", "receipts.py"):
        put(name, regular(HERE / name, 1 << 20), 0o700 if name == "lab-init" else 0o644)
    drivers(release, loaded, put)
    runtime(put)
    return extra


def extend(source: Path, dest: Path, release: str):
    original_bytes = regular(source)
    extra = additions(original(original_bytes), release)
    with dest.open("xb") as stream:
        stream.write(original_bytes)
        with gzip.GzipFile(filename="", mode="wb", fileobj=stream, mtime=0, compresslevel=4) as archive:
            write_newc(archive, extra)
    return dest


def pack(out: Path, tmp: Path) -> Path:
    """Return a private, disposable initrd. The production file remains untouched."""
    require(sys.platform == "linux" and os.geteuid() != 0 and os.uname().machine == "x86_64",
            "requires the nonroot Linux PC builder")
    require(tmp.resolve() == tmp and out.resolve() == out and tmp.stat().st_uid == os.geteuid()
            and stat.S_IMODE(tmp.stat().st_mode) == 0o700 and not tmp.is_relative_to(out),
            "unsafe laboratory scratch")
    kernels = list(Path("/boot").glob("vmlinuz-*-amd64"))
    boot = out / "esp" / "boot"
    require(boot.resolve() == boot and len(kernels) == 1 and
            filecmp.cmp(kernels[0], boot / "vmlinuz", shallow=False), "kernel mismatch")
    return extend(boot / "initrd.gz", tmp / "lab-initrd.gz",
                  kernels[0].name.removeprefix("vmlinuz-"))
