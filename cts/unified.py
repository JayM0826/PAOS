"""Run selected local regressions. No system verdict. / 运行局部回归，不判定系统验收。"""

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "spec/tests/acceptance.json"
# As in cts.run, review both the mapping and the coverage limits after any definition change.
# 与 cts.run 相同，定义发生变化时须复审映射与局限。
REVIEWED = {
    "CTS-001": "db5932809fa7b2cf52afa8897f18bcd06ef6efd44e315ed93f7634c6ed7f6717",
    "CTS-052": "a78a547ef811d28d2df3efc125f5846932a19020c188289824fe89abadbc146f",
    "CTS-049": "15aaac03df5d55591d066a19d7d0966c28d2f47e07da12054712d89c3d656d63",
    "CTS-041": "65a3dab3abacca354c49b31f55d162f31ccf8d229816c7eb7813c379f2e207a7",
}
CHECKS = {
    "CTS-001": (
        "distribution.resident.test_identity.ResidentIdentity.test_persist_admission_across_process_restart",
        "distribution.resident.test_identity.ResidentIdentity.test_rotation_resets_grant_not_enrollment",
        "distribution.resident.test_core.ResidentCore.test_admission_and_rotation_preserve_budget",
    ),
    "CTS-052": (
        "distribution.unified.test_build.BuildTests.test_graph",
        "distribution.unified.test_services.Lifecycle.test_partial_start_unwinds_only_live_dependencies_in_reverse_order",
    ),
    "CTS-049": (
        "distribution.unified.test_reports.Storage.test_full_storage_leaves_previous_snapshot_and_blocks_writer",
        "distribution.unified.test_reports.Storage.test_process_exit_at_replace_boundary",
        "distribution.unified.test_reports.Storage.test_directory_sync_uncertain_does_not_reissue",
    ),
    "CTS-041": (
        "distribution.resident.test_core.ResidentCore.test_real_core_exit_after_effect_does_not_retry",
        "distribution.resident.test_core.ResidentCore.test_lost_reply_after_committed_finish_restores_once",
        "distribution.unified.test_network.Transport.test_lost_final_ack_exposes_nothing",
    ),
}
LIFECYCLE = (
    "distribution.unified.test_services.Lifecycle.test_failed_recovery_not_repeated_on_each_tick",
    "distribution.unified.test_services.Lifecycle.test_bounded_independent_restart_counts",
)


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def links(catalog):
    cases = catalog["cases"]
    require(catalog["version"] == "0.5" and len(cases) == len({c["id"] for c in cases}) == 118
            and all(c["status"] == "not_run" for c in cases), "review updated catalog")
    indexed = {case["id"]: case for case in cases}
    require(CHECKS.keys() == REVIEWED.keys() <= indexed.keys(), "missing case")
    rows = []
    for name, tests in CHECKS.items():
        definition = json.dumps(indexed[name], sort_keys=True, separators=(",", ":")).encode("ascii")
        checksum = hashlib.sha256(definition).hexdigest()
        require(checksum == REVIEWED[name] and tests, f"review definition of {name}")
        rows.append(dict(id=name, requirements=indexed[name]["requirements"], case_sha256=checksum,
                         coverage="partial", status="not_run", tests=tests))
    return rows


def execute(names):
    """Require exact method IDs and individual successes, including setUp/tearDown.
    逐项比对方法名和成功结果，包含准备及清理阶段。
    """
    require(names and len(names) == len(set(names)), "empty or duplicate selection")
    passed = []

    class Result(unittest.TextTestResult):
        def addSuccess(self, test):
            super().addSuccess(test)
            passed.append(test.id())

    loader = unittest.TestLoader()
    suite = loader.loadTestsFromNames(names)
    require(not loader.errors and suite.countTestCases() == len(names), "unresolved test")
    result = unittest.TextTestRunner(resultclass=Result, verbosity=2).run(suite)
    require(result.wasSuccessful() and not result.skipped and not result.expectedFailures
            and result.testsRun == len(names) and passed == list(names), "incomplete regression evidence")


def binary_hash(path):
    require(path.is_absolute() and path.resolve(strict=True) == path and stat.S_ISREG(path.lstat().st_mode)
            and os.access(path, os.X_OK) and 0 < path.stat().st_size <= 128 << 20, "expected trusted Core CLI")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def report():
    require(sys.platform == "linux" and os.geteuid() != 0 and Path.cwd() == ROOT,
            "run from the checkout root on unprivileged Linux")
    binary = Path(os.environ.get("PAOS_CORE_CLI", ""))
    core = binary_hash(binary)
    catalog = CATALOG.read_bytes()
    cases = links(json.loads(catalog))
    selected = [test for case in cases for test in case["tests"]] + list(LIFECYCLE)
    start = datetime.now(timezone.utc).isoformat()
    tick = time.monotonic()
    execute(selected)
    require(binary_hash(binary) == core and CATALOG.read_bytes() == catalog, "inputs changed during tests")
    return dict(schema="paos.unified.partial.v1", scope="linux-host", cases=cases,
                lifecycle_only=LIFECYCLE, local_tests_run=len(selected), system_cases_run=0,
                core_sha256=core, catalog_sha256=hashlib.sha256(catalog).hexdigest(),
                started_utc=start, elapsed_seconds=round(time.monotonic() - tick, 3))


if __name__ == "__main__":
    try:
        print(json.dumps(report(), sort_keys=True, separators=(",", ":")))
    except (OSError, RuntimeError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"unified evidence: {exc}")
