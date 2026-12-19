"""Host-only gateway and fault tests. / 仅测试宿主网关和故障路径。"""
from contextlib import ExitStack
import os
from pathlib import Path
import ssl
import subprocess
import unittest
from unittest.mock import patch

from distribution.mesh import secure
from distribution.mesh.secure import LinkError, Links


class GatewayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        cls.links = stack.enter_context(Links())

    def test_fresh_mutual_tls_for_each_direction_and_peer(self):
        with patch.object(secure, "_handshake", wraps=secure._handshake) as handshake:
            for peer in ("edge", "server-a", "server-b", "micro"):
                self.links.require(peer)
                for reverse, line in ((False, "X"), (True, " ~" + "a" * 125)):
                    self.assertEqual(self.links.exchange(peer, line, reverse=reverse), line)
                    client, server = handshake.call_args.args
                    self.assertTrue(client.context.check_hostname)
                    self.assertEqual(server.context.num_tickets, 0)
                    for end, name in ((client, peer), (server, "controller")):
                        self.assertEqual(end.version(), "TLSv1.3")
                        self.assertFalse(end.session_reused)
                        self.assertEqual(end.context.verify_mode, ssl.CERT_REQUIRED)
                        self.assertEqual(end.context.cert_store_stats()["x509_ca"], 1)
                        self.assertEqual(end.getpeercert(binary_form=True), self.links._pins[name])
            self.assertEqual(handshake.call_count, 8)

    def test_reject_malformed_input_before_handshake(self):
        class Alias(str):
            pass

        with patch.object(secure, "_handshake", side_effect=AssertionError):
            for line in ("", "x" * 128, "A\nB", "A\r", "A\t", "\0", "\x7f", "测",
                         b"OK", 1, True, None, Alias("X")):
                with self.subTest(line=line), self.assertRaises(LinkError):
                    self.links.exchange("edge", line)
            for reverse in (0, 1, "false", None):
                with self.subTest(reverse=reverse), self.assertRaises(LinkError):
                    self.links.exchange("edge", "X", reverse=reverse)
            for name in ("controller", "EDGE", "server", "../edge", [], Alias("edge")):
                with self.subTest(name=name), self.assertRaises(LinkError):
                    self.links.exchange(name, "X")

    def assert_no_delivery(self, links, peer):
        with patch.object(ssl.SSLObject, "write", side_effect=AssertionError):
            for reverse in (False, True):
                with self.assertRaises(LinkError):
                    links.exchange(peer, "READY " + peer.upper(), reverse=reverse)

    def test_same_ca_wrong_gateway_despite_replaced_pin_and_matching_message(self):
        with patch.dict(self.links._contexts, {"server-a": self.links._contexts["server-b"]}), \
                patch.dict(self.links._pins, {"server-a": self.links._pins["server-b"]}):
            self.assert_no_delivery(self.links, "server-a")

    def test_both_exact_pins_required_after_valid_handshake(self):
        for name in ("controller", "edge"):
            with self.subTest(name=name), patch.dict(self.links._pins, {name: self.links._pins["micro"]}):
                self.assert_no_delivery(self.links, "edge")

    def test_same_name_from_another_lab_is_untrusted(self):
        with Links() as other, patch.dict(self.links._contexts, {"edge": other._contexts["edge"]}), \
                patch.dict(self.links._pins, {"edge": other._pins["edge"]}):
            self.assert_no_delivery(self.links, "edge")

    def test_missing_trust_on_either_side_or_missing_client_certificate(self):
        for method, protocol in (("load_verify_locations", ssl.PROTOCOL_TLS_CLIENT),
                                 ("load_verify_locations", ssl.PROTOCOL_TLS_SERVER),
                                 ("load_cert_chain", ssl.PROTOCOL_TLS_CLIENT)):
            original = getattr(ssl.SSLContext, method)

            def omit_step(context, *args, **kwargs):
                if context.protocol != protocol:
                    original(context, *args, **kwargs)

            with self.subTest(method=method, protocol=protocol), \
                    patch.object(ssl.SSLContext, method, omit_step), Links() as links:
                self.assert_no_delivery(links, "micro")

    def test_lower_tls_version_rejected(self):
        with Links() as links:
            server = links._contexts["server-b"]
            server.minimum_version = server.maximum_version = ssl.TLSVersion.TLSv1_2
            self.assert_no_delivery(links, "server-b")

    def test_stalled_handshake_is_bounded(self):
        with patch.object(ssl.SSLObject, "do_handshake", side_effect=ssl.SSLWantReadError) as call:
            self.assert_no_delivery(self.links, "edge")
            self.assertLessEqual(call.call_count, 32)

    def test_truncated_and_extra_records_rejected(self):
        original = ssl.SSLObject.write

        def short(end, frame):
            return original(end, frame[:-1])

        def extra(end, frame):
            original(end, frame)
            return original(end, frame)

        for fault in (short, extra):
            with self.subTest(fault=fault), patch.object(ssl.SSLObject, "write", fault), \
                    self.assertRaises(LinkError):
                self.links.exchange("micro", "SHOW 1 LOW")


class LifecycleTests(unittest.TestCase):
    def test_revoke_close_and_no_reentry(self):
        links = Links()
        with self.assertRaises(LinkError):
            links.exchange("edge", "X")
        with links:
            links.exchange("edge", "READ 1")
            links.revoke("edge")
            for action in (links.require, links.revoke):
                with self.assertRaises(LinkError):
                    action("edge")
            for reverse in (False, True):
                with self.assertRaises(LinkError):
                    links.exchange("edge", "X", reverse=reverse)
            self.assertEqual(links.exchange("micro", "STOP"), "STOP")
        self.assertFalse(links._contexts or links._pins)
        with self.assertRaises(LinkError):
            links.exchange("micro", "STOP")
        with self.assertRaises(LinkError), links:
            self.fail("reopened")

    def test_temporary_credentials_removed_before_use(self):
        original = secure._provision

        def inspect(folder):
            if os.name == "posix":
                self.assertEqual(Path(folder).stat().st_mode & 0o777, 0o700)
            return original(folder)

        with patch.object(secure, "_provision", side_effect=inspect) as provision, Links() as links:
            self.assertFalse(Path(provision.call_args.args[0]).exists())
            self.assertTrue(all(ctx.keylog_filename is None for ctx in links._contexts.values()))

    def test_partial_setup_failure_removes_credentials_and_disables_links(self):
        links = Links()
        original = subprocess.run

        def fail_after_ca(command, **kwargs):
            if (Path(kwargs["cwd"]) / "ca.key").exists():
                raise subprocess.TimeoutExpired(command, 10)
            return original(command, **kwargs)

        with patch.object(subprocess, "run", side_effect=fail_after_ca) as run, \
                self.assertRaises(LinkError), links:
            self.fail("incomplete setup")
        self.assertEqual(run.call_count, 2)
        self.assertFalse(Path(run.call_args.kwargs["cwd"]).exists())
        self.assertFalse(links._contexts or links._pins)
        with self.assertRaises(LinkError):
            links.exchange("edge", "X")
