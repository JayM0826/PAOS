"""No external service or credential reads. / 不访问外部服务，不读取真实凭据。"""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

from . import credential, test_resident_query


_HOST = "llmapi.paratera.com"
_MODEL = "Qwen3.7-Plus"


class Lease(unittest.TestCase):
    def test_once_even_if_failed(self):
        for error in (None, TimeoutError()):
            with self.subTest(error=error):
                lease = credential._Lease()
                fetch = Mock(return_value="synthetic", side_effect=error)
                if error is None:
                    self.assertEqual(lease.take(_HOST, _MODEL, fetch), "synthetic")
                else:
                    with self.assertRaises(TimeoutError):
                        lease.take(_HOST, _MODEL, fetch)
                with self.assertRaises(ValueError):
                    lease.take(_HOST, _MODEL, fetch)
                fetch.assert_called_once_with()
                self.assertNotIn("synthetic", vars(lease).values())
                self.assertNotIn(fetch, vars(lease).values())

    def test_scope_or_revocation(self):
        fetch = Mock()
        for host, model in (("other.invalid", _MODEL), (_HOST, "other"), (_HOST, _MODEL)):
            lease = credential._Lease()
            if (host, model) == (_HOST, _MODEL):
                lease.revoke()
            with self.assertRaises(ValueError):
                lease.take(host, model, fetch)
        fetch.assert_not_called()

    def test_deadline_before_or_during_release(self):
        for before in (True, False):
            ticks = [0, 25_000_000_000] if before else [0, 1, 25_000_000_000]
            fetch = Mock(return_value="synthetic")
            with patch.object(credential.time, "monotonic_ns", side_effect=ticks):
                with self.assertRaises(ValueError):
                    credential._Lease().take(_HOST, _MODEL, fetch)
            self.assertEqual(fetch.call_count, int(not before))

    def test_revoked_during_fetch(self):
        lease = credential._Lease()

        def fetch():
            lease.revoke()
            return "synthetic"

        with self.assertRaises(ValueError):
            lease.take(_HOST, _MODEL, fetch)

    def test_fail_closed_before_network(self):
        with patch.object(credential, "_disable_dumps", side_effect=OSError("synthetic")), \
                patch.object(credential.resident_query, "_attempt") as request, \
                self.assertRaises(ValueError) as caught:
            credential.query()
        request.assert_not_called()
        self.assertIsNone(caught.exception.__context__)

    @unittest.skipUnless(sys.platform == "linux", "Linux guest only")
    def test_disable_dumps_in_disposable_child(self):
        import os
        from pathlib import Path

        command = ("import resource; from distribution.unified.credential import _disable_dumps;"
                   "_disable_dumps(); assert resource.getrlimit(resource.RLIMIT_CORE) == (0, 0)")
        subprocess.run([sys.executable, "-EsBu", "-c", command],
                       cwd=Path(__file__).resolve().parents[2], env={"PATH": os.defpath},
                       check=True, timeout=10)


class Child(unittest.TestCase):
    def setUp(self):
        self.disable = self.enterContext(patch.object(credential, "_disable_dumps"))
        self.channels = test_resident_query.GuestDocument()
        self.addCleanup(self.channels.doCleanups)
        self.channels.setUp()

    def test_one_fixed_request(self):
        self.assertEqual(credential.query(), credential.provider.Reply("system", 68, 1))
        self.disable.assert_called_once_with()
        self.channels.channel.sendall.assert_called_once_with(b"READY\n")
        self.channels.post.assert_called_once()

    def test_wrong_pin_blocks_release(self):
        self.channels.tls.getpeercert.return_value = b"other"
        with self.assertRaises(ValueError):
            credential.query()
        self.channels.channel.sendall.assert_not_called()
        self.channels.post.assert_not_called()

    def test_post_failure_redacted(self):
        self.channels.post.side_effect = TimeoutError("synthetic")
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output), self.assertRaises(ValueError) as caught:
            credential.query()
        self.assertIsNone(caught.exception.__context__)
        self.assertNotIn("synthetic", str(caught.exception))
        self.assertEqual(output.getvalue(), "")
        self.channels.post.assert_called_once()
