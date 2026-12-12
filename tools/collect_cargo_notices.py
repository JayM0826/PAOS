"""Collect registry package notices for a PAOS Linux pilot archive."""

import argparse
import json
from pathlib import Path
import shutil
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    arguments = parser.parse_args()
    arguments.output.mkdir(parents=True, exist_ok=True)
    packages = json.load(sys.stdin)["packages"]
    inventory = []
    for package in sorted(packages, key=lambda item: (item["name"], item["version"])):
        if not (package["source"] or "").startswith("registry+"):
            continue
        name = package["name"]
        version = package["version"]
        inventory.append(f"{name} {version}: {package['license'] or package['license_file']}")
        source = Path(package["manifest_path"]).parent
        destination = arguments.output / f"{name}-{version}"
        for file in source.rglob("*"):
            if file.is_file() and (
                file.name.upper().startswith(("LICENSE", "COPYING", "NOTICE", "COPYRIGHT"))
                or file.relative_to(source).as_posix() == package["license_file"]
            ):
                target = destination / file.relative_to(source)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(file, target)
    (arguments.output / "CARGO-PACKAGES.txt").write_text(
        "\n".join(inventory) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
