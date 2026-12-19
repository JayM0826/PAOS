"""CLI boundaries / 命令行边界。"""
import io
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from distribution.mesh import __main__ as cli


class Entrypoint(unittest.TestCase):
    def test_local_paths_and_arguments_are_private(self):
        marker = "PRIVATE_TEST_PATH"
        args = ["mesh", "--check", marker, marker, marker]
        for exc in (OSError(marker), ValueError(marker), subprocess.TimeoutExpired(marker, 1)):
            with self.subTest(kind=type(exc)), patch.object(sys, "argv", args), \
                    patch.object(sys, "stderr", new_callable=io.StringIO) as log, \
                    patch.object(cli, "verify", side_effect=exc):
                self.assertEqual(cli.main(), 1)
                self.assertEqual(log.getvalue(), f"FAIL mesh {type(exc).__name__}\n")

    def test_no_boot_if_output_is_occupied(self):
        with patch.object(cli.evidence, "prepare", side_effect=ValueError), \
                patch.object(cli.fleet, "run") as run, self.assertRaises(ValueError):
            try:
                cli.verify(*map(Path, ("images", "elf", "folder")), offline=False)
            finally:
                run.assert_not_called()

    def test_offline_cannot_launch_guests(self):
        with patch.object(cli.evidence, "check", return_value={}) as check, \
                patch.object(cli.fleet, "run") as run:
            self.assertEqual(cli.verify(*map(Path, ("images", "elf", "folder")), offline=True), {})
            check.assert_called_once()
            run.assert_not_called()

    def test_input_swap_rejects_save(self):
        with patch.object(cli.evidence, "prepare"), patch.object(cli.four, "inputs", side_effect=[1, 2]), \
                patch.object(cli.fleet, "run", return_value=([], {})), patch.object(cli.evidence, "save") as save:
            with self.assertRaises(cli.machines.Failure):
                cli.verify(*map(Path, ("images", "elf", "folder")), offline=False)
            save.assert_not_called()
