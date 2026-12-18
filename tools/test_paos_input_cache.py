"""Offline Cargo input checks / 离线检查 Cargo 缓存输入。No Cargo, network or CI credentials."""

from hashlib import sha256
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

if __package__:
    from . import paos_input_cache as cache
else:
    import paos_input_cache as cache


TARGET = "x86_64-unknown-linux-gnu"
REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"
INDEX = "index.crates.io-1949cf8c6b5b557f"
ARCHIVE = "sample-1.2.3.crate"
CONTENT = b"fixture archive\x00\xff"
DIGEST = sha256(CONTENT).hexdigest()


def lock(name="sample", version="1.2.3", source=REGISTRY, checksum=DIGEST):
    return f"""version = 4
[[package]]
name = "local-package"
version = "0.1.0"
[[package]]
name = "{name}"
version = "{version}"
source = "{source}"
checksum = "{checksum}"
"""


class CargoInputs(unittest.TestCase):
    def setUp(self):
        temp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.home = temp / "cargo-home"
        self.home.mkdir()
        self.inputs = self.home / "registry/cache"
        self.index = self.inputs / INDEX
        self.archive = self.index / ARCHIVE
        self.expected = {ARCHIVE: DIGEST}
        self.root = temp / "project"
        self.root.mkdir()
        self.lockfile = self.root / "Cargo.lock"
        self.lockfile.write_text(lock(), encoding="utf-8")

    def test_cold_restore_partial_hit_and_repeat_verification(self):
        self.assertEqual(cache.verify(self.home, self.expected), 0)
        self.assertFalse(self.inputs.exists())
        self.index.mkdir(parents=True)
        with self.assertRaises(RuntimeError):
            cache.verify(self.home, self.expected, require_inputs=True)
        self.archive.write_bytes(CONTENT)
        # Fetching for a single target can leave unrelated locked packages absent.
        expected = self.expected | {"another-2.0.0.crate": "0" * 64}
        self.assertEqual(cache.verify(self.home, expected, require_inputs=True), 1)
        self.archive.write_bytes(CONTENT[::-1])
        with self.assertRaises(RuntimeError):
            cache.verify(self.home, expected)

    def test_reject_unexpected_entries_even_alongside_a_valid_archive(self):
        self.index.mkdir(parents=True)
        self.archive.write_bytes(CONTENT)
        for extra in (self.inputs / ARCHIVE, self.inputs / "foreign" / ARCHIVE,
                      self.index / "nested" / ARCHIVE, self.index / "sample-0.9.0.crate",
                      self.index / ".credentials", self.index / "metadata.json"):
            with self.subTest(path=extra.relative_to(self.inputs)):
                extra.parent.mkdir(exist_ok=True)
                extra.write_bytes(CONTENT)
                with self.assertRaises(RuntimeError):
                    cache.verify(self.home, self.expected)
                extra.unlink()
                if extra.parent not in (self.inputs, self.index):
                    extra.parent.rmdir()
        self.assertEqual(cache.verify(self.home, self.expected), 1)

    def test_hard_link_is_not_an_independent_archive(self):
        self.index.mkdir(parents=True)
        original = self.root / ARCHIVE
        original.write_bytes(CONTENT)
        self.archive.hardlink_to(original)
        with self.assertRaises(RuntimeError):
            cache.verify(self.home, self.expected)
        self.assertEqual(original.read_bytes(), CONTENT)

    def test_malformed_layout_is_not_a_cold_cache(self):
        for path in (Path("relative"), self.home / ".." / self.home.name):
            with self.subTest(home=path), self.assertRaises(RuntimeError):
                cache.verify(path, self.expected)
        self.inputs.mkdir(parents=True)
        other = self.inputs / "other-registry"
        other.mkdir()
        with self.assertRaises(RuntimeError):
            cache.verify(self.home, self.expected)
        other.rmdir()
        self.index.write_bytes(CONTENT)
        with self.assertRaises(RuntimeError):
            cache.verify(self.home, self.expected)

    def test_windows_reparse_points_in_existing_tree(self):
        # Exercise Windows attributes even on CI hosts without link privileges.
        self.index.mkdir(parents=True)
        self.archive.write_bytes(CONTENT)
        lstat = Path.lstat

        def with_reparse_point(path):
            info = lstat(path)
            if path == marked:
                return SimpleNamespace(st_mode=info.st_mode, st_nlink=info.st_nlink,
                                       st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)
            return info

        for marked in (self.home, self.inputs.parent, self.index, self.archive, self.lockfile):
            with self.subTest(component=marked.name), patch.object(Path, "lstat", with_reparse_point):
                with self.assertRaises(RuntimeError):
                    if marked == self.lockfile:
                        cache.load_locks(self.root)
                    else:
                        cache.verify(self.home, self.expected)

    def test_reject_links_to_valid_inputs_and_dangling_link(self):
        real = self.root / "other/registry/cache" / INDEX
        real.mkdir(parents=True)
        (real / ARCHIVE).write_bytes(CONTENT)
        for path, target in ((self.inputs.parent, real.parent.parent),
                             (self.inputs, real.parent), (self.index, real),
                             (self.archive, real / ARCHIVE), (self.archive, real / "absent")):
            path.parent.mkdir(exist_ok=True)
            try:
                path.symlink_to(target, target_is_directory=target.is_dir())
            except OSError as error:
                if getattr(error, "winerror", None) == 1314:
                    self.skipTest("Windows symlink creation privilege unavailable")
                raise
            with self.subTest(path=path.name, target=target.name):
                with self.assertRaises(RuntimeError):
                    cache.verify(self.home, self.expected)
            path.unlink()

    def test_legacy_inputs_are_opt_in_and_cannot_override_a_checksum(self):
        legacy = self.root / "legacy-pilot/Cargo.lock"
        legacy.parent.mkdir()
        legacy.write_text(lock(name="legacy"), encoding="utf-8")
        self.assertEqual(cache.load_locks(self.root), self.expected)
        self.assertEqual(cache.load_locks(self.root, legacy=True),
                         self.expected | {"legacy-1.2.3.crate": DIGEST})
        legacy.write_text(lock(), encoding="utf-8")
        self.assertEqual(cache.load_locks(self.root, legacy=True), self.expected)
        legacy.write_text(lock(checksum="0" * 64), encoding="utf-8")
        with self.assertRaises(RuntimeError):
            cache.load_locks(self.root, legacy=True)

    def test_reject_untrusted_sources_invalid_checksums_and_paths(self):
        for data in (lock(source="registry+https://example.invalid/other"),
                     lock(source="git+https://example.invalid/repo"), lock(checksum="x" * 64),
                     lock(checksum=DIGEST[:-1]), lock(checksum=DIGEST.upper()),
                     lock(name="../sample"), lock(version="1/2/3"),
                     lock() + "[[package]]" + lock().rsplit("[[package]]", 1)[1],
                     lock().split("checksum")[0], "version = 4\n"):
            with self.subTest(lock=data):
                self.lockfile.write_text(data, encoding="utf-8")
                with self.assertRaises(RuntimeError):
                    cache.load_locks(self.root)

    def install_helper(self):
        tools = self.root / "tools"
        tools.mkdir()
        script = tools / "paos_input_cache.py"
        shutil.copyfile(cache.__file__, script)
        (self.root / "rust-toolchain.toml").write_text(
            '[toolchain]\nchannel = "1.100.1"\n', encoding="utf-8")
        return script

    def test_key_tracks_target_toolchain_validator_and_selected_locks(self):
        script = self.install_helper()
        legacy = self.root / "legacy-pilot/Cargo.lock"
        legacy.parent.mkdir()
        legacy.write_text(lock(name="legacy"), encoding="utf-8")
        key = cache.cache_key(self.root, TARGET)
        self.assertRegex(key, rf"^paos-public-crates-v1-{TARGET}-main-[a-f0-9]{{64}}$")
        prior = cache.cache_key(self.root, TARGET, legacy=True)
        self.assertNotEqual(key, prior)
        legacy.write_text(lock(name="other"), encoding="utf-8")
        self.assertNotEqual(cache.cache_key(self.root, TARGET, legacy=True), prior)
        self.assertEqual(cache.cache_key(self.root, TARGET), key)
        self.assertNotEqual(cache.cache_key(self.root, "aarch64-unknown-linux-gnu"), key)
        self.assertNotEqual(cache.cache_key(self.root, TARGET, toolchain_digest="1" * 64),
                            cache.cache_key(self.root, TARGET, toolchain_digest="2" * 64))
        script.write_bytes(script.read_bytes() + b"\n# changed validator\n")
        changed = cache.cache_key(self.root, TARGET)
        self.assertNotEqual(changed, key)
        self.lockfile.write_text(lock(name="other"), encoding="utf-8")
        revised = cache.cache_key(self.root, TARGET)
        self.assertNotEqual(revised, changed)
        (self.root / "rust-toolchain.toml").write_text(
            '[toolchain]\nchannel = "1.100.2"\n', encoding="utf-8")
        self.assertNotEqual(cache.cache_key(self.root, TARGET), revised)

    def test_workflow_cli_checks_actual_lock_and_rejects_bad_inputs(self):
        script = self.install_helper()

        def run(*args):
            env = {"CARGO_HOME": str(self.home)}
            if "SYSTEMROOT" in os.environ:
                env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
            return subprocess.run([sys.executable, "-I", "-B", str(script), *args],
                                  cwd=self.home, env=env, capture_output=True, timeout=15)

        result = run("key", "--target", TARGET, "--toolchain-digest", DIGEST)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.decode("ascii").splitlines(), [
            cache.cache_key(self.root, TARGET, toolchain_digest=DIGEST)])
        for args in (("--target", TARGET + "\nextra=1"),
                     ("--target", TARGET, "--toolchain-digest", "short"),
                     ("--target", TARGET, "--unknown=private-marker")):
            result = run("key", *args)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, b"")
            self.assertNotIn(args[-1].encode(), result.stderr)
            self.assertNotIn(str(self.root).encode(), result.stderr)
        self.assertEqual(run("verify").returncode, 0)
        self.assertNotEqual(run("verify", "--require-inputs").returncode, 0)
        self.index.mkdir(parents=True)
        self.archive.write_bytes(CONTENT)
        self.assertEqual(run("verify", "--require-inputs").returncode, 0)
        self.archive.write_bytes(b"tampered")
        self.assertNotEqual(run("verify").returncode, 0)
        self.archive.unlink()
        legacy = self.root / "legacy-pilot/Cargo.lock"
        legacy.parent.mkdir()
        legacy.write_text(lock(name="legacy"), encoding="utf-8")
        (self.index / "legacy-1.2.3.crate").write_bytes(CONTENT)
        self.assertNotEqual(run("verify", "--require-inputs").returncode, 0)
        self.assertEqual(run("verify", "--require-inputs", "--legacy").returncode, 0)


if __name__ == "__main__":
    unittest.main()
