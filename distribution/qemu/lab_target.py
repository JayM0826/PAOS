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
        check_region(iso, start, end - start, first, "EFI")
    return catalog, ranges, first


def kernel_release(inputs, arch):
    """Only pre-v2 replay lacks the payload marker and guest kernel record."""
    versions = [line for line in inputs if line.startswith("Boot payloads")]
    if not versions:
        return None
    if versions != ["Boot payloads: paos-lab-image-2"]:
        raise ValueError("unexpected boot payload version")
    releases = [line for line in inputs if line.startswith("Guest kernel")]
    suffix = {"x86_64": "amd64", "aarch64": "arm64"}[arch]
    if len(releases) != 1 or not re.fullmatch(
            rf"Guest kernel: [0-9][A-Za-z0-9.+_-]{{0,95}}-cloud-{suffix}", releases[0]):
        raise ValueError("missing or mismatched guest kernel release")
    return releases[0].removeprefix("Guest kernel: ")


def check_region(iso, start, length, expected, label):
    digest = hashlib.sha256()
    with iso.open("rb") as stream:
        stream.seek(start)
        while length:
            chunk = stream.read(min(length, 1024 * 1024))
            if not chunk:
                raise ValueError(f"truncated embedded {label}")
            digest.update(chunk)
            length -= len(chunk)
    if digest.hexdigest() != expected:
        raise ValueError(f"embedded {label} differs from the boot input")


def verify_boot_payloads(report, arch, release, inputs, scratch, size, catalog_info, iso):
    """Check single-extent file locations reported by the pinned xorriso."""
    catalog, ranges, efi_hash = catalog_info
    firmware = {
        "x86_64": ("/usr/share/OVMF/OVMF_CODE_4M.fd", "/usr/share/OVMF/OVMF_VARS_4M.fd"),
        "aarch64": ("/usr/share/AAVMF/AAVMF_CODE.fd", "/usr/share/AAVMF/AAVMF_VARS.fd"),
    }
    code, variables = firmware[arch]
    kernel = f"/boot/vmlinuz-{release}"
    if arch == "aarch64" and any(line.endswith("  " + scratch + "/Image") for line in inputs):
        kernel = scratch + "/Image"  # The builder decompresses a gzip ARM kernel.
    recorded = [line for line in inputs if any(token in line for token in (
        "/boot/vmlinuz-", "/Image", "/usr/share/OVMF/", "/usr/share/AAVMF/",
    ))]
    if len(recorded) != 3:
        raise ValueError("unexpected kernel or firmware inputs")
    hashes = {
        "kernel": digest_line(recorded, kernel),
        "initramfs": digest_line(inputs, f"{scratch}/first/initramfs.cpio.gz"),
    }
    efi_start, efi_end = ranges["uefi"]
    payloads = {
        "kernel_release": release,
        "firmware_sha256": digest_line(recorded, code),
        "firmware_vars_sha256": digest_line(recorded, variables),
        "efi": {"lba": efi_start // 2048, "bytes": efi_end - efi_start, "sha256": efi_hash},
    }
    expected = [("kernel", "/boot/vmlinuz"), ("initramfs", "/boot/initramfs.cpio.gz")]
    if "bios" in ranges:
        expected.append(("bios", "/boot/grub/eltorito.img"))
    rows = report.read_text(encoding="ascii").splitlines()
    if len(rows) != len(expected):
        raise ValueError("unexpected number of ISO file extents")
    occupied = [(efi_start, efi_end)]
    for line, (label, path) in zip(rows, expected):
        # Logical block addresses and allocated lengths use 2048-byte units.
        match = re.fullmatch(
            r"File data lba: +0 *, *([1-9][0-9]{0,9}) *, *([1-9][0-9]{0,9}) *, *"
            r"([1-9][0-9]{0,9}) *, *'" + re.escape(path) + "'", line,
        )
        if not match:
            raise ValueError(f"invalid ISO file extent for {label}")
        lba, blocks, length = map(int, match.groups())
        start, end = lba * 2048, (lba + blocks) * 2048
        if (blocks != (length + 2047) // 2048 or start <= catalog or end > size
                or any(start < b and end > a for a, b in occupied)):
            raise ValueError(f"invalid or overlapping ISO file range for {label}")
        occupied.append((start, end))
        if label == "bios":
            if start != ranges["bios"][0] or start + length < ranges["bios"][1]:
                raise ValueError("BIOS file differs from the catalog load range")
            payloads["bios"] = {"lba": lba, "bytes": length}
            continue
        if iso is not None:
            check_region(iso, start, length, hashes[label], label)
        payloads[label] = {"lba": lba, "bytes": length, "sha256": hashes[label]}
    return payloads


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
    catalog = verify_boot_catalog(evidence / "iso-boot-catalog.txt", target["iso_boot"],
                                  size, builds, rebuilds[0], iso)
    release = kernel_release(inputs, arch)
    report = evidence / "iso-payloads.txt"
    image = {
        "format": "paos-lab-image-2" if release else "paos-lab-image-1",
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
    if release:
        if not report.is_file():
            raise ValueError("missing ISO payload report")
        image["boot_payloads"] = verify_boot_payloads(
            report, arch, release, inputs, scratch, size, catalog, iso,
        )
    elif iso is not None or report.exists():
        raise ValueError("missing boot payload version, legacy evidence is replay-only")
    return image


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Prepare target.json for a clean PAOS QEMU lab.")
    parser.add_argument("arch", choices=PLATFORMS)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    print(f"Prepared {args.arch} target SHA-256 {prepare(args.arch, args.evidence)}")
