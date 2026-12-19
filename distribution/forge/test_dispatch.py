"""CLI with a simulated builder. No guest or build script runs.
模拟构建环境检查命令行，不启动来宾或执行构建脚本。
"""
from contextlib import nullcontext, redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from distribution.forge import __main__ as dispatch
from distribution.forge.test_record import firmware


REVISION = "a9" * 20
MICRO = ("micro", "mps2-an385", "indicator", "none")
OMIT = ("--omit", "diagnostics")


def selectors(row):
    profile, target, role, ui = row
    return ["--profile", profile, "--target", target, "--role", role, "--ui", ui]


class Dispatch(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.out = root / "selected files"
        self.out.mkdir()
        self.scratch = root / "scratch"
        self.scratch.mkdir()
        self.enterContext(patch.object(dispatch, "ROOT", Path("/src")))
        self.enterContext(patch.object(dispatch.sys, "platform", "linux"))
        self.system = self.enterContext(patch.object(dispatch, "os"))
        self.system.geteuid.return_value = 1000
        self.system.uname.return_value = SimpleNamespace(machine="x86_64")
        self.system.environ = {"GITHUB_SHA": REVISION}
        self.temp = self.enterContext(patch.object(dispatch.tempfile, "TemporaryDirectory",
                                                   return_value=nullcontext(str(self.scratch))))
        self.run = self.enterContext(patch.object(dispatch.subprocess, "run"))

    def invoke(self, argv, *, reject=False):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            if reject:
                with self.assertRaises(SystemExit) as raised:
                    dispatch.main(argv)
                self.assertEqual(raised.exception.code, 2)
                self.assertFalse(out.getvalue())
                self.assertTrue(err.getvalue())
                return
            dispatch.main(argv)
        return json.loads(out.getvalue())

    def args(self, command="build", row=MICRO, revision=REVISION):
        return [command, str(self.out), "--revision", revision, *selectors(row)]

    def test_list_and_plan_do_not_build(self):
        self.assertEqual(len(self.invoke(["list"])), 5)
        plan = self.invoke(["plan", *selectors(MICRO), *OMIT])
        self.assertEqual(plan["components"], ["indicator"])
        self.assertEqual(plan["conformance"], "unverified")
        self.run.assert_not_called()

    def test_reject_before_build_or_verification(self):
        with patch.object(dispatch, "build") as build, patch.object(dispatch.record, "verify") as verify:
            for command in ("build", "verify"):
                args = self.args(command)
                invalid = [args[:-2], args[:-1] + ["panel"], args + ["--omit", "revocation"],
                           args + ["--omit", "indicator"], args + [*OMIT, *OMIT],
                           args + [*OMIT, "--omit", "unknown"], args[:-2] + ["--u", "none"],
                           self.args(command, ("full", "qemu-x86_64", "server", "none")) + list(OMIT)]
                invalid += [args + args[i:i+2] for i in range(2, len(args), 2)]
                invalid += [self.args(command, revision=r)
                            for r in (REVISION.upper(), REVISION[:-1], REVISION + "\n", "z" * 40)]
                for case in invalid:
                    with self.subTest(argv=case):
                        self.invoke(case, reject=True)
            build.assert_not_called()
            verify.assert_not_called()
        self.assertEqual(list(self.out.iterdir()), [])

    def test_wrong_builder_or_revision_never_stages_files(self):
        self.invoke(self.args(revision="b" * 40), reject=True)
        for guard in (patch.object(self.system, "environ", {}),
                      patch.object(self.system.geteuid, "return_value", 0),
                      patch.object(self.system.uname.return_value, "machine", "aarch64"),
                      patch.object(dispatch.sys, "platform", "win32"),
                      patch.object(dispatch, "ROOT", self.scratch)):
            with guard:
                self.invoke(self.args(), reject=True)
        self.temp.assert_not_called()
        self.run.assert_not_called()
        self.assertEqual(list(self.out.iterdir()), [])

    def test_unsafe_or_occupied_output_preserved(self):
        for path in (Path("relative"), self.out / "missing", self.out / ".." / self.out.name):
            self.invoke(["build", str(path), *self.args()[2:]], reject=True)
        if os.name == "posix":
            loop = self.out.parent / "loop"
            loop.symlink_to(loop)
            self.invoke(["build", str(loop), *self.args()[2:]], reject=True)
        for name in (".keep", "build.json", "indicator.elf"):
            existing = self.out / name
            existing.write_bytes(b"keep")
            self.invoke(self.args(), reject=True)
            self.assertEqual(list(self.out.iterdir()), [existing])
            self.assertEqual(existing.read_bytes(), b"keep")
            existing.unlink()
        self.temp.assert_not_called()
        self.run.assert_not_called()

    def test_fixed_commands_and_failure_before_publication(self):
        cli = "/inputs/paos"
        rows = [
            (MICRO, (), "indicator", []),
            (MICRO, OMIT, "indicator", ["--omit-diagnostics"]),
            (("full", "x86_64-pc", "desktop", "panel"), (), "pc", [cli]),
            (("full", "qemu-x86_64", "desktop", "panel"), (), "constellation", [cli, "--role", "desktop"]),
            (("full", "qemu-x86_64", "server", "none"), (), "constellation", [cli, "--role", "server"]),
            (("edge", "qemu-x86_64", "collector", "none"), (), "constellation", [cli, "--role", "edge"]),
        ]
        self.run.side_effect = subprocess.CalledProcessError(1, ["bash"])
        for row, options, group, flags in rows:
            with self.subTest(row=row, options=options):
                self.run.reset_mock()
                self.invoke([*self.args(row=row), *options], reject=True)
                self.run.assert_called_once()
                args, kw = self.run.call_args
                self.assertEqual(args, (["bash", f"distribution/{group}/build.sh",
                                         str(self.scratch), *flags],))
                self.assertEqual(kw["cwd"], Path("/src"))
                self.assertEqual(kw["stdin"], subprocess.DEVNULL)
                self.assertTrue(kw["check"])
                self.assertFalse(kw.get("shell"))
                self.assertEqual(list(self.out.iterdir()), [])

    def test_no_overwrite_even_if_file_appears_during_build(self):
        target = self.out / "indicator.elf"
        (self.scratch / target.name).write_bytes(firmware(True))
        self.run.side_effect = lambda *args, **kwargs: target.write_bytes(b"keep")
        self.invoke(self.args(), reject=True)
        self.assertEqual(list(self.out.iterdir()), [target])
        self.assertEqual(target.read_bytes(), b"keep")

    def test_verify_requires_independent_revision_and_selection(self):
        (self.scratch / "indicator.elf").write_bytes(firmware(False))
        (self.scratch / "staging.log").write_bytes(b"private")
        result = self.invoke([*self.args(), *OMIT])
        self.assertEqual(result["revision"], REVISION)
        self.assertEqual(result["plan"]["components"], ["indicator"])
        before = {p.name: p.read_bytes() for p in self.out.iterdir()}
        self.assertEqual(set(before), {"indicator.elf", "build.json"})
        self.assertEqual(json.loads(before["build.json"]), result)
        with patch.object(self.system, "environ", {}):
            self.assertEqual(self.invoke([*self.args("verify"), *OMIT]), result)
            self.invoke([*self.args("verify", revision="b" * 40), *OMIT], reject=True)
            self.invoke(self.args("verify"), reject=True)
        self.assertEqual({p.name: p.read_bytes() for p in self.out.iterdir()}, before)
        self.run.assert_called_once()
