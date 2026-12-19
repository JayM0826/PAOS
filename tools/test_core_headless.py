"""Local Cargo boundary checks / 基于真实锁文件和清单的无界面构建边界测试。"""

from pathlib import Path
import shutil
import tempfile
import unittest

if __package__:
    from . import verify_core_headless as guard
else:
    import verify_core_headless as guard


class Headless(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        for path in guard.inputs(guard.ROOT):
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(guard.ROOT / path, self.root / path)

    def test_real_workspace_keeps_data_but_omits_external_assets(self):
        path = self.root / "applications" / "unrelated" / "page.html"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"presentation")
        selected = guard.inputs(self.root)
        self.assertNotIn(path.relative_to(self.root), selected)
        for item in ("Cargo.toml", "Cargo.lock", *guard.DATA):
            self.assertIn(Path(item), selected)

    def test_hidden_reverse_edge(self):
        # Aliasing and target gating cannot hide an upward dependency.
        # 改名或限定目标平台不能掩盖逆向依赖。
        with (self.root / "crates/paos-core/Cargo.toml").open("a") as stream:
            stream.write('\n[target."cfg(windows)".build-dependencies]\n'
                         'render = { package = "paos-cli", path = "../paos-cli" }\n')
        with self.assertRaisesRegex(ValueError, "unexpected local dependency"):
            guard.inputs(self.root)

    def test_unreviewed_workspace_frontend(self):
        root = self.root / "Cargo.toml"
        root.write_text(root.read_text().replace("members = [", 'members = ["new",'))
        with root.open("a") as stream:
            stream.write('\n[workspace.dependencies.display]\npackage = "unknown"\npath = "new"\n')
        (self.root / "new").mkdir()
        (self.root / "new/Cargo.toml").write_text('[package]\nname="unknown"\nversion="1.0.0"\n')
        with (self.root / "Cargo.lock").open("a") as stream:
            stream.write('\n[[package]]\nname="unknown"\nversion="1.0.0"\n')
        with (self.root / "crates/paos-cli/Cargo.toml").open("a") as stream:
            stream.write('\n[dependencies.display]\nworkspace = true\n')
        with self.assertRaisesRegex(ValueError, "unexpected local dependency"):
            guard.inputs(self.root)

    def test_lock_only_edge(self):
        path = self.root / "Cargo.lock"
        text = path.read_text()
        start = text.index("dependencies = [", text.index('name = "paos-core"'))
        path.write_text(text[:start] + text[start:].replace("[", '["paos-cli",', 1))
        with self.assertRaisesRegex(ValueError, "lock edges differ"):
            guard.inputs(self.root)

    def test_stale_inherited_version(self):
        path = self.root / "Cargo.toml"
        data = path.read_text()
        start = data.index("version =", data.index("[workspace.package]"))
        path.write_text(data[:start] + 'version = "0.0.0-stale"' + data[data.index("\n", start):])
        with self.assertRaisesRegex(ValueError, "lock version differs"):
            guard.inputs(self.root)

    def test_embedded_asset_and_build_script(self):
        core = self.root / "crates/paos-core"
        for name, error in (("src/unnamed.data", "source asset"), ("build.rs", "generation")):
            with self.subTest(path=name):
                (core / name).touch()
                with self.assertRaisesRegex(ValueError, error):
                    guard.inputs(self.root)
                (core / name).unlink()

    def test_output_must_be_empty(self):
        with self.assertRaisesRegex(ValueError, "absolute empty"):
            guard.build(self.root, self.root, [])
