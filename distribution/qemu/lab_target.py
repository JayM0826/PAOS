"""Resolve a reviewed QEMU target and bind lab evidence to a specific ISO.

No physical installation, provider discovery or arbitrary QEMU arguments.
"""

import argparse
import hashlib
import json
from pathlib import Path
import re

TARGETS = Path(__file__).resolve().parents[2] / "hardware" / "targets"
# The compatibility table is deliberately closed. Extending the lab also requires
# reviewing the boot recipe, input drivers and expectations for guest verification.
PLATFORMS = {
    "x86_64": ("q35", "ttyS0", ["bios", "uefi"]),
    "aarch64": ("virt", "ttyAMA0", ["uefi"]),
}


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate target key: {key}")
        obj[key] = value
    return obj


def load_target(arch, path=None):
    if arch not in PLATFORMS:
        raise ValueError(f"unknown lab architecture: {arch}")
    machine, console, boot = PLATFORMS[arch]
    expected = {
        "format": "paos-lab-target-1",
        "kind": "qemu-lab",
        "id": f"qemu-{machine}",
        "revision": "lab-1",
        "arch": arch,
        "machine": machine,
        "console": console,
        "memory_mib": 512,
        "iso_boot": boot,
        "network": False,
        "state_disk": {"bus": "virtio", "filesystem": "ext4", "size_mib": 64},
        "required_modules": ["virtio_pci", "virtio_blk", "ext4"],
    }
    source = path or TARGETS / f"qemu-{arch}.json"
    data = json.loads(source.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    # Serialized comparison distinguishes false from 0 and 512 from 512.0.
    if canonical(data) != canonical(expected):
        raise ValueError(f"target incompatible with reviewed {arch} lab recipe")
    return data


def prepare(arch, evidence):
    payload = canonical(load_target(arch))
    evidence.mkdir(parents=True, exist_ok=True)
    with (evidence / "target.json").open("xb") as output:
        output.write(payload)
    return hashlib.sha256(payload).hexdigest()


def image_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def digest_line(lines, name):
    # Count malformed duplicates too, then require the one canonical spelling.
    target = re.compile(r"(?:^|\s)\*?" + re.escape(name) + r"\s*$")
    matches = [line for line in lines if target.search(line)]
    if len(matches) != 1 or not re.fullmatch(r"[a-f0-9]{64}  " + re.escape(name), matches[0]):
        raise ValueError(f"expected one SHA-256 record for {name}")
    return matches[0][:64]


def verify_boot_catalog(report, modes, size, builds, rebuild, iso):
    """Check the pinned xorriso plain report against boot.sh and the reviewed target."""
    # ISO logical block addresses use 2048 bytes. Load counts use 512-byte sectors.
    recipes = {
        "bios": ("BIOS", 4, "/boot/grub/eltorito.img"),
        "uefi": ("UEFI", 8192, "/boot/grub/efi.img"),
    }
    rows = [" ".join(line.split()) for line in report.read_text(encoding="utf-8").splitlines()]
    if not rows or not re.fullmatch(r"El Torito catalog : [1-9][0-9]* 1", rows[0]):
        raise ValueError("missing or malformed El Torito catalog")
    if rows[1:3] != [
        "El Torito cat path : /boot/boot.catalog",
        "El Torito images : N Pltf B Emul Ld_seg Hdpt Ldsiz LBA",
    ]:
        raise ValueError("unexpected El Torito catalog path or header")
    catalog = int(rows[0].split()[-2]) * 2048
    ranges = {}
    paths = []
    for index, mode in enumerate(modes, start=1):
        platform, count, path = recipes[mode]
        row = rows[index + 2] if len(rows) > index + 2 else ""
        prefix = f"El Torito boot img : {index} {platform} y none 0x0000 0x00 {count} "
        match = re.fullmatch(prefix + r"([1-9][0-9]*)", row)
        if not match:
            raise ValueError("El Torito entry differs from the target boot recipe")
        paths.append(f"El Torito img path : {index} {path}")
        if mode == "bios":
            paths.append(f"El Torito img opts : {index} boot-info-table grub2-boot-info")
        start = int(match[1]) * 2048
        end = start + count * 512
        if start < catalog + 2048 or end > size or any(start < b and end > a for a, b in ranges.values()):
            raise ValueError("invalid El Torito load range")
        ranges[mode] = start, end
    if rows[3 + len(modes):] != paths:
        raise ValueError("unexpected El Torito image paths or options")

    # Both hashes must belong to the same scratch directory as rebuilt.iso.
    if sum(line.rstrip().endswith("/media/boot/grub/efi.img") for line in builds) != 2:
        raise ValueError("expected two EFI build records")
    scratch = rebuild.removesuffix("/rebuilt.iso")
    first = digest_line(builds, f"{scratch}/first/media/boot/grub/efi.img")
    if digest_line(builds, f"{scratch}/rebuild/media/boot/grub/efi.img") != first:
        raise ValueError("original and rebuilt EFI records disagree")
    if iso is not None:
        start, end = ranges["uefi"]
        with iso.open("rb") as stream:
            stream.seek(start)
            payload = stream.read(end - start)
        if len(payload) != end - start or hashlib.sha256(payload).hexdigest() != first:
            raise ValueError("embedded EFI image differs from its build records")


def verify_payloads(inputs, builds, scratch, migration):
    initrd = f"{scratch}/first/initramfs.cpio.gz"
    for first, rebuilt in (
        ("/staged/bin/paos", "/rebuilt/bin/paos"),
        ("/staged/bin/paos-locald", "/rebuilt/bin/paos-locald"),
        (initrd, f"{scratch}/rebuild/initramfs.cpio.gz"),
    ):
        if digest_line(builds, first) != digest_line(builds, rebuilt):
            raise ValueError("staged and rebuilt payloads disagree")
    if digest_line(inputs, initrd) != digest_line(builds, initrd):
        raise ValueError("boot input differs from the rebuilt initramfs")
    if migration is None:
        return
    # boot.sh records the legacy/current CLI pair, then the legacy/current initramfs pair.
    paths = ["/legacy/bin/paos", "/staged/bin/paos", f"{scratch}/legacy/initramfs.cpio.gz", initrd]
    if len(migration) != len(paths):
        raise ValueError("unexpected migration build count")
    old_cli, cli, old_fs, fs = [digest_line([line], path) for line, path in zip(migration, paths)]
    if old_cli == cli or old_fs == fs:
        raise ValueError("migration used the same build twice")
    if cli != digest_line(builds, paths[1]) or fs != digest_line(builds, initrd):
        raise ValueError("migration payload differs from the current build")


def verify_image(evidence, arch, source, iso=None, *, database_upgrade=False, initramfs=None):
    """Cross-check both build records. The optional live image is never needed for log replay."""
    target = load_target(arch)
    payload = (evidence / "target.json").read_bytes()
    if payload != canonical(target):
        raise ValueError("guest target file differs from the reviewed target")
    runtime = (evidence / "target-runtime.txt").read_text(encoding="utf-8").splitlines()
    if runtime != [f"{k}={target[k]}" for k in ("machine", "console", "memory_mib")]:
        raise ValueError("emulator parameters differ from the target")
    if not re.fullmatch("[a-f0-9]{40}", source):
        raise ValueError("invalid source revision")

    name = f"paos-{arch}.iso"
    lab_path = "/images/" + name
    inputs = (evidence / "inputs.txt").read_text(encoding="utf-8").splitlines()
    builds = (evidence / "reproducibility.txt").read_text(encoding="utf-8").splitlines()
    digest = digest_line(inputs, lab_path)
    rebuilds = [line.split("  ", 1)[1] for line in builds if re.fullmatch(
        r"[a-f0-9]{64}  /[^ ]+/rebuilt\.iso", line
    )]
    if (len(rebuilds) != 1 or digest_line(builds, rebuilds[0]) != digest
            or digest_line(builds, lab_path) != digest):
        raise ValueError("original and rebuilt ISO records disagree")
    migration = ((evidence / "migration-builds.txt").read_text(encoding="utf-8").splitlines()
                 if database_upgrade else None)
    scratch = rebuilds[0].removesuffix("/rebuilt.iso")
    verify_payloads(inputs, builds, scratch, migration)
    if initramfs is not None:
        if (not initramfs.is_file() or initramfs.is_symlink()
                or image_hash(initramfs) != digest_line(inputs, f"{scratch}/first/initramfs.cpio.gz")):
            raise ValueError("exported initramfs differs from the build records")
    sizes = [line.removeprefix("Boot ISO bytes: ") for line in inputs if line.startswith("Boot ISO bytes: ")]
    if len(sizes) != 1 or not re.fullmatch("[1-9][0-9]*", sizes[0]):
        raise ValueError("missing or invalid ISO size")
    size = int(sizes[0])
    if iso is not None:
        if (iso.name != name or not iso.is_file() or iso.is_symlink() or iso.stat().st_size != size
                or image_hash(iso) != digest):
            raise ValueError("live ISO differs from its recorded build")
    verify_boot_catalog(evidence / "iso-boot-catalog.txt", target["iso_boot"], size, builds, rebuilds[0], iso)

    return {
        "format": "paos-lab-image-1",
        "scope": "qemu-only",
        "source_commit": source,
        "arch": arch,
        "target_id": target["id"],
        "target_revision": target["revision"],
        "target_sha256": hashlib.sha256(payload).hexdigest(),
        "iso": name,
        "iso_bytes": size,
        "iso_sha256": digest,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Prepare target.json for a clean PAOS QEMU lab.")
    parser.add_argument("arch", choices=PLATFORMS)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    print(f"Prepared {args.arch} target SHA-256 {prepare(args.arch, args.evidence)}")
