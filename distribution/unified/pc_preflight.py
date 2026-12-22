"""Read-only PC bundle preflight. No device, mount or launch interface.
只读预检 PC 制品目录。无设备、挂载或启动入口。
"""
import argparse
from contextlib import contextmanager
import json
import mmap
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import sys

from ..pc import disk
from ..standalone.run import check_mode
from . import build


IMAGE_BYTES = disk.SECTOR * disk.SECTORS
PC = ("full", "edge")
FLAGS = dict(physical_evidence="not_run", activation_allowed=False, boot_test="not_run")
SCHEMA = "paos.unified.pc_preflight.v1"


class Denied(ValueError):
    """Only fixed diagnostics leave this module. / 仅向外返回固定诊断。"""


def _require(ok):
    if not ok:
        raise Denied("PC preflight denied")


def _digest(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value)


def _root(raw):
    value = os.fspath(raw)
    _require(sys.platform == "linux" and os.geteuid() != 0 and type(value) is str
             and value.startswith("/") and not value.startswith("//")
             and "\\" not in value and ":" not in value and len(value) <= 4096
             and all(c.isprintable() for c in value))
    root = Path(value)
    _require(str(root) == value and ".." not in root.parts and len(root.parts) > 1
             and root.parts[1] not in {"dev", "proc", "sys", "run"})
    disk.check_directory(root)
    for folder in (*reversed(root.parents), root):
        info = folder.lstat()
        _require(info.st_uid in (0, os.geteuid()))
        # A sticky /tmp ancestor is fine. The bundle itself must be private.
        # 允许带粘滞位的 /tmp 祖先目录，制品目录本身不可由其他账号写入。
        _require(not info.st_mode & 0o022 or (folder != root and info.st_mode & stat.S_ISVTX))
    return root


def _regular(path, limit):
    info = path.lstat()
    _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= limit
             and not getattr(info, "st_file_attributes", 0) & 0x400)
    if os.name == "posix":
        _require(info.st_uid in (0, os.geteuid()) and not info.st_mode & 0o022)
    return info


@contextmanager
def _open(path, limit):
    before = _regular(path, limit)
    flags = getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with open(path, "rb", opener=lambda p, mode: os.open(p, mode | flags)) as stream:
        _require(os.path.samestat(before, os.fstat(stream.fileno())))
        yield stream
        after = _regular(path, limit)
        _require(os.path.samestat(before, after) and before.st_size == after.st_size
                 and before.st_mtime_ns == after.st_mtime_ns and before.st_ctime_ns == after.st_ctime_ns)


def _read(path, limit):
    with _open(path, limit) as stream:
        data = stream.read(limit + 1)
        _require(0 < len(data) <= limit and len(data) == os.fstat(stream.fileno()).st_size)
        return data


def _selection(manifest, profile):
    _require(type(manifest["profiles"]) is dict)
    roles = set(manifest["profiles"])
    wanted = PC if profile == "all" else (profile,)
    _require(manifest["schema"] == "paos.unified.local.v1" and profile in (*PC, "all")
             and set(wanted) <= roles)
    if roles == set(build.TARGETS):
        return wanted, "all", "all"
    _require(roles <= set(PC))
    return wanted, ("all" if len(roles) == 2 else next(iter(roles))), "x86_64"


def _loader(efi, config, profile):
    # PE32+, AMD64, EFI application. No execution or signature claim.
    # 只核对 PE32+、AMD64 与 EFI 应用类型，不执行也不认定签名。
    _require(efi.startswith(b"MZ") and len(efi) >= 64)
    pe, = struct.unpack_from("<I", efi, 60)
    _require(64 <= pe <= len(efi) - 94 and efi[pe:pe+6] == b"PE\0\0\x64\x86")
    size, = struct.unpack_from("<H", efi, pe + 20)
    opt = pe + 24
    _require(70 <= size <= len(efi)-opt and efi[opt:opt+2] == b"\x0b\x02"
             and efi[opt+68:opt+70] == b"\x0a\x00")
    mode = b"PAOS_UNIFIED" if profile == "full" else b"PAOS_UNIFIED_EDGE"
    _require(config == b"set paos_mode=" + mode + b"\nset gfxpayload=keep\n"
             b"linux /boot/vmlinuz console=tty0 quiet loglevel=0 rdinit=/init panic=0 "
             b"efi=noruntime consoleblank=0 vt.global_cursor_default=0\n"
             b"initrd /boot/initrd.gz\nboot\nhalt\n")
    _require(efi.count(config) == 1 and efi.count(b"set paos_mode=") == 1)


def _mode(data, profile, config):
    if profile == "full":
        check_mode(data, unified=True)
    else:
        _require(all(data.find(tag) < 0 for tag in
                     (b"PAOS_STANDALONE", b"PAOS_LAB", b"PAOS_BENCH_CANDIDATE", b"PAOS_UNIFIED\n")))
    for token in (config, b"set paos_mode="):
        first = data.find(token)
        second = data.find(token, first + 1)
        _require(first >= 0 and second >= 0 and data.find(token, second + 1) < 0)


def _stamp(info):
    # Reading may update atime. Track object identity, permissions, size and changes.
    # 读取可能影响访问时间，仅比对对象身份、权限、大小与修改信息。
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _guard(folder, name):
    disk.check_directory(folder)
    directories = [folder]
    if name in PC:
        esp = folder / "esp"
        disk.inventory(esp)
        directories.extend([esp, *(esp / item for item in disk.DIRS)])
        names = (*build.PC_FILES, "image.sha256")
        if os.path.lexists(folder / "local-packages.txt"):
            names += ("local-packages.txt",)
    else:
        names = (build.ELF,)
    _require(set(os.listdir(folder)) == {item.split("/")[0] for item in names})
    stamps = {}
    for directory in directories:
        info = directory.lstat()
        stamps[directory] = _stamp(info)
        if os.name == "posix":
            _require(info.st_uid in (0, os.geteuid()) and not info.st_mode & 0o022)
    for item in names:
        limit = IMAGE_BYTES if item in (*build.ESP, build.IMAGE) else 2 << 20
        info = _regular(folder / item, build.link.MAX_ELF if item == build.ELF else limit)
        stamps[folder / item] = _stamp(info)
    return stamps


def _inventory(root, profiles):
    disk.check_directory(root)
    _require(set(os.listdir(root)) == {build.MANIFEST, *profiles})
    manifest = root / build.MANIFEST
    stamps = {root: _stamp(root.lstat()), manifest: _stamp(_regular(manifest, 65536))}
    for name in profiles:
        stamps.update(_guard(root / name, name))
    return stamps


def _inspect(folder, profile, artifacts):
    efi = _read(folder / "esp/EFI/BOOT/BOOTX64.EFI", 8 << 20)
    config = _read(folder / "esp/EFI/BOOT/grub.cfg", 4096)
    _loader(efi, config, profile)
    expected = artifacts[f"{profile}/{build.IMAGE}"]
    with _open(folder / build.IMAGE, IMAGE_BYTES) as stream:
        disk.verify_gpt(stream)
        digest = disk.digest(stream).hex()
        _require(expected == {"sha256": digest, "bytes": IMAGE_BYTES})
        with mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
            _mode(data, profile, config)
    return _image(profile, digest)


def _image(profile, digest):
    return dict(profile=profile, bytes=IMAGE_BYTES, sha256=digest, gpt="checked",
                efi="x86_64", role="desktop" if profile == "full" else "edge")


def _verify(root, pin, profile, target):
    # Isolate mtools diagnostics from public output. Invoke only the verify path.
    # 隔离外部工具的诊断信息，固定调用只读复验路径。
    job = subprocess.run([sys.executable, "-EsB", "-m", "distribution.unified.build",
                          "--out", str(root), "--profile", profile, "--target", target,
                          "--verify", pin], cwd=build.ROOT, stdin=subprocess.DEVNULL,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=600,
                         env={"PATH": os.defpath, "LC_ALL": "C", "HOME": "/nonexistent"})
    _require(job.returncode == 0 and job.stdout == (pin + "\n").encode("ascii"))


def preflight(bundle, pin, profile="all"):
    """Check a quiescent, trusted local bundle using a separately retained digest.
    用独立保存的摘要核验已停止写入的可信本地制品目录。
    """
    try:
        _require(_digest(pin))
        root = _root(bundle)
        raw = _read(root / build.MANIFEST, 65536)
        _require(build.sha(raw) == pin)
        manifest = json.loads(raw)
        wanted, selection, target = _selection(manifest, profile)
        before = _inventory(root, manifest["profiles"])
        candidates = [_inspect(root / name, name, manifest["artifacts"])
                      for name in manifest["profiles"] if name in PC]
        _verify(root, pin, selection, target)
        _require(_inventory(root, manifest["profiles"]) == before)
        _require(_read(root / build.MANIFEST, 65536) == raw)
        return dict(schema=SCHEMA, result="verified", manifest_sha256=pin,
                    profiles=sorted(manifest["profiles"]),
                    images=[item for item in candidates if item["profile"] in wanted], **FLAGS)
    except (ValueError, OSError, RuntimeError, KeyError, TypeError, struct.error,
            subprocess.SubprocessError):
        raise Denied("PC preflight denied") from None


def verify_complete(bundle, pin):
    """Return the pin only for a complete lab bundle. Grants no launch authority.
    仅对完整实验制品返回原摘要，不授予启动权限。
    """
    _require(_digest(pin))
    report = preflight(bundle, pin)
    _require(type(report) is dict
             and report.keys() == {"schema", "result", "manifest_sha256", "profiles", "images", *FLAGS}
             and report["schema"] == SCHEMA and report["result"] == "verified"
             and report["manifest_sha256"] == pin and report["profiles"] == ["edge", "full", "micro"]
             and report["boot_test"] == report["physical_evidence"] == "not_run"
             and report["activation_allowed"] is False)
    images = report["images"]
    _require(type(images) is list and len(images) == len(PC))
    remaining = set(PC)
    for item in images:
        _require(type(item) is dict and type(item.get("profile")) is str
                 and item["profile"] in remaining and type(item.get("bytes")) is int
                 and _digest(item.get("sha256")) and item == _image(item["profile"], item["sha256"]))
        remaining.remove(item["profile"])
    _require(images[0]["sha256"] != images[1]["sha256"])
    return pin


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Denied("invalid request")


def main(argv=None):
    parser = _Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("bundle")
    parser.add_argument("pin")
    parser.add_argument("--profile", choices=(*PC, "all"), action="append")
    try:
        args = parser.parse_args(argv)
        profiles = args.profile or ["all"]
        _require(len(profiles) == 1)
        result = preflight(args.bundle, args.pin, profiles[0])
    except Denied:
        print(json.dumps(dict(schema=SCHEMA, result="denied", **FLAGS), sort_keys=True))
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
