"""Offline builder cross-check for DP1. / DP1 离线构建来源复核。"""
import argparse
from hashlib import sha256
import lzma
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import tomllib

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from distribution.preview import glyphs

ROOT = Path(__file__).resolve().parents[2]


def match(data, pin):
    if sha256(data).hexdigest() != pin:
        raise ValueError("builder artifact mismatch")


def rust(lock, cache):
    for item in tomllib.loads(lock.read_text())["package"]:
        if "source" not in item:
            continue
        name = item["name"] + "-" + item["version"]
        path, = (cache / "registry/cache").glob("*/" + name + ".crate")
        match(path.read_bytes(), item["checksum"])
        with tarfile.open(path) as archive:
            manifest = tomllib.loads(archive.extractfile(name + "/Cargo.toml").read().decode())
        pkg = manifest["package"]
        if (pkg["name"], pkg["version"]) != (item["name"], item["version"]):
            raise ValueError("unexpected crate metadata")
        yield (item["name"], item["version"], pkg.get("license") or "review-license-file",
               item["checksum"])


def verify(full, kernel):
    # Bind even internally consistent inputs to this RC. / 防止误用另一批的完整清单。
    match((full / "image.sha256").read_bytes(), "3da0bfb5e241cdb247323b3042fa8361c1d12af47856864adff3ce0c57bcf236")
    match((ROOT / "Cargo.lock").read_bytes(), "9675eab77032081f5a318c6e54de65c58bfbb7dfaeb6f38686062df23705cdfa")
    match((ROOT / "runtime/paos-runner/Cargo.lock").read_bytes(),
          "16994c71de11d84cd39ce5aec1cc7a63886fdc3f58f055bf585c75c1bd526804")
    subprocess.run(["sha256sum", "--strict", "--quiet", "-c", "image.sha256"], cwd=full, check=True)
    pins = {name: digest for digest, name in (line.split("  ", 1) for line in
            (full / "components.sha256").read_text().splitlines())}
    drivers = (full / "drivers.txt").read_text().splitlines()
    expected = {name for name in pins if name.startswith("./drivers/")}
    for driver in drivers:
        if not driver.endswith(".ko.xz") or Path(driver).is_absolute() or ".." in Path(driver).parts:
            raise ValueError("invalid module path")
        key = "./drivers/" + Path(driver).stem
        expected.remove(key)
        match(lzma.decompress((kernel / driver).read_bytes()), pins[key])
    if expected or len(drivers) != 19:
        raise ValueError("incomplete DP1 module set")
    with TemporaryDirectory() as tmp:
        glyphs.bake(Path(tmp))
        match((Path(tmp) / "cjk.bin").read_bytes(), pins["./distribution/preview/cjk.bin"])
        efi = full / "esp/EFI/BOOT"
        target = Path(tmp) / "BOOTX64.EFI"
        subprocess.run(["grub-mkimage", "-O", "x86_64-efi", "-p", "/EFI/BOOT",
                        "-c", efi / "grub.cfg", "-o", target, "part_gpt", "fat", "normal",
                        "linux", "boot", "halt", "all_video", "efi_gop", "video", "video_fb", "gzio"],
                       check=True, env=dict(os.environ, SOURCE_DATE_EPOCH="1704067200"))
        if target.read_bytes() != (efi / "BOOTX64.EFI").read_bytes():
            raise ValueError("EFI mismatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("full", type=Path)
    parser.add_argument("kernel", type=Path)
    args = parser.parse_args()
    verify(args.full, args.kernel)
    rows = set(rust(ROOT / "Cargo.lock", Path(os.environ["CARGO_HOME"])))
    rows.update(rust(ROOT / "runtime/paos-runner/Cargo.lock", Path(os.environ["PAOS_RUNNER_CARGO_HOME"])))
    print("crate\tversion\tdeclared_license\tsha256")
    for row in sorted(rows):
        print(*row, sep="\t")
