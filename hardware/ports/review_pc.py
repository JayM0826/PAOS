"""WP-062 offline x86_64 review. No activation, host probes or physical verdict."""

import argparse
import json
from pathlib import Path
import re

from check_port import read_file


# Closed records. Missing or null evidence is a reportable gap, never a pass.
IDENTITY = ("model", "board", "revision")
DEPENDENCIES = ("medium", "controller", "loader", "state")
MEDIA = ("image", "recovery")
DRIVERS = ("storage", "recovery_storage", "input", "display")
GROUPS = {
    "firmware": ("version", "policy", "evidence"),
    "kernel": ("version", "evidence"),
    **{key: ("device", "driver", "evidence") for key in DRIVERS},
    **{key: ("role", *DEPENDENCIES, "procedure", "sha256") for key in MEDIA},
}
FIXED = {
    "kind": "physical-uefi-review-1", "arch": "x86_64",
    "firmware.policy": "preserve-existing",
    "image.role": "pc-uefi", "recovery.role": "standalone-os",
}
SHA256 = re.compile("[0-9a-f]{64}")
LAB = re.compile(r"qemu|virtio|ovmf|paos[\s_-]*(one|lab)", re.I)


class InvalidReview(ValueError):
    """Only fixed diagnostic keys, never file names or supplied private values."""


def fields(record, keys, prefix, gaps):
    if type(record) is not dict or record.keys() - set(keys):
        raise InvalidReview(prefix + "invalid_fields")
    for key in keys:
        if key in GROUPS:
            continue
        name, value = prefix + key, record.get(key)
        if value is None:
            gaps.append(name)
        elif (type(value) is not str or not 1 <= len(value) <= 512 or not value.isprintable()
              or value != value.strip() or value.casefold() in {
                  "unknown", "tbd", "none", "n/a", "pending", "passed", "verified", "ok", "true", "false"}
              or LAB.search(value) or (name in FIXED and value != FIXED[name])):
            raise InvalidReview(name)
        elif key in DEPENDENCIES and not re.fullmatch("[a-z0-9][a-z0-9-]{0,63}", value):
            raise InvalidReview(name)
        elif key == "sha256" and not SHA256.fullmatch(value):
            raise InvalidReview(name)


def report(packet, gaps):
    return {
        "scope": "offline-preparation-only", "packet": packet, "gaps": gaps,
        "status": "blocked", "physical_evidence": "not_run", "activation_allowed": False,
        "requires": ["independent_source_review", "owner_decision", "physical_verification"],
    }


def review(candidate, *, model=None, board=None, revision=None, record_sha256=None,
           image=None, recovery=None):
    """Compare one record and two role-specific copies with external expectations."""
    gaps = []
    if record_sha256 is None:
        gaps.append("expected.record_sha256")
    try:
        data = read_file(candidate, description=True, expected_description_sha256=record_sha256)
    except (ValueError, OSError, RecursionError) as error:
        raise InvalidReview("record_or_digest") from error
    fields(data, ("kind", "arch", *IDENTITY, "source", *GROUPS), "", gaps)
    for name, keys in GROUPS.items():
        fields(data.get(name, {}), keys, name + ".", gaps)

    for key, expected in zip(IDENTITY, (model, board, revision), strict=True):
        if expected is None:
            gaps.append("expected." + key)
        elif data.get(key) is not None and expected != data[key]:
            raise InvalidReview("expected." + key)

    primary, rescue = (data.get(key, {}) for key in MEDIA)
    for name, side in (("storage", primary), ("recovery_storage", rescue)):
        device = data.get(name, {}).get("device")
        if device and side.get("controller") and device != side["controller"]:
            raise InvalidReview(name + ".device")
    paths = [{side.get(key) for key in DEPENDENCIES} - {None} for side in (primary, rescue)]
    if paths[0] & paths[1]:
        raise InvalidReview("shared_boot_dependency")
    if primary.get("sha256") and primary["sha256"] == rescue.get("sha256"):
        raise InvalidReview("identical_media_digests")
    if (primary.get("procedure") and rescue.get("procedure")
            and primary["procedure"].casefold() == rescue["procedure"].casefold()):
        raise InvalidReview("identical_procedure")
    seen = set()
    for key, path in (("image", image), ("recovery", recovery)):
        if path is None:
            gaps.append(key + ".file")
            continue
        name = Path(path).name
        if LAB.search(name) or name.casefold() in {"paos-x86_64.iso", "paos-aarch64.iso"}:
            raise InvalidReview(key + ".lab_name")
        try:
            actual = read_file(path, reject_lab=True)
        except (ValueError, OSError) as error:
            raise InvalidReview(key + ".invalid_file_or_lab_image") from error
        if actual in seen:
            raise InvalidReview("identical_media_digests")
        seen.add(actual)
        if data.get(key, {}).get("sha256") not in (None, actual):
            raise InvalidReview(key + ".sha256")
    return report("incomplete" if gaps else "matched", gaps)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("candidate", help="local UTF-8 review record")
    for key in IDENTITY:
        parser.add_argument("--" + key, help="independently expected " + key)
    parser.add_argument("--record-sha256", help="separate SHA-256 of the entire reviewed JSON file")
    parser.add_argument("--image", help="local PC image copy")
    parser.add_argument("--recovery", help="local standalone OS rescue image copy")
    args = parser.parse_args()
    try:
        result = review(**vars(args))
    except InvalidReview as error:
        result = report("invalid", [str(error)])
    print(json.dumps(result, sort_keys=True))
    # Even matching records cannot clear the physical review.
    return 2 if result["packet"] == "invalid" else 1


if __name__ == "__main__":
    raise SystemExit(main())
