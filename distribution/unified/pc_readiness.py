"""Full USB RAM desktop gap analysis. No hardware access.
Full USB 内存桌面差距分析，不接触硬件。
"""
import json
import sys

from ..pc import boot_test
from . import pc_preflight as pc


SCHEMA = "paos.unified.pc_readiness.v1"
_FLAGS = dict(pc.FLAGS, device_write_allowed=False, installation_allowed=False,
              emulation_test="not_run", physical_status="blocked")
_ENUMS = {"arch": ("x86_64", "x86", "arm64", "other"),
          "firmware": ("uefi_x64", "uefi_ia32", "bios", "other")}
_RANGES = {"width": (800, 1920), "height": (600, 1080)}
_HARDWARE = ("usb_removable_boot", "existing_policy_trust", "xhci", "usb_storage",
             "usb_hid_keyboard", "framebuffer_layout", "acpi_poweroff", "no_virtio_block")
_RESCUE = ("independent_media", "independent_controller", "independent_loader",
           "independent_state", "shared_firmware_risk_reviewed", "shared_power_risk_reviewed")
_FIELDS = {*_ENUMS, *_RANGES, "ram_mib", *_HARDWARE, *_RESCUE}


def _checks(profile):
    pc._require(type(profile) is dict and profile.keys() <= _FIELDS
                and all(type(k) is str for k in profile))
    checks = {}
    for key in sorted(_FIELDS):
        value = profile.get(key)
        if value is None:
            checks[key] = "unknown"
            continue
        if key in _ENUMS:
            pc._require(type(value) is str and value in _ENUMS[key])
            match = value == _ENUMS[key][0]
        elif key in _RANGES:
            pc._require(type(value) is int and 0 < value <= 65535)
            low, high = _RANGES[key]
            match = low <= value <= high
        elif key == "ram_mib":
            # Reference allocation only. No physical minimum has been established.
            # 仅比较仿真分配量，实机最低值尚未确认。
            pc._require(type(value) is int and 0 < value < 2**31)
            checks[key] = "below_reference" if value < boot_test.MEMORY else "at_or_above_reference"
            continue
        else:
            pc._require(type(value) is bool)
            match = value
        checks[key] = "match" if match else "blocked"
    return checks


def assess(bundle, pin, profile):
    checks = _checks(profile)
    pc._require(pc._digest(pin))
    report = pc.preflight(bundle, pin, "full")
    pc._require(type(report) is dict and report.keys() == {
        "schema", "result", "manifest_sha256", "profiles", "images", *pc.FLAGS}
        and report["schema"] == pc.SCHEMA and report["result"] == "verified"
        and report["manifest_sha256"] == pin
        and report["profiles"] in (["full"], ["edge", "full"], ["edge", "full", "micro"])
        and report["activation_allowed"] is False
        and report["physical_evidence"] == report["boot_test"] == "not_run"
        and type(report["images"]) is list and len(report["images"]) == 1)
    image = report["images"][0]
    pc._require(type(image) is dict and pc._digest(image.get("sha256"))
                and type(image.get("bytes")) is int and image == pc._image("full", image["sha256"]))
    return dict(schema=SCHEMA, result="assessed", source="synthetic", mode="full_usb_ram",
                manifest_sha256=pin, image_sha256=image["sha256"], checks=checks,
                emulated_ram_mib=boot_test.MEMORY,
                unknown=[k for k, v in checks.items() if v == "unknown"],
                blockers=[k for k, v in checks.items() if v == "blocked"],
                physical_missing=["owner_approval", "machine_inventory", "firmware_trust",
                                  "media_readback", "cold_boot", "write_monitoring",
                                  "rescue_rehearsal"], **_FLAGS)


def _unique(pairs):
    obj = dict(pairs)
    pc._require(len(obj) == len(pairs))
    return obj


def main(argv=None):
    try:
        bundle, pin, raw = sys.argv[1:] if argv is None else argv
        pc._require(type(raw) is str and raw.isascii() and len(raw) <= 2048)
        result = assess(bundle, pin, json.loads(raw, object_pairs_hook=_unique))
    except (ValueError, TypeError, RuntimeError, OSError):
        print(json.dumps(dict(schema=SCHEMA, result="denied", **_FLAGS), sort_keys=True))
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
