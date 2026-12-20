"""Dispatch tests with a real local ledger and no live providers.
使用本地真实账本进行路由测试，不读取凭据，不连接服务或执行外部程序。
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from . import hardware, provider, ratings, runtime, schedule
from .budget import Ledger


NOW = 6000
GOOD = hardware.Hardware("Linux", "x86_64", 1, 65536)
LOW = hardware.Hardware("Linux", "x86_64", 1, 65535)


def entry(target):
    labels = tuple(label for _, label in ratings.CASES)
    return runtime.Entry(target, ratings.measure(target.config, target.revision, labels, NOW))


class LocalRoute(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.ledger = Ledger(str(Path(folder) / "ledger"), 500)
        self.local = runtime.Target("", "context", "r1", 0, 0, cli="/trusted/paos")
        self.cloud = runtime.Target("https://inference.example.org/v1/chat/completions",
                                    "demo", "r1", 1000, 2000)
        self.entries = (entry(self.local), entry(self.cloud))
        self.probe = self.enterContext(patch.object(hardware, "probe", return_value=GOOD))
        self.cpu = self.enterContext(patch.object(hardware, "classify_local", return_value="task"))
        self.online = self.enterContext(patch.object(provider, "classify",
                                                    return_value=provider.Reply("task", 48, 1)))
        self.key = Mock(return_value="synthetic")

    def policy(self, *, local=True, online=False, ranking="economy"):
        return schedule.Policy(execute=True, spend=online, local_opt_in=local,
                               transfers=(self.cloud.config,) if online else (),
                               minimum={"overall": 80}, cap=500, revision="p1", ranking=ranking)

    def route(self, token, policy):
        return runtime.dispatch(token, "show running tasks", lambda: self.entries, policy,
                                self.ledger, self.key, clock=lambda: NOW)

    def test_local_receipt_no_spending_no_credentials(self):
        result = self.route("cpu", self.policy)
        self.assertEqual((result.state, result.config, result.charge, result.label),
                         ("SETTLED", self.local.config, 0, "task"))
        self.assertEqual(self.ledger.state("cpu"), "SETTLED")
        self.assertEqual(self.ledger.remaining(), 500)
        self.cpu.assert_called_once_with(self.local.cli, "show running tasks")
        self.key.assert_not_called()
        self.online.assert_not_called()

    def test_no_opt_in_means_no_probe(self):
        result = self.route("disabled", lambda: self.policy(local=False))
        self.assertEqual(result.state, "DENIED")
        self.probe.assert_not_called()
        self.cpu.assert_not_called()
        self.key.assert_not_called()
        self.online.assert_not_called()

    def test_revoked_during_reservation_cannot_switch_destination(self):
        # A cloud alternative remains eligible but the reserved target was local.
        # 云端仍可选，原本预留的本机调用不可静默改投。
        policies = iter((self.policy(online=True), self.policy(local=False, online=True)))
        self.assertEqual(self.route("revoked", lambda: next(policies)).state, "DENIED")
        self.assertEqual(self.ledger.state("revoked"), "CANCELED")
        self.assertEqual(self.ledger.remaining(), 500)
        self.cpu.assert_not_called()
        self.key.assert_not_called()
        self.online.assert_not_called()

    def test_lost_capacity_before_start_cancels(self):
        # Drop capacity immediately after reserve, independent of probe count.
        # 预留后立即降低可用内存，不依赖探测次数。
        reserve = Ledger.reserve

        def drop(book, *args):
            reserve(book, *args)
            self.probe.return_value = LOW

        with patch.object(Ledger, "reserve", drop):
            self.assertEqual(self.route("low", self.policy).state, "DENIED")
        self.assertEqual(self.ledger.state("low"), "CANCELED")
        self.cpu.assert_not_called()
        self.online.assert_not_called()
        self.key.assert_not_called()

    def test_sensor_errors_do_not_block_approved_provider(self):
        for i, reading in enumerate((ValueError("unavailable"), OSError(), LOW,
                                     object.__new__(hardware.Hardware))):
            with self.subTest(index=i):
                if isinstance(reading, Exception):
                    self.probe.side_effect = reading
                else:
                    self.probe.side_effect = None
                    self.probe.return_value = reading
                self.key.reset_mock()
                self.online.reset_mock()
                result = self.route(f"online-{i}", lambda: self.policy(online=True))
                self.assertEqual((result.state, result.config, result.charge),
                                 ("SETTLED", self.cloud.config, 50))
                self.key.assert_called_once_with(self.cloud.config)
                self.online.assert_called_once()
        self.cpu.assert_not_called()

    def test_uncertain_local_result_never_requests_cloud_key(self):
        self.cpu.side_effect = ValueError("unavailable")
        policy = lambda: self.policy(online=True)
        self.assertEqual(self.route("once", policy).state, "UNCERTAIN")
        self.assertEqual(self.ledger.state("once"), "STARTED")
        self.assertEqual(self.route("once", policy).state, "DENIED")
        self.cpu.assert_called_once()
        self.online.assert_not_called()
        self.key.assert_not_called()


if __name__ == "__main__":
    unittest.main()
