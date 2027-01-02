"""Check the pinned private DP1 candidate on Linux. / 核验固定版本的私有候选。"""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from distribution.preview import first_run, make_disk, release_check

VERSION = "dp1-rc.1"
ARCHIVE = "PAOS-Full-x86_64-" + VERSION + ".tar.gz"
SHA256 = "86342708c0d3eafa206734790f1f49ae93ab190d3deb4be00e36ee9ac650a52e"
BOOT = "d592b2f7e7787b0bc50291386b4586e4d92d12be7efd966d4a7500f9cb955260"
SOURCE = "657a9119b228f28daf4f920dc28c83868b163fee"


def check(path):
    if path.name != ARCHIVE:
        raise ValueError("unexpected candidate filename")
    with TemporaryDirectory() as tmp, path.open("rb") as stream:
        first_run.unpack(stream, Path(tmp), SHA256)
        root = Path(tmp) / "bundle"
        result = release_check.check(root, BOOT)
        make_disk.verify(root / "blank.img")
    return dict(result, version=VERSION, archive=ARCHIVE, sha256=SHA256,
                source_commit=SOURCE, pristine_check=True, signed=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    print(json.dumps(check(parser.parse_args().archive), sort_keys=True, indent=2))
