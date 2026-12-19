"""Check local dependency direction. Build only from a reviewed checkout and cache.

After a locked workspace build, run from the trusted checkout with a warm registry:
    python -B tools/verify_core_headless.py --build /absolute/empty-dir
The isolated tree deliberately lacks presentation assets. This proves a build for this host,
not the behavior of inline Rust, registry crates, build scripts or other targets.
离线核验本地依赖方向。仅在可信源码和缓存上运行 --build。隔离构建不携带前端资源，
证据限于当前目标，不判定内联代码、外部库或构建脚本的行为。
"""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib


ROOT = Path(__file__).resolve().parents[1]
# Internal layers in dependency order, not a list of third-party packages.
# 仅约束内部各层的依赖方向，第三方依赖由 Cargo 按锁文件解析。
LAYERS = ("paos-types", "paos-policy", "paos-core", "paos-cli")
DATA = ("spec/contract.json", "pilot/schema.sql", "pilot/seed.sql")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def inputs(root):
    root = root.resolve()
    files = []

    def add(path):
        require(path.is_file() and root in path.parents and path.resolve() == path,
                f"expected regular project input: {path}")
        files.append(path.relative_to(root))
        return path

    def read(path):
        with add(path).open("rb") as stream:
            return tomllib.load(stream)

    workspace = read(root / "Cargo.toml")["workspace"]
    packages = read(root / "Cargo.lock")["package"]
    local = {p["name"]: p for p in packages if "source" not in p}
    require(len(local) == sum("source" not in p for p in packages), "ambiguous local package")
    crates = {}
    for member in workspace["members"]:
        folder = root / member
        data = read(folder / "Cargo.toml")
        name = data["package"]["name"]
        require(name not in crates, f"duplicate member: {name}")
        crates[name] = folder, data
    require(local.keys() == crates.keys() and set(LAYERS) <= local.keys(),
            "local lock and workspace membership differ")

    for name, (folder, manifest) in crates.items():
        version = manifest["package"]["version"]
        if version == {"workspace": True}:
            version = workspace["package"]["version"]
        require(local[name]["version"] == version, f"lock version differs: {name}")
        # Cargo still parses unrelated workspace members. Copy just their target
        # roots for discovery. / Cargo 仍解析其余成员，只保留目标入口供发现。
        src = folder / "src"
        if name not in LAYERS:
            for path in (src / "lib.rs", src / "main.rs"):
                if path.is_file():
                    add(path)
            continue
        require(not (folder / "build.rs").exists() and not manifest["package"].get("build"),
                f"unreviewed local code generation: {name}")
        deps = set()
        for section in [manifest, *manifest.get("target", {}).values()]:
            for group in ("dependencies", "build-dependencies", "dev-dependencies"):
                for alias, spec in section.get(group, {}).items():
                    if not isinstance(spec, dict):
                        continue
                    base = folder
                    if spec.get("workspace"):
                        spec = workspace["dependencies"][alias]
                        base = root
                    if isinstance(spec, dict) and "path" in spec:
                        dep = spec.get("package", alias)
                        require(dep in LAYERS[:LAYERS.index(name)] and
                                (base / spec["path"]).resolve() == crates[dep][0],
                                f"unexpected local dependency: {name} -> {dep}")
                        deps.add(dep)
        locked = {key.split()[0] for key in local[name].get("dependencies", [])}
        require(deps == locked & local.keys(), f"lock edges differ: {name}")
        if name == "paos-cli":
            require("paos-core" in deps, "CLI must use the core")
        for path in src.rglob("*"):
            require(not path.is_symlink(), f"linked source: {path}")
            if not path.is_dir():
                require(path.suffix == ".rs", f"unexpected source asset: {path}")
                add(path)
    for path in ("rust-toolchain.toml", *DATA):
        add(root / path)
    return files


def build(root, output, files):
    require(output.is_absolute() and output.resolve() == output and output.is_dir()
            and not any(output.iterdir()), "--build needs an absolute empty directory")
    with tempfile.TemporaryDirectory(prefix="paos-headless-") as temp:
        tree = Path(temp).resolve()
        target = Path(os.environ.get("CARGO_TARGET_DIR", tree / "target"))
        require(target.is_absolute() and target.resolve() == target and
                not any(target.is_relative_to(p) or p.is_relative_to(target) for p in (root, output)),
                "CARGO_TARGET_DIR must be separate from the checkout and output")
        for path in files:
            dst = tree / path
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / path, dst)
        command = ["cargo", "build", "--frozen", "--no-default-features", "-p", "paos-core",
                   "-p", "paos-cli", "--target-dir", str(target), "--message-format=json-render-diagnostics"]
        result = subprocess.run(command, cwd=tree, check=True, stdout=subprocess.PIPE,
                                env=os.environ | {"RUSTUP_AUTO_INSTALL": "0", "CARGO_NET_OFFLINE": "true"})
        # Bind the selected outputs to the scratch manifests, even with a warm cache.
        # 复用外部缓存时也要求两个本地目标来自本次隔离构建。
        built = {}
        for line in result.stdout.splitlines():
            rec = json.loads(line)
            if rec["reason"] != "compiler-artifact":
                continue
            manifest = Path(rec["manifest_path"])
            if not manifest.is_relative_to(tree):
                continue
            pkg = tomllib.loads(manifest.read_text(encoding="utf-8"))["package"]["name"]
            require(pkg in LAYERS and not rec["fresh"], f"unexpected cached or local target: {pkg}")
            if pkg == "paos-cli":
                require(not rec["features"] and rec["target"]["name"] == "paos"
                        and rec["executable"], "unexpected CLI features or target")
            built[pkg] = rec
        require("paos-core" in built and "paos-cli" in built, "missing isolated core or CLI")
        exe = Path(built["paos-cli"]["executable"])
        require(exe.resolve() == exe and exe.is_relative_to(target), "unexpected Cargo output")
        shutil.copy(exe, output / exe.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path)
    args = parser.parse_args()
    selected = inputs(ROOT)
    print("PASS local manifest and lock direction", flush=True)
    if args.build:
        build(ROOT, args.build, selected)
        print("PASS isolated core and CLI build without application assets")
