"""Run host tests only. No VM, activation or live inference. / 仅宿主测试。"""
from contextlib import redirect_stdout
import json
import sys
import unittest


MODULES = {
    "101": ("distribution.resident.test_assistant", "distribution.unified.test_run",
            "distribution.unified.test_startup"),
    "102": ("distribution.unified.test_reconcile",),
    "103": ("distribution.unified.test_lifetime", "distribution.unified.test_provision"),
    "104": ("distribution.unified.test_pc_preflight",),
    "105": ("distribution.unified.test_link_state", "distribution.unified.test_link_indicator",
            "distribution.unified.test_network"),
    "106": ("distribution.unified.test_indicator.Client",),
    "107": ("distribution.unified.test_history", "distribution.unified.test_guest"),
    "108": ("cts.test_continuity",),
    "109": ("distribution.unified.test_agreement",),
}


def main():
    if sys.platform != "linux":
        sys.exit("Linux required / 需要 Linux")
    rows = {}
    for batch, modules in MODULES.items():
        suite = unittest.TestLoader().loadTestsFromNames(modules)
        count = suite.countTestCases()
        with redirect_stdout(sys.stderr):
            result = unittest.TextTestRunner(verbosity=0).run(suite)
        if (not count or result.testsRun != count or not result.wasSuccessful()
                or result.skipped or result.expectedFailures):
            sys.exit("Incomplete host verification / 宿主核验未通过 " + batch)
        rows[batch] = count
    print(json.dumps(dict(scope="host-only", tests=rows, total=sum(rows.values()),
                          new_guest_boot="not_run", physical_evidence="not_run",
                          activation_allowed=False, system_cases_run=0), sort_keys=True))


if __name__ == "__main__":
    main()
