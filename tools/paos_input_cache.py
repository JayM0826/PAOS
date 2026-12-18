"""Check public Cargo archives for PAOS CI. No downloads, extraction or Git writes.

Only registry/cache is a cache input. Caller supplies a fresh, isolated CARGO_HOME
and verifies the restored files before invoking Cargo, then again before saving.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import stat
import sys
import tomllib


SOURCE = "registry+https://github.com/rust-lang/crates.io-index"
REGISTRY = "index.crates.io-1949cf8c6b5b557f"
TARGETS = ("x86_64-unknown-linux-gnu", "aarch64-unknown-linux-gnu")
_SHA = re.compile(r"[0-9a-f]{64}")
_NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}")
_NUM = r"(?:0|[1-9][0-9]*)"
_PRE = rf"(?:{_NUM}|[0-9]*[a-zA-Z-][a-zA-Z0-9-]*)"
_VERSION = re.compile(rf"{_NUM}\.{_NUM}\.{_NUM}(?:-{_PRE}(?:\.{_PRE})*)?"
                      r"(?:\+[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*)?")


def _require(condition, message):
    if not condition:
        raise RuntimeError(message)


def _linked(info):
    return (stat.S_ISLNK(info.st_mode) or
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _directory(folder: Path, *, cold=False) -> bool:
    _require(folder.is_absolute() and ".." not in folder.parts, "Unsafe directory")
    for path in (*reversed(folder.parents), folder):
        try:
            info = path.lstat()
        except FileNotFoundError:
            if cold:
                return False
            raise
        _require(stat.S_ISDIR(info.st_mode) and not _linked(info), "Expected a plain directory")
    return True


def _read(path: Path, *, archive=False):
    before = path.lstat()
    _require(stat.S_ISREG(before.st_mode) and not _linked(before) and before.st_nlink == 1,
             "Expected a plain file without links")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        _require(os.path.samestat(before, os.fstat(stream.fileno())), "Input changed during open")
        result = hashlib.file_digest(stream, "sha256").hexdigest() if archive else stream.read()
        after = path.lstat()
        _require(os.path.samestat(before, after) and not _linked(after) and after.st_nlink == 1
                 and before.st_size == after.st_size and before.st_mtime_ns == after.st_mtime_ns,
                 "Input changed during verification")
        return result


def _locks(root: Path, legacy: bool):
    """Reject foreign sources and ambiguous archive names, even on a cache miss."""
    names = ["Cargo.lock"]
    if legacy:
        names.append("legacy-pilot/Cargo.lock")
    archives, inputs = {}, {}
    for filename in names:
        path = root / filename
        _directory(path.parent)
        raw = inputs[filename] = _read(path)
        doc = tomllib.loads(raw.decode("utf-8"))
        packages = doc.get("package")
        _require(type(doc.get("version")) is int and doc["version"] in (3, 4)
                 and isinstance(packages, list) and packages, "Unsupported Cargo lockfile")
        seen = set()
        for package in packages:
            _require(isinstance(package, dict), "Invalid Cargo package entry")
            name, version = package.get("name"), package.get("version")
            _require(isinstance(name, str) and _NAME.fullmatch(name)
                     and isinstance(version, str) and _VERSION.fullmatch(version),
                     "Invalid Cargo package name or version")
            if "source" not in package:
                _require("checksum" not in package, "Checksum without a public source")
                continue  # Local workspace packages have no registry archive.
            digest = package.get("checksum")
            _require(package["source"] == SOURCE, "Only the public crates.io registry is supported")
            _require(isinstance(digest, str) and _SHA.fullmatch(digest), "Invalid Cargo checksum")
            archive = f"{name}-{version}.crate"
            _require(archive not in seen and archives.get(archive, digest) == digest,
                     "Duplicate or conflicting Cargo archive")
            seen.add(archive)
            archives[archive] = digest
    _require(archives, "No public archives in selected lockfiles")
    return archives, inputs


def load_locks(root: Path, legacy: bool = False) -> dict[str, str]:
    """Map archive basename to its locked SHA-256 across the selected projects."""
    try:
        return _locks(root.absolute(), legacy)[0]
    except (OSError, ValueError, RecursionError):
        raise RuntimeError("Cannot read selected Cargo lockfiles") from None


def cache_key(root: Path, target: str, legacy: bool = False, toolchain_digest=None) -> str:
    """Bind immutable CI keys to target, lock bytes, helper and compiler identity."""
    _require(target in TARGETS, "Unsupported PAOS target")
    _require(toolchain_digest is None or
             (isinstance(toolchain_digest, str) and _SHA.fullmatch(toolchain_digest)),
             "Invalid toolchain digest")
    root = root.absolute()
    try:
        _, inputs = _locks(root, legacy)
        for name in ("rust-toolchain.toml", "tools/paos_input_cache.py"):
            _directory((root / name).parent)
            inputs[name] = _read(root / name)
    except (OSError, ValueError, RecursionError):
        raise RuntimeError("Cannot read cache key inputs") from None
    material = hashlib.sha256()
    for name, data in inputs.items():
        material.update(name.encode("ascii") + b"\0" + hashlib.sha256(data).digest())
    if toolchain_digest is not None:
        material.update(bytes.fromhex(toolchain_digest))
    mode = "legacy" if legacy else "main"
    return f"paos-public-crates-v1-{target}-{mode}-{material.hexdigest()}"


def verify(cargo_home: Path, expected: dict[str, str], require_inputs: bool = False) -> int:
    """Check every entry. Target-specific fetches need only a subset of Cargo.lock."""
    cache = cargo_home / "registry" / "cache"
    count = 0
    try:
        if _directory(cache, cold=True):
            for registry in cache.iterdir():
                _require(registry.name == REGISTRY, "Unexpected registry cache entry")
                _directory(registry)
                for archive in registry.iterdir():
                    _require(archive.name.endswith(".crate") and archive.name in expected,
                             "Unexpected Cargo archive")
                    _require(_read(archive, archive=True) == expected[archive.name],
                             "Cargo archive checksum mismatch")
                    count += 1
    except OSError:
        raise RuntimeError("Cannot inspect Cargo archive cache") from None
    _require(count or not require_inputs, "No Cargo archives to verify")
    return count


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse normally echoes the offending value into the public CI log.
        raise RuntimeError("Invalid cache arguments") from None


def main():
    parser = _Parser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    key = commands.add_parser("key", allow_abbrev=False)
    key.add_argument("--target", required=True)
    key.add_argument("--toolchain-digest")
    check = commands.add_parser("verify", allow_abbrev=False)
    check.add_argument("--require-inputs", action="store_true")
    for sub in (key, check):
        sub.add_argument("--legacy", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).absolute().parents[1]
    if args.command == "key":
        print(cache_key(root, args.target, args.legacy, args.toolchain_digest))
    else:
        home = os.environ.get("CARGO_HOME")
        _require(home, "An isolated CARGO_HOME is required")
        count = verify(Path(home), load_locks(root, args.legacy), args.require_inputs)
        print(f"Verified {count} public Cargo archives / 已核验 {count} 个公开 Cargo 归档")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        main()
    except RuntimeError as exc:
        sys.exit(f"Cache input rejected / 缓存输入被拒绝 · {exc}")
