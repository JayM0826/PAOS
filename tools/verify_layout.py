#!/usr/bin/env python3
"""Static repository integrity checks, not Rust compilation or security proof."""
import json
import re
from pathlib import Path
import tomllib

root = Path(__file__).resolve().parents[1]
contract = json.loads((root / "spec/contract.json").read_text(encoding="utf-8"))
cts = json.loads((root / "spec/tests/acceptance.json").read_text(encoding="utf-8"))["cases"]
assert contract["version"] == "0.5.0-draft" and len(contract["requirements"]) == 105
assert len(cts) == 118 and all(case["status"] == "not_run" for case in cts)
manifest = tomllib.loads((root / "Cargo.toml").read_text(encoding="utf-8"))
for member in manifest["workspace"]["members"]:
    p = root / member / "Cargo.toml"
    m = tomllib.loads(p.read_text(encoding="utf-8"))
    assert m["package"]["name"] == Path(member).name
    assert any((p.parent / "src" / name).is_file() for name in ("lib.rs", "main.rs"))
    for dep, detail in m.get("dependencies", {}).items():
        if isinstance(detail, dict) and detail.get("workspace"):
            assert dep in manifest["workspace"]["dependencies"], (member,dep)
for name, dep in manifest["workspace"]["dependencies"].items():
    if isinstance(dep,dict) and "path" in dep:
        assert (root / dep["path"] / "Cargo.toml").is_file(), name
includes = 0
for path in (root / "crates").rglob("*.rs"):
    for include in re.findall(r'include_str!\s*\(\s*"([^"]+)"\s*\)', path.read_text(encoding="utf-8")):
        assert (path.parent / include).resolve().is_file(), (path,include)
        includes += 1
assert includes >= 4
for version in ('0.3','0.4','0.5'):
    for lang in ('en','zh'):
        assert (root/f'spec/{lang}/PAOS-Architecture-v{version}-{lang}.md').is_file()
for pattern in ('*.pptx','*.db','*.sqlite','*.sqlite3'):
    assert not any(p.relative_to(root).parts[0] not in {'.git','.paos','target','.venv'} for p in root.rglob(pattern)), pattern
print(f"PASS layout: {len(manifest['workspace']['members'])} workspace manifests, {includes} include paths, bilingual specs, {len(cts)} CTS not_run, no private BP/binaries/databases")
