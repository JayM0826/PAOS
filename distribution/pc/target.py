"""Offline PC preview only / 仅离线预览，不探测或激活设备。

G6, WP-060/061/062, REQ-089–093. Synthetic comparisons confer no authority.
样例仅比较记录，不授予权限。Run / 演示: python -B distribution/pc/target.py
"""

import argparse
import hashlib
import json
from pathlib import Path


PROFILE = Path(__file__).resolve().parents[2] / "hardware/targets/pc-live-x86_64.json"
# Bind the fixture to this layout and driver revision. This is a drift check,
# not a signature or evidence of installed components.
PROFILE_SHA256 = "3cb94bf9d1cfe848fc013045f882c06ee2b18a06faa65d154e3d9a8c4bf85373"
BLOCKED = {"activation_allowed": False, "physical": "blocked", "physical_evidence": "not_run"}


def load_profile():
    with PROFILE.open("rb") as source:
        raw = source.read(16385)
    if hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest() != PROFILE_SHA256:
        raise ValueError("profile_revision")
    return json.loads(raw)


def new_session():
    """Fresh zero sample, no host reads / 初始采样清零，不读取宿主。"""
    return {**load_profile()["session"], "page": "home", "used_bytes": 0,
            "sample_id": 0, "uptime_ms": 0, "total_kib": 0, "available_kib": 0}


def example():
    """One hypothetical dedicated PC / 假设的专用测试机。"""
    profile = load_profile()
    return {
        "target": profile["id"], "revision": profile["revision"], "arch": profile["arch"],
        "model": "fixture-pc", "board": "fixture-board", "board_revision": "r1",
        "firmware": profile["firmware"], "firmware_version": "fixture-1",
        "policy": profile["policy"], "secure_boot": "fixture-trusted",
        "kernel": profile["external"]["snapshot"] + "-amd64",
        "drivers": profile["required_drivers"],
        "primary": {"role": profile["image"]["role"], "medium": "usb-a",
                    "controller": "xhci-a", "loader": "grub-a", "state": "ram-a",
                    "sha256": "1" * 64},
        "rescue": {"role": "standalone-os", "medium": "external-b",
                   "controller": "nvme-b", "loader": "rescue-b", "state": "ram-b",
                   "sha256": "2" * 64},
    }


def evaluate(record):
    """Compare a JSON observation to the fixed example, never to itself."""
    expected = example()
    gaps = []

    def compare(actual, required, prefix=""):
        if type(actual) is not dict:
            actual = {}
        if actual.keys() - required.keys():
            gaps.append(prefix + "unexpected_fields")
        for key, value in required.items():
            observed = actual.get(key)
            if isinstance(value, dict):
                compare(observed, value, prefix + key + ".")
            elif type(observed) is not str or observed != value:
                gaps.append(prefix + key)

    compare(record, expected)

    def dependencies(side):
        path = record.get(side) if type(record) is dict else None
        if type(path) is not dict:
            return set()
        return {path[key] for key in ("medium", "controller", "loader", "state", "sha256")
                if type(path.get(key)) is str}

    if dependencies("primary") & dependencies("rescue"):
        gaps.append("shared_boot_dependency")
    recovery = not any(g.startswith(("primary.", "rescue.", "shared_", "drivers.recovery_"))
                       for g in gaps)
    coverage = sum("drivers." + key not in gaps for key in expected["drivers"])
    return {**BLOCKED, "packet": "rejected" if gaps else "matched", "gaps": gaps,
            "recovery_matches": recovery, "matching_drivers": coverage}


def rank_examples():
    shared = example()
    shared["rescue"]["controller"] = shared["primary"]["controller"]
    missing = example()
    del missing["drivers"]["display"]
    rows = [{"example": name, **evaluate(record)} for name, record in
            (("shared-controller", shared), ("missing-display", missing), ("complete", example()))]
    return sorted(rows, key=lambda row: (row["recovery_matches"], row["matching_drivers"]),
                  reverse=True)


def preview():
    return {**BLOCKED, "mode": "synthetic-preview", "profile": load_profile(),
            "session": new_session(), "examples": rank_examples(),
            "missing_physical": evaluate({})["gaps"] + ["media_readback", "owner_authorization"]}


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    try:
        print(json.dumps(preview(), indent=2))
    except (OSError, ValueError):
        print(json.dumps({**BLOCKED, "error": "profile_unavailable_or_changed"}))
        raise SystemExit(1)
