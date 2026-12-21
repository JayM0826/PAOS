"""Edge link transitions with in-memory stand-ins. / 仅使用内存对象测试 Edge 连接状态。"""
import unittest
from unittest.mock import Mock

from .link_state import BUDGET, EdgeLink, State


class Channel:
    fd = 7

    def fileno(self):
        return self.fd


def connected(link):
    channel = Channel()
    link.authenticate(link.discover(), channel)
    return channel


class Links(unittest.TestCase):
    def setUp(self):
        self.link = EdgeLink(completed=0, blocked=False)
        self.live = Mock(return_value=True)

    def test_one_write_per_commit_and_new_channel_per_task(self):
        link = self.link
        first = connected(link)
        write = link.authorize(first, 1, self.live)
        self.assertEqual(link.state, State.AUTHORIZED)
        self.assertEqual(self.live.call_count, 1)
        self.assertRaises(PermissionError, link.commit, first, 1)
        self.assertIsNone(write())
        self.assertEqual(self.live.call_count, 2)
        self.assertEqual(link.state, State.DISPATCHED)
        self.assertEqual(link.completed, 0)
        self.assertRaises(PermissionError, write)
        link.commit(first, 1)
        self.assertEqual(link.completed, 1)
        self.assertEqual(link.state, State.OFFLINE)
        self.assertRaises(PermissionError, link.commit, first, 1)
        second = connected(link)  # Reused descriptor, different socket. / 同编号新对象。
        next_write = link.authorize(second, 2, self.live)
        self.assertRaises(PermissionError, write)
        next_write()
        self.assertRaises(PermissionError, link.commit, first, 2)
        link.commit(second, 2)
        self.assertEqual(link.completed, 2)
        self.assertEqual(self.live.call_count, 4)

    def test_candidate_and_expired_handshake_cannot_dispatch(self):
        link = self.link
        self.assertRaises(PermissionError, link.authorize, None, 1, self.live)
        stale = link.discover()
        self.assertRaises(PermissionError, link.discover)
        self.assertRaises(PermissionError, link.authorize, stale, 1, self.live)
        link.disconnect()
        current = link.discover()
        late = Channel()
        self.assertRaises(PermissionError, link.authenticate, stale, late)
        self.assertEqual(link.state, State.DISCOVERED)
        self.assertRaises(PermissionError, link.authenticate, current, late)
        self.assertEqual(link.state, State.OFFLINE)
        self.live.assert_not_called()

    def test_handshake_rechecks_live_attempt_after_fileno(self):
        for operation in ("revoke", "disconnect", "rediscover"):
            for failure in (False, True):
                with self.subTest(operation=operation, failure=failure):
                    link = EdgeLink(completed=0, blocked=False)
                    attempt = link.discover()
                    reopened = []

                    def interrupt():
                        if operation == "revoke":
                            link.revoke()
                        else:
                            link.disconnect()
                            if operation == "rediscover":
                                reopened.append(link.discover())
                        if failure:
                            raise OSError("lost")
                        return 7

                    stale = Channel()
                    stale.fileno = Mock(side_effect=interrupt)
                    self.assertRaises(PermissionError, link.authenticate, attempt, stale)
                    self.assertRaises(PermissionError, link.authorize, stale, 1, self.live)
                    self.live.assert_not_called()
                    if operation == "rediscover":
                        self.assertEqual(link.state, State.DISCOVERED)
                        link.authenticate(reopened[0], Channel())
                    else:
                        expected = State.REVOKED if operation == "revoke" else State.OFFLINE
                        self.assertEqual(link.state, expected)

    def test_nested_handshake_cannot_consume_same_attempt(self):
        attempt = self.link.discover()
        outer = Channel()
        inner = Channel()

        def nested():
            self.assertRaises(PermissionError, self.link.authenticate, attempt, inner)
            return 7

        outer.fileno = nested
        self.link.authenticate(attempt, outer)
        self.assertRaises(PermissionError, self.link.authorize, inner, 1, self.live)
        self.link.authorize(outer, 1, self.live)()

    def test_revocation_in_fileno_during_grant_or_final_use(self):
        for late in (True, False):
            link = EdgeLink(completed=0, blocked=False)
            channel = connected(link)
            if late:
                check = link.authorize(channel, 1, self.live)

            def revoke():
                link.revoke()
                return 7

            channel.fileno = revoke
            if late:
                self.assertRaises(PermissionError, check)
            else:
                self.assertRaises(PermissionError, link.authorize, channel, 1, self.live)
            self.assertEqual(link.state, State.REVOKED)

    def test_disconnect_before_claim_needs_fresh_admission(self):
        link = self.link
        old = connected(link)
        link.disconnect()
        self.assertRaises(PermissionError, link.authorize, old, 1, self.live)
        self.assertRaises(PermissionError, link.authenticate, link.discover(), old)
        fresh = connected(link)
        self.assertRaises(PermissionError, link.authorize, old, 1, self.live)
        self.live.assert_not_called()
        link.authorize(fresh, 1, self.live)()
        link.commit(fresh, 1)

    def test_revocation_terminal_from_every_live_phase(self):
        for phase in range(5):
            with self.subTest(phase=phase):
                link = EdgeLink(completed=0, blocked=False)
                channel = Channel()
                if phase >= 1:
                    token = link.discover()
                if phase >= 2:
                    link.authenticate(token, channel)
                if phase >= 3:
                    write = link.authorize(channel, 1, self.live)
                if phase >= 4:
                    write()
                link.revoke()
                link.disconnect()
                self.assertEqual(link.state, State.REVOKED)
                self.assertRaises(PermissionError, link.discover)
                self.assertRaises(PermissionError, link.authorize, channel, 1, self.live)
                self.assertRaises(PermissionError, link.commit, channel, 1)
                if phase >= 3:
                    self.assertRaises(PermissionError, write)

    def test_disconnect_after_claim_or_write_blocks_even_new_handshakes(self):
        for dispatched in (False, True):
            link = EdgeLink(completed=2, blocked=False)
            channel = connected(link)
            write = link.authorize(channel, 3, self.live)
            if dispatched:
                write()
            link.disconnect()
            link.disconnect()
            self.assertRaises(PermissionError, write)
            self.assertRaises(PermissionError, link.commit, channel, 3)
            self.assertRaises(PermissionError, link.discover)
            self.assertEqual((link.state, link.completed), (State.BLOCKED, 2))

    def test_failed_claim_before_authorization_stays_blocked(self):
        for blocked in (True, None, 0):
            link = EdgeLink(completed=0, blocked=False)
            channel = connected(link)
            link.disconnect(blocked=blocked)
            link.disconnect(blocked=False)
            self.assertEqual(link.state, State.BLOCKED)
            self.assertRaises(PermissionError, link.authorize, channel, 1, self.live)
            self.assertRaises(PermissionError, link.discover)
        self.live.assert_not_called()

    def test_revalidation_denial_never_resurrects_old_authorization(self):
        for denied in (None, False, 1, "allow"):
            link = EdgeLink(completed=0, blocked=False)
            check = Mock(side_effect=[True, denied, True])
            write = link.authorize(connected(link), 1, check)
            self.assertRaises(PermissionError, write)
            self.assertRaises(PermissionError, write)
            self.assertEqual(link.state, State.BLOCKED)
            self.assertEqual(check.call_count, 2)

    def test_interruption_during_check_cannot_restore_access(self):
        for interruption, terminal in (("disconnect", State.BLOCKED), ("revoke", State.REVOKED)):
            for late in (False, True):
                link = EdgeLink(completed=0, blocked=False)

                def interrupt():
                    self.assertEqual(link.state, State.CHECKING)
                    getattr(link, interruption)()
                    return True

                check = Mock(return_value=True) if late else interrupt
                with self.assertRaises(PermissionError):
                    write = link.authorize(connected(link), 1, check)
                    check.side_effect = interrupt
                    write()
                self.assertEqual(link.state, terminal)

    def test_initial_denial_or_missing_check_blocks_dispatch(self):
        for check in (None, True, lambda: 1, lambda: False):
            link = EdgeLink(completed=0, blocked=False)
            self.assertRaises(PermissionError, link.authorize, connected(link), 1, check)
            self.assertEqual(link.state, State.BLOCKED)

    def test_authority_failure_does_not_retry(self):
        for failure in ([OSError()], [True, OSError()]):
            link = EdgeLink(completed=0, blocked=False)
            check = Mock(side_effect=failure)
            with self.assertRaises(OSError):
                link.authorize(connected(link), 1, check)()
            self.assertEqual(link.state, State.BLOCKED)
            self.assertRaises(PermissionError, link.discover)

    def test_invalid_or_closed_channels(self):
        for invalid in (None, 7, object(), Channel()):
            if isinstance(invalid, Channel):
                invalid.fd = -1
            self.assertRaises(PermissionError, self.link.authenticate, self.link.discover(), invalid)
            self.assertEqual(self.link.state, State.OFFLINE)
        channel = connected(self.link)
        write = self.link.authorize(channel, 1, self.live)
        channel.fd = -1
        self.assertRaises(PermissionError, write)
        self.assertEqual(self.link.state, State.BLOCKED)

    def test_sequence_bound_to_restored_receipts(self):
        for number in (False, True, 3.0, "3", 0, 1, 2, 4):
            for at_commit in (False, True):
                link = EdgeLink(completed=2, blocked=False)
                channel = connected(link)
                if at_commit:
                    link.authorize(channel, 3, self.live)()
                    self.assertRaises(PermissionError, link.commit, channel, number)
                else:
                    self.assertRaises(PermissionError, link.authorize, channel, number, self.live)
                self.assertEqual((link.completed, link.state), (2, State.BLOCKED))

    def test_restore_block_and_exhaustion(self):
        for count, blocked in ((True, False), (-1, False), (BUDGET + 1, False), (0, 0)):
            self.assertRaises(PermissionError, EdgeLink, completed=count, blocked=blocked)
        for count, blocked in ((0, True), (BUDGET, False)):
            link = EdgeLink(completed=count, blocked=blocked)
            link.disconnect()
            self.assertRaises(PermissionError, link.discover)
        link = EdgeLink(completed=BUDGET - 1, blocked=False)
        channel = connected(link)
        link.authorize(channel, BUDGET, self.live)()
        link.commit(channel, BUDGET)
        self.assertEqual(link.state, State.BLOCKED)
        self.assertRaises(PermissionError, link.discover)
