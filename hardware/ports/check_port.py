"""WP-062 offline preparation only. Never installs, boots or qualifies a device."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat


ARCHES = ("x86_64", "aarch64")
FIELDS = {
    "kind", "arch", "model", "revision", "source", "firmware",
    "boot_path", "recovery_path", "image_sha256",
}
MAX_DESCRIPTION = 16384


def unique_fields(pairs):
    fields = {}
    for name, value in pairs:
        if name in fields:
            raise ValueError("duplicate JSON field")
        fields[name] = value
    return fields


def read_file(path, *, description=False, expected_description_sha256=None, reject_lab=False):
    """Bound JSON input and stream image bytes from an ordinary local file."""
    raw = os.fspath(path)
    win = PureWindowsPath(raw)
    if (raw.replace("\\", "/").startswith("//") or (win.drive and not win.root)
            or ":" in raw[len(win.drive):]
            or any(PureWindowsPath(p).is_reserved() for p in win.parts)):
        raise ValueError("network, device and stream paths are unsupported")
    path = Path(path).absolute()
    if ".." in path.parts or (os.name != "nt" and len(path.parts) > 1
                              and path.parts[1] in {"dev", "proc", "sys"}):
        raise ValueError("use a direct local file path")
    for entry in (*reversed(path.parents), path):
        info = entry.lstat()
        attributes = getattr(info, "st_file_attributes", 0)
        if stat.S_ISLNK(info.st_mode) or attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("links and reparse points are unsupported")
    if not stat.S_ISREG(info.st_mode) or not info.st_size:
        raise ValueError("expected a nonempty regular file")
    if description and info.st_size > MAX_DESCRIPTION:
        raise ValueError("candidate exceeds 16 KiB")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as stream:
        if not os.path.samestat(info, os.fstat(stream.fileno())):
            raise ValueError("file changed before reading")
        if description:
            data = stream.read(MAX_DESCRIPTION + 1)
            if len(data) != info.st_size:
                raise ValueError("candidate changed during reading")
            if (expected_description_sha256 is not None
                    and hashlib.sha256(data).hexdigest() != expected_description_sha256):
                raise ValueError("description differs from expected review record")
            return json.loads(data.decode("utf-8"), object_pairs_hook=unique_fields)
        if reject_lab:
            # WP-060 boot.sh sets the ISO volume ID to PAOS_LAB on both targets.
            # Inspect the very bytes hashed, including a marker split across reads.
            digest = hashlib.sha256()
            marker = b"PAOS_LAB"
            tail = b""
            while block := stream.read(1024 * 1024):
                if marker in tail + block:
                    raise ValueError("lab image marker")
                tail = block[-(len(marker) - 1):]
                digest.update(block)
        else:
            digest = hashlib.file_digest(stream, "sha256")
        after = os.fstat(stream.fileno())
        if (info.st_size, info.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError("image changed during reading")
        return digest.hexdigest()


def check(candidate, image, *, arch, model, revision):
    data = read_file(candidate, description=True)
    required = FIELDS | ({"bsp", "device_tree"} if arch == "aarch64" else set())
    if type(data) is not dict or data.keys() != required:
        raise ValueError("unexpected or missing candidate fields")
    for key, value in data.items():
        if (type(value) is not str or not 1 <= len(value) <= 512 or not value.isprintable()
                or value != value.strip() or value.casefold() in {"unknown", "tbd", "n/a", "none"}):
            raise ValueError(f"invalid or unspecified {key}")
    if data["kind"] != "physical-candidate-1" or arch not in ARCHES:
        raise ValueError("unsupported candidate kind or architecture")
    if (data["arch"], data["model"], data["revision"]) != (arch, model, revision):
        raise ValueError("candidate differs from expected architecture, model or revision")
    if re.search(r"qemu|paos[\s_-]*one", model, re.I) or Path(image).name.lower() in {
        "paos-x86_64.iso", "paos-aarch64.iso"
    }:
        raise ValueError("lab images and reference designs are excluded")
    if data["boot_path"].casefold() == data["recovery_path"].casefold():
        raise ValueError("describe an independent recovery path")
    digest = data["image_sha256"]
    if not re.fullmatch("[0-9a-f]{64}", digest) or read_file(image) != digest:
        raise ValueError("invalid or mismatched image SHA-256")
    return {
        "scope": "offline-preparation-only", "arch": arch, "image_sha256": digest,
        "physical_evidence": "not_run", "activation_allowed": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("candidate", help="external UTF-8 JSON description")
    parser.add_argument("image", help="local regular file, read only")
    parser.add_argument("--arch", choices=ARCHES, required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    try:
        result = check(**vars(args))
    except (OSError, ValueError, RecursionError) as error:
        parser.error(str(error))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
