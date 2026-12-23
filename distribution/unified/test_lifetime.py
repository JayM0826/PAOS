"""Synthetic UTC seconds only. / 仅使用合成 UTC 整秒。"""
from dataclasses import FrozenInstanceError
import unittest

from . import lifetime as life


NOW = 1_800_000_000
ROLES = ("ca", "desktop", "edge")


def windows():
    return {role: (NOW, NOW + 86400) for role in ROLES}


def check(validity, *, mode="endurance", now=NOW, previous=NOW, task_seconds=0):
    return life.preflight(mode, validity, now=now, previous=previous, task_seconds=task_seconds)


class Lifetime(unittest.TestCase):
    def test_strict_openssl_utc_dates(self):
        raw = b"notBefore=1970-01-01 00:00:01Z\nnotAfter=9999-12-31 23:59:59Z\n"
        self.assertEqual(life.certificate_dates(raw), (1, 253402300799))
        for bad in (None, raw.decode(), raw[:-1], raw + b"\n", raw + raw,
                    raw.replace(b"notAfter", b"notBefore"), raw.replace(b"Z", b"+00:00"),
                    raw.replace(b"01Z", b"00Z"), raw.replace(b"01Z", b"60Z"),
                    raw.replace(b"1970-01-01", b"2025-02-29"),
                    raw.replace(b"9999-12-31 23:59:59", b"1970-01-01 00:00:01")):
            with self.subTest(raw=bad), self.assertRaises(life.LifetimeError):
                life.certificate_dates(bad)

    def denied(self, validity, **kwargs):
        with self.assertRaises(life.LifetimeError) as error:
            check(validity, **kwargs)
        self.assertNotIsInstance(error.exception, life.RenewalRequired)

    def test_launch_floor_and_endurance_margin(self):
        for mode in ("once", "smoke", "reconnect"):
            self.assertEqual(life.required_seconds(mode), 28800)
        self.assertEqual(life.required_seconds("endurance"), 28800 + 120 + 900 + 60)
        self.assertEqual(life.required_seconds("once", task_seconds=40000), 41080)
        self.assertEqual(life.required_seconds("endurance", task_seconds=40000), 69880)

    def test_shortest_credential_and_exclusive_end(self):
        for role in ROLES:
            for mode, required in (("once", 28800), ("endurance", 29880)):
                with self.subTest(role=role, mode=mode):
                    valid = windows()
                    for delta in (-1, 0, 1):
                        valid[role] = (NOW, NOW + required + delta)
                        if delta <= 0:
                            with self.assertRaises(life.RenewalRequired) as denied:
                                check(valid, mode=mode)
                            self.assertEqual(denied.exception.budget.surplus_seconds, delta)
                        else:
                            result = check(valid, mode=mode)
                            self.assertEqual(result.expires_at, NOW + required + 1)
                            self.assertEqual(result.remaining_seconds, required + 1)
                            self.assertEqual(result.required_seconds, required)
                            self.assertEqual(result.surplus_seconds, 1)

    def test_old_eight_hour_check_does_not_cover_full_endurance(self):
        for seconds in (28801, 29701, 29880):
            valid = dict(windows(), edge=(NOW, NOW + seconds))
            check(valid, mode="smoke")
            self.assertRaises(life.RenewalRequired, check, valid)

    def test_persistent_task_and_new_proposal_recomputed(self):
        valid = dict(windows(), ca=(NOW, NOW + 30000))
        self.assertEqual(check(valid, task_seconds=119).surplus_seconds, 1)
        self.assertRaises(life.RenewalRequired, check, valid, task_seconds=120)
        # A proposed replacement must cover all three windows and the new clock.
        # 候选凭据须按新时钟重新检查全部有效期。
        candidate = dict(valid, ca=(NOW + 1, NOW + 86400))
        self.denied(candidate)
        self.assertEqual(check(candidate, now=NOW + 1, task_seconds=120).surplus_seconds, 56399)
        self.assertRaises(life.RenewalRequired, check, valid, now=NOW + 120)

    def test_missing_unknown_and_malformed_credentials(self):
        valid = windows()
        for key in ROLES:
            self.denied({name: item for name, item in valid.items() if name != key})
            for bad in (None, (), (NOW,), (NOW, NOW, NOW), list(valid[key]), "expired",
                        (True, NOW + 86400), (NOW, False), (NOW, float("inf")),
                        (0, NOW + 86400), (NOW, 253402300800)):
                self.denied(dict(valid, **{key: bad}))
        for bad in (None, [], {}, dict(valid, server=valid["ca"]),
                    {"ca": valid["ca"], "desktop": valid["desktop"], 0: valid["edge"]}):
            self.denied(bad)

    def test_invalid_takes_precedence_over_any_renewal_hint(self):
        for role in ROLES:
            valid = {name: (NOW - 1, NOW + 1) for name in ROLES}
            for bounds in ((NOW - 1, NOW), (NOW - 2, NOW - 1), (NOW, NOW),
                           (NOW + 1, NOW + 86400), (NOW + 1, NOW - 1)):
                self.denied(dict(valid, **{role: bounds}))

    def test_invalid_clock_or_rollback(self):
        for bad in (None, True, "1800000000", 0, -1, float("nan"), NOW + 0.5, 253402300800):
            self.denied(windows(), now=bad)
            self.denied(windows(), previous=bad)
        self.denied(windows(), previous=NOW + 1)
        self.denied(windows(), now=NOW + 86400)
        self.denied({role: (NOW, 253402300799) for role in ROLES}, now=253402300790)

    def test_unrepresentable_renewal_is_a_clock_error(self):
        last = 253402300799
        valid = {role: (NOW, last) for role in ROLES}
        for mode in ("once", "endurance"):
            cutoff = last - life.required_seconds(mode)
            self.assertEqual(check(valid, mode=mode, now=cutoff - 1).surplus_seconds, 1)
            for now in (cutoff, cutoff + 1):
                self.denied(valid, mode=mode, now=now)

    def test_invalid_durations_and_modes(self):
        for bad in (None, False, -1, "1", 0.0, float("inf"), 253402300799, 10 ** 100):
            self.denied(windows(), task_seconds=bad)
        for bad in (None, [], 1, "ENDURANCE", "once ", "manual"):
            self.denied(windows(), mode=bad)

    def test_pure_and_immutable(self):
        original = windows()
        result = check(original)
        self.assertEqual(check(original), result)
        self.assertEqual(original, windows())
        with self.assertRaises(FrozenInstanceError):
            result.remaining_seconds = 0


if __name__ == "__main__":
    unittest.main()
