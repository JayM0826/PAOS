"""Match trusted builder files to Debian source versions / 追溯受信构建机的 Debian 来源。"""
import argparse
from hashlib import file_digest
from pathlib import Path
import subprocess


def inputs(out):
    seen = set()
    for line in (out / "full/components.sha256").read_text().splitlines():
        pin, name = line.split("  ", 1)
        if name.startswith(("./usr/", "./lib/", "./lib64/")) or name == "./busybox":
            raw = "/usr/bin/busybox" if name == "./busybox" else name[1:]
            path = Path(raw)
            if ".." in path.parts or path.as_posix() != raw or name in seen:
                raise ValueError("unexpected builder path")
            seen.add(name)
            yield pin, path
    for line in (out / "bundle/SHA256SUMS").read_text().splitlines():
        pin, name = line.split("  ", 1)
        if name in ("OVMF_CODE_4M.fd", "OVMF_VARS_4M.fd"):
            if name in seen:
                raise ValueError("duplicate firmware")
            seen.add(name)
            yield pin, Path("/usr/share/OVMF") / name
    if not {"./busybox", "./usr/bin/python3", "OVMF_CODE_4M.fd", "OVMF_VARS_4M.fd"} <= seen:
        raise ValueError("incomplete builder inputs")


def inventory(out):
    owners = {}
    for listing in Path("/var/lib/dpkg/info").glob("*.list"):
        for name in listing.read_text(errors="replace").splitlines():
            owners.setdefault(name, set()).add(listing.stem)
    packages = {}
    for pin, path in inputs(out):
        actual = path.resolve(strict=True)
        with actual.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != pin:
                raise ValueError(f"builder differs: {path}")
        matches = owners.get(str(actual), set())
        if len(matches) != 1:
            raise ValueError(f"check owner: {path}")
        packages.setdefault(next(iter(matches)), set()).add(path)
    if not packages:
        raise ValueError("no matches")
    for package, files in sorted(packages.items()):
        row = subprocess.check_output(
            ["dpkg-query", "-W", "-f=${binary:Package}\t${Version}\t${source:Package}\t${source:Version}",
             package], text=True)
        print(row, len(files), sep="\t")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    inventory(parser.parse_args().output)
