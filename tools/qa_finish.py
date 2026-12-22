"""Finalize a single fresh virtual run. / 核对单次全新虚拟运行并写入完成标记。"""
import json
import os
from pathlib import Path
import re
import sys


def finish(job, commit, pin, mode):
    def read(name):
        return (job / name).read_text(encoding="utf-8")

    def require(ok):
        if not ok:
            raise ValueError("inconsistent run evidence")

    count = {"smoke": 2, "reconnect": 2, "endurance": 49}[mode]
    require(re.fullmatch("[0-9a-f]{40}", commit) and re.fullmatch("[0-9a-f]{64}", pin))
    require(all(read(key) == value + "\n" for key, value in
                (("commit", commit), ("pin", pin), ("mode", mode))))
    require(not os.path.lexists(job / "pair/pending") and not os.path.lexists(job / "PASS"))
    state = json.loads(read("pair/checkpoint.json"))
    rows = read("results.jsonl").splitlines()
    last = json.loads(rows[-1])
    require(last == json.loads(read("pair/launch-01/evidence.json")))
    require(state["build"] == last.get("build") == pin and last["mode"] == mode)
    for record in (state, last):
        for key, n in (("boots", 1), ("completed", count)):
            require(type(record[key]) is int and record[key] == n)
        require(record["allowed"] is (mode != "smoke"))
    require(last["tasks"] == last["reports"] == count)
    stamps = last["offsets_ms"]
    require(len(stamps) == count and stamps[0] == 0 and stamps[-1] == last["span_ms"])
    if mode == "endurance":
        require(stamps[-1] >= 28800000 and all(0 < b-a <= 720000 for a, b in zip(stamps, stamps[1:])))
        require([json.loads(row) for row in rows[:-1]] ==
                [dict(task=i, offset_ms=s) for i, s in enumerate(stamps, 1)])
    else:
        require(len(rows) == 1)
    # Stop on a broken output stream before publishing the marker.
    print(json.dumps({k: last[k] for k in ("mode", "tasks", "reports", "span_ms")}), flush=True)
    temp = job / ".pass.tmp"
    with temp.open("x", encoding="ascii") as stream:
        stream.write(f"{commit} {pin} {mode}\n")
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(job, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.replace(temp, job / "PASS")
        try:
            os.fsync(fd)
        except OSError:
            (job / "PASS").unlink()
            raise
    finally:
        os.close(fd)


if __name__ == "__main__":
    finish(Path(sys.argv[1]), *sys.argv[2:])
