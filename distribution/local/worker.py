"""Single-suite child for verify.py. / verify.py 的单套件子进程。"""

import json
import os
from pathlib import Path
import sys
import unittest

from distribution.local.verify import SUITES


class Result(unittest.TextTestResult):
    # Skips include individual subtests. They can outnumber test methods.
    # 跳过数包含子测试，可能多于测试方法数。
    exercised = False

    def addSuccess(self, test):
        self.exercised = True
        super().addSuccess(test)

    def addSubTest(self, test, subtest, err):
        self.exercised = True
        super().addSubTest(test, subtest, err)


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in SUITES:
        return 2
    target = Path(os.environ["TMPDIR"]) / "result.json"
    suite = unittest.TestLoader().discover(f"distribution/{sys.argv[1]}")
    result = unittest.TextTestRunner(resultclass=Result).run(suite)
    status = "passed" if result.wasSuccessful() else "failed"
    if result.wasSuccessful() and not (result.exercised or result.expectedFailures):
        status = "skipped" if result.skipped else "empty"
    with target.open("x", encoding="utf-8") as stream:
        json.dump(dict(tests=result.testsRun, skipped=len(result.skipped), status=status), stream)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
