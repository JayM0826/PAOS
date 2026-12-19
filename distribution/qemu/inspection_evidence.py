"""Read-only guest inspection evidence / 访客只读查询证据。"""

from plan_evidence import _expect
from verify import require


_MODE = "LOCAL_SIMULATION_ONLY"
_REGISTRY = {
    "mode": _MODE,
    "capabilities": [{
        "domain_id": "domain:demo",
        "capability_id": "cap:mock-temperature",
        "provider_id": "principal:mock-sensor",
        "version": "1.0.0",
    }],
}
_METRICS = {"uid", "cpu_count", "mem_total_kib", "mem_available_kib",
            "state_total_kib", "state_available_kib"}
_COUNTERS = {"consumed_calls", "completed_invocations", "audit_records", "revoked_grants"}


def check_inspection(before, system, service, after, arch):
    """Check one boot's observations. Discovery conveys no rights or health guarantee.

    >>> status = dict(consumed_calls=0, completed_invocations=0, audit_records=1,
    ...               revoked_grants=0)
    >>> guest = dict(arch="aarch64", uid=65534, cpu_count=1, mem_total_kib=524288,
    ...              mem_available_kib=400000, state_total_kib=65536, state_available_kib=0)
    >>> check_inspection(status, guest, _REGISTRY, status.copy(), "aarch64")
    >>> check_inspection(status, dict(guest, cpu_count=True), _REGISTRY, status, "aarch64")
    Traceback (most recent call last):
    ...
    RuntimeError: system: invalid cpu_count
    >>> check_inspection(status, guest, _REGISTRY, dict(status, revoked_grants=False), "aarch64")
    Traceback (most recent call last):
    ...
    RuntimeError: status.revoked_grants: wrong type
    """
    require(type(system) is dict and system.keys() == _METRICS | {"arch"},
            "system: unexpected fields")
    require(arch in ("x86_64", "aarch64") and system["arch"] == arch,
            "system: wrong architecture")
    for key in _METRICS:
        require(type(system[key]) is int and 0 <= system[key] < 2**63,
                f"system: invalid {key}")
    require(system["uid"] == 65534, "system: wrong uid")
    require(system["cpu_count"] > 0, "system: no processors")
    for resource in ("mem", "state"):
        total = system[f"{resource}_total_kib"]
        require(total > 0 and system[f"{resource}_available_kib"] <= total,
                f"system: invalid {resource} capacity")
    _expect(service, _REGISTRY, "service")

    # Abbreviated console records omit some CLI fields. Compare every field present.
    require(type(before) is dict and _COUNTERS <= before.keys()
            and before.keys() <= _COUNTERS | {"mode", "grants", "runs", "storage"},
            "status: unexpected fields")
    require(before.get("mode", _MODE) == _MODE, "status: wrong mode")
    require(type(before.get("storage", {})) is dict, "status: invalid storage")
    for key in before.keys() - {"mode", "storage"}:
        require(type(before[key]) is int and 0 <= before[key] < 2**63,
                f"status: invalid {key}")
    if "grants" in before:
        require(before["revoked_grants"] <= before["grants"], "status: invalid revocations")
    _expect(after, before, "status")
