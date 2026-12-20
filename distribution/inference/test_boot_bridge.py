"""Host compatibility check against the boot policy. / 在宿主上核验启动系统的策略兼容性。"""

import argparse
import json
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from distribution.fabric import jobs, service
from distribution.pc.test_query import GCC, POLICY, compile_c
from . import demo, hardware, ratings


def _policy(exe, keys, frame):
    # The PC harness counts READ_MEMORY decisions. It never performs them.
    # PC 测试程序只统计 READ_MEMORY 决策，不执行读取。
    result = subprocess.run([exe, keys], input=frame, capture_output=True, env={}, cwd="/",
                            timeout=5, check=True)
    return result.stdout.decode("ascii").splitlines()


@unittest.skipUnless(sys.platform == "linux" and os.geteuid() != 0 and GCC,
                     "requires an unprivileged Linux lab with GCC")
class BootBoundary(unittest.TestCase):
    def test_loopback_label_has_no_service_authority(self):
        self.check_demo()

    def check_demo(self, cli=""):
        prompt, expected = ratings.CASES[0]
        self.assertEqual((prompt, expected), ("show memory usage", "system"))
        result = demo.run_demo(cli)
        self.assertEqual(result["fixture_calls"], 7)
        self.assertEqual(result["denied_calls"], 0)
        self.assertEqual(result["duplicate_calls"], 0)
        if cli:
            self.assertEqual(result["local"]["state"], "SETTLED")
            self.assertEqual(result["local"], result["online"])
        with TemporaryDirectory() as scratch:
            policy = compile_c(scratch, "pc-policy", POLICY)
            for source in (("online", "local") if cli else ("online",)):
                label = result[source]["label"]
                self.assertEqual(label, expected)
                # Even a following confirmation cannot turn a bare label into a route.
                # 单独的分类标签不能通过后续确认转化为路由。
                rejected = _policy(policy, "ay", label.encode("ascii"))
                self.assertIn("reason=invalid_route", rejected[0])
                self.assertIn("reason=no_request", rejected[1])
                self.assertEqual(rejected[-1], "calls=1 reads=0")
                edge = service.Budget("edge")
                with self.assertRaises(PermissionError):
                    edge.start("desktop", label)
                self.assertIsNone(edge.pending)
                self.assertEqual(edge.remaining, service.STEPS["edge"])
                for parse in (jobs.parse_sample, jobs.parse_result):
                    with self.assertRaises(ValueError):
                        parse(label)

            if cli:
                # Independent comparison with the complete frame parsed by Fabric's route.c.
                # 对照 Fabric 的 route.c 解析的完整 Rust 路由帧。
                hardware._executable(cli)
                self.assertTrue(hardware.admits(hardware.probe()))
                response = subprocess.run([cli, "route-standard"], input=prompt.encode().hex().encode("ascii"),
                                          cwd="/", env={}, capture_output=True, timeout=5, check=True)
                self.assertFalse(response.stderr)
                frame = response.stdout
                self.assertLessEqual(len(frame), 512)
                route = json.loads(frame)
                self.assertEqual(route["standard"], ratings.STANDARD)
                self.assertEqual(route["result"]["label"], expected)
                pending = _policy(policy, "a", frame)
                self.assertIn("status=suggest dispatch=1 grants=0", pending[0])
                self.assertEqual(pending[-1], "calls=1 reads=0")
                revoked = _policy(policy, "axy", frame)
                self.assertIn("reason=revoked", revoked[1])
                self.assertEqual(revoked[-1], "calls=1 reads=0")
                confirmed = _policy(policy, "ayy", frame)
                self.assertIn("reason=confirmed", confirmed[1])
                self.assertIn("reason=no_request", confirmed[2])
                self.assertEqual(confirmed[-1], "calls=1 reads=1")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--local-cli", required=True)
    args = parser.parse_args()
    if not args.local_cli or not GCC:
        parser.error("reviewed CLI and GCC required")
    BootBoundary().check_demo(args.local_cli)
    print("PASS status-v1 · HTTPS + Rust · label denied · revoked denied · confirmed once")
