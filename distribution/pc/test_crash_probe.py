"""Offline controls for the separate renderer fault image. / 独立故障镜像验收反例。"""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

if __package__:
    from . import crash_probe as crash
else:
    import crash_probe as crash


DEVICE = "PC DEVICE id=1 ms=7700 total=1254200 available=1005000"


def transcript(query=False):
    return (["PC EFI RAM 65536 uid=1101", "PC STORAGE BEGIN mounts=0 swap=0 state=tmpfs",
             "PC READY", "PC GUI", "PC HOME"]
            + (["PC READ count=1 source=/proc/meminfo"] if query else [])
            + ["PC TEST RENDER SIGBUS", "PC TEST REAP SIGBUS", "PC TEXT",
               DEVICE, "PC TEXT", DEVICE, "PC TEXT", "PC TASKS", "PC TEXT", "PC HOME",
               "PC STOP", "PC STORAGE END mounts=0 swap=0 state=tmpfs"])


class FaultProbe(unittest.TestCase):
    def test_both_variants_probe_without_manual_text_key(self):
        for query in (False, True):
            vm = Mock(mode="PC GUI")
            lines = transcript(query)
            vm.wait.side_effect = lines[5:-2]
            vm.lines.return_value = ["firmware"] + lines
            with patch.object(crash, "visual"), patch.object(crash, "source_evidence", return_value={}):
                result = crash.exercise(vm, query)
            self.assertEqual(result["sample"], crash.sample(DEVICE))
            self.assertEqual("".join(c.args[0] for c in vm.key.call_args_list), "1120")
            vm.shutdown.assert_called_once_with()
            self.assertEqual(vm.shot.call_count, 4)

    def test_require_both_signal_events_and_exact_navigation(self):
        for query in (False, True):
            lines = transcript(query)
            for i in range(len(lines)):
                with self.subTest(query=query, missing=i), self.assertRaises(RuntimeError):
                    crash.verify_log(lines[:i] + lines[i+1:], query)
            with self.assertRaises(RuntimeError):
                crash.verify_log(lines, not query)
            for bad in ("PC GUEST RETRY", "PC TEST REAP SIGSEGV", "PC GUI", "PC STOP"):
                changed = lines.copy()
                changed[changed.index("PC TEST REAP SIGBUS")] = bad
                with self.assertRaises(RuntimeError):
                    crash.verify_log(changed, query)
            lines[lines.index(DEVICE)] = DEVICE.replace("id=1", "id=2")
            with self.assertRaises(RuntimeError):
                crash.verify_log(lines, query)

    def test_only_fault_guest_can_differ(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        normal, probe = root / "main", root / "test"
        normal.mkdir()
        probe.mkdir()

        def write(path, rows):
            path.write_text("".join(f"{value}  {name}\n" for name, value in rows.items()), encoding="ascii")

        inputs = {"distribution/pc/ui.c": "0"*64}
        components = {"./bin/guest": "1"*64, "./bin/paos": "2"*64, "./init": "3"*64}
        fixture = Path(crash.__file__).with_name("crash_fixture.c")
        write(normal / "inputs.sha256", inputs)
        write(normal / "components.sha256", components)
        test_inputs = inputs | {crash.FIXTURE: crash.digest(fixture)}
        write(probe / "inputs.sha256", test_inputs)
        with patch.object(crash, "digest", return_value=crash.digest(fixture)):
            diff = components | {"./bin/guest": "4"*64}
            write(probe / "components.sha256", diff)
            self.assertFalse(crash.compare(normal, probe))
            for broken in (components, diff | {"./init": "5"*64}, diff | {"./extra": "6"*64}):
                write(probe / "components.sha256", broken)
                with self.assertRaises(RuntimeError):
                    crash.compare(normal, probe)
            write(probe / "components.sha256", diff)
            write(normal / "inputs.sha256", test_inputs)
            with self.assertRaises(RuntimeError):
                crash.compare(normal, probe)
