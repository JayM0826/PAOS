"""Offline Triad recipes and byte-for-byte local checks. / 三规格离线构建与逐字节本地检查。"""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

from distribution.constellation import inventory
from distribution.indicator import link
from distribution.pc import disk
from distribution.pc.disk import require


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = "manifest.json"
LINUX = "linux-6.12.122"
TARGETS = {
    "full": dict(bsp="q35", cpu="x86_64", role="delegator", uart="ttyS0",
                 kernel=LINUX, files=["bzImage", "x86.config", "full.img"]),
    "edge": dict(bsp="virt", cpu="aarch64", role="controller", uart="ttyAMA0",
                 kernel=LINUX, files=["Image", "arm64.config", "edge.cpio.gz"]),
    "micro": dict(bsp="mps2-an385", cpu="cortex-m3", role="simulated-lamp", uart="UART0",
                  kernel="bare-metal", files=["micro.elf"]),
}
LIMITS = {
    "full.img": disk.SECTOR * disk.SECTORS, "bzImage": 64 << 20, "Image": 128 << 20,
    "x86.config": 1 << 20, "arm64.config": 1 << 20, "edge.cpio.gz": 2 << 20,
    "micro.elf": link.MAX_ELF, MANIFEST: 65536,
}
RECIPES = {
    "full": ("triad/full/init.c", "pc/disk.py", "triad/kernel/x86.config"),
    "edge": ("triad/edge/init.c", "constellation/node.h", "pc/state_pack.py",
             "triad/kernel/arm64.config"),
    "micro": ("triad/micro/mps2.c", "triad/micro/runtime.h", "indicator/layout.ld"),
}


def select(profile):
    require(profile in (*TARGETS, "all"), "invalid profile")
    return TARGETS if profile == "all" else {profile: TARGETS[profile]}


def recipes(targets):
    paths = {"triad/build.py", "triad/__main__.py"}
    if "full" in targets or "edge" in targets:
        paths.update(("triad/kernel/build.sh", "triad/kernel/extract.sh",
                      "triad/kernel/common.config"))
    for key in targets:
        paths.add(f"triad/{key}/build.sh")
        paths.update(RECIPES[key])
    return {name: hashlib.sha256((ROOT / "distribution" / name).read_bytes()).hexdigest()
            for name in sorted(paths)}


def _layout(out, profile, checking):
    disk.check_directory(out)
    names = set()
    with os.scandir(out) as entries:
        for entry in entries:
            require(entry.name in LIMITS, "unexpected output")
            info = (out / entry.name).lstat()
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
                    not getattr(info, "st_reparse_tag", 0) and
                    0 < info.st_size <= LIMITS[entry.name], "invalid output")
            names.add(entry.name)
    for candidate in ((*TARGETS, "all") if profile is None else (profile,)):
        expected = {f for spec in select(candidate).values() for f in spec["files"]}
        if names == (expected | {MANIFEST} if checking else expected):
            return candidate
    raise ValueError("incomplete or mixed outputs")


def _inspect(path):
    if path.name == "micro.elf":
        try:
            link.firmware(path)
        except link.Failure as exc:
            raise ValueError("invalid ARM ELF") from exc
    elif path.name == "full.img":
        with path.open("rb") as image:
            disk.verify_gpt(image)
    elif path.name == "edge.cpio.gz":
        entries = inventory.archive(path.read_bytes())
        require(set(entries) == {"dev", "init"} and
                entries["dev"] == (stat.S_IFDIR | 0o755, b""), "unexpected Edge archive")
        mode, data = entries["init"]
        require(mode == stat.S_IFREG | 0o755 and data[:7] == b"\x7fELF\x02\x01\x01"
                and data[18:20] == b"\xb7\0", "expected ARM64 init")
    elif path.suffix == ".config":
        lines = set(path.read_bytes().splitlines())
        arch = path.stem
        banner = f"# Linux/{arch} 6.12.122 Kernel Configuration".encode("ascii")
        flag = b"CONFIG_X86_64=y" if arch == "x86" else b"CONFIG_ARM64=y"
        require(banner in lines and flag in lines, "kernel target mismatch")
        for filename in ("common.config", path.name):
            required = ROOT / "distribution/triad/kernel" / filename
            require(set(required.read_bytes().splitlines()) <= lines, "kernel config drift")
    else:
        with path.open("rb") as image:
            head = image.read(1024)
        if path.name == "bzImage":
            require(len(head) > 566 and head[514:518] == b"HdrS" and head[566] & 1,
                    "expected x86-64 kernel")
        else:
            require(head[56:60] == b"ARM\x64", "expected ARM64 kernel")


def _record(out, profile, *, checking):
    profile = _layout(out, profile, checking)
    targets = select(profile)
    files = {}
    for spec in targets.values():
        for name in spec["files"]:
            path = out / name
            _inspect(path)
            with path.open("rb") as stream:
                files[name] = {"bytes": path.stat().st_size, "sha256": disk.digest(stream).hex()}
    record = dict(schema="paos.triad.local.v1", profile=profile, targets=targets,
                  artifacts=files, recipes=recipes(targets))
    return (json.dumps(record, separators=(",", ":"), sort_keys=True) + "\n").encode("ascii")


def _directory(path):
    out = Path(path).absolute()
    require(".." not in out.parts and not out.drive.startswith("\\\\"), "expected local directory")
    disk.check_directory(out.parent)
    return out


def verify(out, profile=None, expected_sha256=None):
    """Recreate from fixed recipes with writers stopped. / 停写后按固定配方重建清单。"""
    out = _directory(out)
    expected = _record(out, profile, checking=True)
    require((out / MANIFEST).read_bytes() == expected, "manifest mismatch")
    digest = hashlib.sha256(expected).hexdigest()
    require(expected_sha256 is None or expected_sha256 == digest, "unexpected manifest digest")
    return digest


def _run(component, out, env):
    subprocess.run(["bash", f"distribution/triad/{component}/build.sh", out],
                   cwd=ROOT, env=env, check=True, stdout=sys.stderr)


def build(out, profile="all"):
    """Build once. Leave failures without a manifest. / 只构建一次，失败不生成有效清单。"""
    targets = select(profile)
    out = _directory(out)
    before = recipes(targets)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    out.mkdir(mode=0o700)
    if profile != "micro":
        env["PAOS_KERNEL_ARCH"] = {"full": "x86", "edge": "arm64", "all": "all"}[profile]
        with TemporaryDirectory() as scratch:
            env["PAOS_KERNEL_WORK"] = env.get("PAOS_KERNEL_WORK") or scratch
            _run("kernel", out, env)
    with ThreadPoolExecutor(max_workers=len(targets)) as pool:
        jobs = [pool.submit(_run, key, out, env) for key in targets]
        for job in jobs:
            job.result()
    record = _record(out, profile, checking=False)
    require(before == recipes(targets), "recipe changed during build")
    with (out / MANIFEST).open("xb") as stream:
        stream.write(record)
    return hashlib.sha256(record).hexdigest()
