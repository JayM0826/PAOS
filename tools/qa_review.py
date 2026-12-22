"""Pin the small Dot review input and run its offline checks. / 固定独立审核输入并执行离线短测。"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
FILES = ("tools/qa_review.py", "distribution/unified/__init__.py",
         "distribution/unified/services.py", "distribution/unified/test_services.py")


REQUIRED = {
    "Lifecycle.test_partial_start_unwinds_only_live_dependencies_in_reverse_order",
    "Lifecycle.test_failed_recovery_not_repeated_on_each_tick",
    "Lifecycle.test_bounded_independent_restart_counts",
    "Lifecycle.test_resources_before_session",
    "Renewal.test_strict_deadline_on_either_clock_and_clock_regression",
    "Renewal.test_insufficient_budget_or_failed_restart_never_advances_mark",
    "Renewal.test_projected_eight_hour_budget_on_synthetic_clock",
}


def test_ids(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from test_ids(item)
        else:
            yield item.id().removeprefix("distribution.unified.test_services.")


def digest(root):
    h = hashlib.sha256()
    for rel in FILES:
        path = root / rel
        if path.resolve() != path or not path.is_file():
            raise ValueError("expected regular review files")
        h.update(rel.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


def ticket():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT).decode().strip()

    sha = git("rev-parse", "HEAD")
    if git("status", "--porcelain", "--untracked-files=all"):
        raise ValueError("commit or isolate changes first")
    for rel in FILES:
        if (ROOT / rel).read_bytes() != subprocess.check_output(
                ["git", "show", sha + ":" + rel], cwd=ROOT):
            raise ValueError("source differs from commit")
    return dict(commit=sha, digest=digest(ROOT), files=FILES, required=sorted(REQUIRED))


def light(pin):
    if digest(ROOT) != pin:
        raise ValueError("wrong review snapshot")
    # Restrict imports to the reviewed package, even in a minimal snapshot.
    import types
    pkg = types.ModuleType("distribution")
    pkg.__path__ = [str(ROOT / "distribution")]
    sys.modules["distribution"] = pkg
    suite = unittest.defaultTestLoader.loadTestsFromName("distribution.unified.test_services")
    ids = sorted(test_ids(suite))
    missing = sorted(REQUIRED.difference(ids))
    start = time.monotonic()
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    summary = dict(digest=pin, tests=result.testsRun, ids=ids, missing=missing, failures=len(result.failures),
                   errors=len(result.errors), skipped=len(result.skipped),
                   expected_failures=len(result.expectedFailures),
                   unexpected_successes=len(result.unexpectedSuccesses),
                   elapsed_ms=round((time.monotonic() - start) * 1000))
    print(json.dumps(summary, sort_keys=True))
    return 0 if (not missing and result.testsRun == len(set(ids)) and result.wasSuccessful()
                 and not result.skipped and not result.expectedFailures) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("ticket")
    actions.add_parser("light").add_argument("digest")
    args = parser.parse_args()
    if args.action == "ticket":
        print(json.dumps(ticket(), sort_keys=True))
    else:
        import tempfile
        with tempfile.TemporaryDirectory() as cache:
            sys.pycache_prefix = cache
            sys.exit(light(args.digest))
