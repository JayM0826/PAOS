#!/usr/bin/env python3
"""Review the PAOS ONE concept and compute replacement impact. No hardware I/O."""

import argparse
import json
from graphlib import TopologicalSorter
from pathlib import Path

DESIGN = Path(__file__).with_name("design.json")
IDENTITY = {
    "kind": "reference-design",
    "id": "paos-one",
    "revision": "concept-1",
    "arch": "aarch64",
    "status": "design-only",
}
SELECTION = {"module_revision", "carrier_revision", "bsp_revision", "boot_path", "storage_layout"}

# Minimum review dependencies, required design constraints and evidence to collect.
# Edges express what must be retested, not electrical wiring or runtime authority.
PARTS = {
    "carrier": (
        set(),
        {"connector-fit", "enclosure-fit", "power-budget", "thermal-budget"},
        "Compare mechanical drawings and published limits with the selected module.",
    ),
    "compute": (
        {"carrier"},
        {"replaceable-module", "driver-maintenance", "owner-boot-keys", "timed-wake"},
        "Record BSP support, boot and recovery paths, trust state and wake measurements.",
    ),
    "storage": (
        {"compute"},
        {"local-persistence", "independent-recovery", "inactive-slot", "rollback-check"},
        "Check usable space, recovery reserve and receipt continuity across rollback.",
    ),
    "display": (
        {"compute"},
        {"trusted-action-display", "visible-trust-state"},
        "Trace the trusted display path and deny pending approval on display failure.",
    ),
    "controls": (
        {"display", "compute"},
        {"physical-confirm", "independent-cancel", "independent-stop"},
        "Reject stale or application-generated approval and test independent cancellation and stop.",
    ),
    "microphone": (
        {"controls"},
        {"physical-capture-cutoff", "independent-indicator"},
        "Verify capture ceases at the hardware boundary and the indicator follows actual state.",
    ),
    "sensor": (
        {"compute"},
        {"read-only", "disconnect-handling", "fresh-authorization"},
        "Detach during a simulated read and deny reuse of the old grant after replacement.",
    ),
}


def object_fields(obj, keys, label):
    if type(obj) is not dict or obj.keys() != set(keys):
        raise ValueError(f"{label} requires exactly {sorted(keys)}")


def unique_names(values, label):
    if type(values) is not list or any(type(v) is not str for v in values):
        raise ValueError(f"{label} requires a list of names")
    if len(set(values)) != len(values):
        raise ValueError(f"{label} contains duplicates")
    return set(values)


def no_duplicates(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key {key}")
        obj[key] = value
    return obj


def review(design, replace=None):
    object_fields(design, set(IDENTITY) | {"target", "selection", "parts"}, "design")
    for key, expected in IDENTITY.items():
        if design[key] != expected:
            raise ValueError(f"{key} must be {expected}")
    target = design["target"]
    object_fields(target, {"form", "power", "ram_gb", "storage_gb"}, "target")
    if target["form"] != "desktop" or target["power"] != "external":
        raise ValueError("concept-1 targets an externally powered desktop")
    for field, gb in (("ram_gb", 8), ("storage_gb", 256)):
        if type(target[field]) is not int or target[field] != gb:
            raise ValueError(f"{field} must be the integer target {gb}")
    object_fields(design["selection"], SELECTION, "selection")
    if any(item is not None for item in design["selection"].values()):
        raise ValueError("concept-1 has no selected hardware, BSP, boot path or layout")

    parts = design["parts"]
    object_fields(parts, PARTS, "parts")
    edges = {}
    for name, (dependencies, required, _) in PARTS.items():
        part = parts[name]
        object_fields(part, {"depends_on", "requires"}, name)
        links = unique_names(part["depends_on"], f"{name}.depends_on")
        if not dependencies <= links <= PARTS.keys():
            raise ValueError(f"{name} has unknown or missing dependencies")
        if unique_names(part["requires"], f"{name}.requires") != required:
            raise ValueError(f"check {name} constraints against concept-1")
        edges[name] = sorted(links)

    if replace is not None and (type(replace) is not str or replace not in PARTS):
        raise ValueError("unknown replacement")
    affected = []
    for name in TopologicalSorter(edges).static_order():
        if name == replace or any(dep in affected for dep in edges[name]):
            affected.append(name)
    return {
        **IDENTITY,
        "target": target,
        "activation_allowed": False,
        "unresolved": sorted(SELECTION),
        "physical_evidence": "not_run",
        "checks_needed": {name: PARTS[name][2] for name in PARTS},
        "replacement": replace,
        "recheck": affected,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replace", choices=PARTS, help="show affected design reviews")
    parser.add_argument("--json", action="store_true", help="emit a structured inventory")
    args = parser.parse_args()
    try:
        draft = json.loads(DESIGN.read_text(encoding="utf-8"), object_pairs_hook=no_duplicates)
        result = review(draft, args.replace)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, indent=2))
        return
    print("PAOS ONE concept-1 | design only | physical evidence not_run | activation blocked")
    print("Unresolved:", ", ".join(result["unresolved"]))
    for name, check in result["checks_needed"].items():
        print(f"- {name}: {check}")
    if args.replace:
        print("Recheck after replacement:", ", ".join(result["recheck"]))


if __name__ == "__main__":
    main()
