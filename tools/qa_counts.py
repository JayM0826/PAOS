"""Report actual Cargo coverage, including exclusions. / 汇总 Cargo 实际覆盖及遗漏。"""
import json
from pathlib import Path
import re
import sys


def summary(text, mode, status):
    rows = re.findall(r"^test result: (?:ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored;",
                      text, re.MULTILINE)
    passed, failed, ignored = (sum(int(row[i]) for row in rows) for i in range(3))
    omitted = re.findall(r"^test (.+?) \.\.\. ignored", text, re.MULTILINE)
    filters = re.findall(r"^test result: .*?; (\d+) filtered out;", text, re.MULTILINE)
    filtered = sum(map(int, filters))
    incomplete = len(filters) != len(rows) or len(omitted) != ignored
    excluded = ["paos-local"] if mode == "portable" else []
    verdict = "FAIL" if status or failed or not passed else "PARTIAL" if ignored or excluded or filtered or incomplete else "PASS"
    return dict(mode=mode, passed=passed, failed=failed, ignored=ignored,
                omitted=omitted, excluded=excluded, filtered=filtered, incomplete=incomplete, verdict=verdict, exit=status)


if __name__ == "__main__":
    result = summary(Path(sys.argv[1]).read_text(encoding="utf-8"), sys.argv[2], int(sys.argv[3]))
    print(json.dumps(result, sort_keys=True))
    sys.exit(result["exit"] or int(result["verdict"] == "FAIL"))
