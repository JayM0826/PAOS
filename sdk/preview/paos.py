"""PAOS developer preview toolkit / PAOS 开发者预览工具。"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile


SDK = Path(__file__).resolve().parent
# Standalone SDK and guest share this PAOS2 contract. / SDK 与来宾使用同一包契约。
CAPABILITIES = ("documents.read", "resources.read", "files.read", "process.read",
                "network.read", "devices.read", "events.read")
MAGIC = b"PAOS2\n"
WASM = b"\x00asm\x01\0\0\0"
MAX_WASM = 8 << 20
DEFAULT_QUOTA = 64 << 20
TARGET = "wasm32-unknown-unknown"


def require(valid, reason):
    if not valid:
        raise ValueError(reason)


def regular(path):
    mode = path.lstat()
    require(stat.S_ISREG(mode.st_mode), f"not a regular file: {path}")
    return mode.st_size


def _unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate manifest key")
    return obj


def validate(data, packaged=False):
    keys = {"id", "version", "cap", "tool"}
    if packaged:
        keys.update(("wasm", "asset"))
    require(type(data) is dict and set(data) == keys, "incorrect manifest keys")
    for key, n in (("id", 3), ("tool", 2)):
        name = data[key]
        require(isinstance(name, str) and len(name.split(".")) == n and
                all(re.fullmatch("[a-z]{1,24}", seg) for seg in name.split(".")),
                f"invalid {key}")
    require(type(data["version"]) is int and 1 <= data["version"] < 2**63, "invalid version")
    require(data["cap"] in CAPABILITIES, "invalid capability")
    if packaged:
        require(type(data["wasm"]) is int and len(WASM) <= data["wasm"] <= MAX_WASM,
                "invalid module length")
        require(type(data["asset"]) is int and 0 <= data["asset"] < 2**63,
                "invalid asset length")
    return data


def header(info):
    return json.dumps(info, separators=(",", ":")).encode("ascii") + b"\n"


def inspect(path):
    """Inspect framing only. / 仅读取封装及摘要。"""
    size = regular(path)
    digest = hashlib.sha256()
    with path.open("rb") as src:
        require(src.read(len(MAGIC)) == MAGIC, "wrong package magic")
        line = src.readline(1025)
        require(len(line) <= 1024 and line.endswith(b"\n"), "invalid header size")
        info = validate(json.loads(line.decode("ascii"), object_pairs_hook=_unique), True)
        require(header(info) == line, "non-canonical manifest")
        require(size == len(MAGIC) + len(line) + info["wasm"] + info["asset"],
                "incorrect package size")
        require(src.read(len(WASM)) == WASM, "wrong module header")
        digest.update(MAGIC + line + WASM)
        while block := src.read(1 << 20):
            digest.update(block)
        require(src.tell() == size, "package changed during inspection")
    return dict(info, sha256=digest.hexdigest(), size=size)


def package(folder, module, output, quota):
    manifest = folder / "manifest.json"
    require(regular(manifest) <= 4096, "manifest exceeds 4096 bytes")
    data = validate(json.loads(manifest.read_text(encoding="utf-8"), object_pairs_hook=_unique))
    asset = folder / "asset.bin"
    size = regular(asset) if asset.exists() or asset.is_symlink() else 0
    info = validate(dict(data, wasm=regular(module), asset=size), True)
    prefix = MAGIC + header(info)
    require(len(prefix) + info["wasm"] + size <= quota, "package exceeds configured quota")
    with module.open("rb") as wasm:
        require(wasm.read(len(WASM)) == WASM, "wrong module header")
    # Never overwrite an existing package, even when a source changes mid-build.
    # 只创建新文件。读取中途变化时清除本次未完成的包。
    dest = output.open("xb")
    try:
        with dest:
            dest.write(prefix)
            for path, count in ((module, info["wasm"]), (asset, size)):
                if count:
                    with path.open("rb") as src:
                        while count:
                            block = src.read(min(1 << 20, count))
                            require(block, "truncated input")
                            dest.write(block)
                            count -= len(block)
                        require(not src.read(1), "input grew during build")
        return inspect(output)
    except BaseException:
        output.unlink(missing_ok=True)
        raise


def build(args):
    folder = args.folder.resolve(strict=True)
    regular(folder / "main.rs")
    flags = ["rustc", "--edition=2021", "--target", TARGET, "-C", "opt-level=s",
             "-C", "panic=abort", "-C", "strip=symbols"]
    if args.sysroot:
        flags += ["--sysroot", str(args.sysroot.resolve(strict=True))]
    if args.linker:
        flags += ["-C", f"linker={args.linker.resolve(strict=True)}"]
    with tempfile.TemporaryDirectory() as name:
        lib = Path(name) / "libpaos.rlib"
        wasm = Path(name) / "app.wasm"
        subprocess.run(flags + ["--crate-type=rlib", "--crate-name=paos", SDK / "paos.rs",
                                "-o", lib], check=True)
        subprocess.run(flags + ["--crate-type=cdylib", "--crate-name=preview_app",
                                folder / "main.rs", "--extern", f"paos={lib}", "-o", wasm],
                       check=True)
        return package(folder, wasm, args.output, args.quota)


def new(folder, app_id):
    manifest = validate(dict(id=app_id, version=1, cap="resources.read", tool="system.snapshot"))
    folder.mkdir()
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (folder / "main.rs").write_text(
        'fn app(input: &paos::Input) -> String {\n'
        '    let r = input.resources.expect("resources.read");\n'
        '    format!("{} CPUs, {} MiB free memory, {} MiB free disk", r.cpu, r.mem, r.disk)\n'
        '}\n\npaos::export!(app);\n', encoding="utf-8")
    return manifest


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("console", "desktop", "wire"):
        # Resolve live.py from this SDK, even under python -I.
        # 兼容 python -I，从 SDK 本身加载来宾控制台。
        sys.path.insert(0, str(SDK))
        import live
        return live.main(argv)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(required=True)
    create = commands.add_parser("new")
    create.add_argument("folder", type=Path)
    create.add_argument("--id", default="org.example.snapshot")
    create.set_defaults(action=lambda args: new(args.folder, args.id))
    compile_app = commands.add_parser("build", allow_abbrev=False)
    compile_app.add_argument("folder", type=Path)
    compile_app.add_argument("output", type=Path)
    compile_app.add_argument("--quota", type=int, default=DEFAULT_QUOTA, help="package bytes")
    compile_app.add_argument("--sysroot", type=Path)
    compile_app.add_argument("--linker", type=Path)
    compile_app.set_defaults(action=build)
    review = commands.add_parser("inspect")
    review.add_argument("package", type=Path)
    review.set_defaults(action=lambda args: inspect(args.package))
    commands.add_parser("console", help="console BUNDLE_DIR SESSION_DIR")
    args = parser.parse_args(argv)
    print(json.dumps(args.action(args), sort_keys=True))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError, RecursionError) as exc:
        sys.exit(f"PAOS SDK: {exc}")
