"""Exercise the guest service across fresh TLS socket pairs, with no IP listeners.
只在本地套接字对上建立新 TLS 会话，验证派发边界，不监听 IP 端口。
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
import socket
import ssl
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from distribution.fabric import enroll, service, trust


class ServiceNetworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        cls.domain = Path(stack.enter_context(TemporaryDirectory()))
        cls.other = Path(stack.enter_context(TemporaryDirectory()))
        for root in (cls.domain, cls.other):
            enroll.provision(root, approve=True)

    def setUp(self):
        self.endpoint = self.enterContext(patch.object(service, "endpoint"))
        self.enterContext(patch.object(service, "Discovery", side_effect=lambda role: Mock()))
        self.enterContext(patch.object(service, "Trust", side_effect=lambda role:
                                       trust.Trust(role, self.domain / role)))
        self.enterContext(patch.object(service, "log"))
        self.nodes = {}
        for role in ("desktop", "edge", "server"):
            self.endpoint.return_value = Mock()
            node = service.Service(role)
            self.addCleanup(node.close)
            node.directory.peers.return_value = set(service.IPS) - {role}
            self.nodes[role] = node
        self.desktop = self.nodes["desktop"]

    def exchange(self, peer, action, request, handler, expected, *, errors=None):
        """Replace only the network edge. The actual guest code handles auth and dispatch.
        仅替换网络边界。认证及业务派发走实际来宾路径。
        """
        remote = self.nodes[peer]
        with ExitStack() as stack:
            left, right = socket.socketpair()
            stack.enter_context(left)
            stack.enter_context(right)
            # Already connected. Check the intended target and present an expected source.
            # 已连接的套接字对。核对目标地址，向服务端提供预期源地址。
            connect = stack.enter_context(patch.object(socket.socket, "connect"))
            self.endpoint.return_value = left
            remote.listener.accept.return_value = (right, (service.IPS["desktop"], 55000))
            validate = Mock(side_effect=lambda reply: self.assertEqual(reply, expected))
            with ThreadPoolExecutor(max_workers=1) as pool:
                task = pool.submit(remote.serve, action, handler)
                if errors is None:
                    self.assertEqual(self.desktop.call(peer, action, request, validate), expected)
                    task.result(timeout=8)
                    validate.assert_called_once_with(expected)
                    handler.assert_called_once_with(request)
                else:
                    with self.assertRaises(errors[0]):
                        self.desktop.call(peer, action, request, validate)
                    with self.assertRaises(errors[1]):
                        task.result(timeout=8)
                    validate.assert_not_called()
                    handler.assert_not_called()
            connect.assert_called_once_with((service.IPS[peer], service.PORT))

    def test_discovered_address_cannot_replace_enrolled_identity(self):
        remote = self.nodes["server"]
        remote.trust = trust.Trust("server", self.other / "server")
        self.exchange("server", "probe", "PROBE 1", Mock(), None,
                      errors=(ssl.SSLCertVerificationError, OSError))
        # No dispatch happened on either endpoint. A genuinely paired server still works.
        # 两端均未派发。更换为原登记的服务端后，首次调用仍有效。
        remote.trust = trust.Trust("server", self.domain / "server")
        self.exchange("server", "probe", "PROBE 1", Mock(return_value="READY 1"), "READY 1")

    def test_expiry_between_admission_and_dispatch(self):
        client = self.desktop.trust.client

        def expire(*args):
            channel = client(*args)
            self.desktop.deadline = 0
            return channel

        with patch.object(self.desktop.trust, "client", side_effect=expire):
            self.exchange("server", "probe", "PROBE 1", Mock(), None,
                          errors=(PermissionError, (EOFError, ConnectionError, ssl.SSLError)))

    def test_expiry_at_receiver_blocks_the_handler(self):
        receive = service.receive

        def expire(*args):
            text = receive(*args)
            if text == "PROBE 1":
                self.nodes["server"].deadline = 0
            return text

        with patch.object(service, "receive", side_effect=expire):
            self.exchange("server", "probe", "PROBE 1", Mock(), None,
                          errors=((EOFError, ConnectionError, ssl.SSLError), PermissionError))

    def test_link_loss_rejoin_and_terminal_revocation(self):
        self.exchange("server", "probe", "PROBE 1", Mock(return_value="READY 1"), "READY 1")
        self.desktop.directory.peers.return_value = {"edge"}
        sample = "SAMPLE 1 10000 3000"
        self.exchange("edge", "sample", "READ 1", Mock(return_value=sample), sample)
        self.endpoint.reset_mock()
        with self.assertRaises(PermissionError):
            self.desktop.call("server", "classify", sample, self.fail)
        self.endpoint.assert_not_called()
        self.desktop.directory.peers.return_value = {"server", "edge"}
        result = "RESULT 1 NORMAL"
        self.exchange("server", "classify", sample, Mock(return_value=result), result)
        self.desktop.revoke("edge")
        self.desktop.directory.peers.return_value = set()
        self.assertEqual(self.desktop.tick(), set())
        self.desktop.directory.peers.return_value = {"edge"}
        self.assertEqual(self.desktop.tick(), {"edge"})
        self.endpoint.reset_mock()
        with self.assertRaises(PermissionError):
            self.desktop.call("edge", "display", result, self.fail)
        self.endpoint.assert_not_called()


if __name__ == "__main__":
    unittest.main()
