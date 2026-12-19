"""Batch 25 · WP-033B/053A/060 · ADR-029. Offline lab fixtures, no guest or inference.
第 25 批双架构归档与评分交叉回归。使用合成预测，不证明实际启动、模型评分或来源。
"""

import json
import unittest

import rating_replay
import route_audit
import test_route_audit


ARCHES = ("x86_64", "aarch64")
BOTH = {"compact": True, "context": True}


def predictions():
    # Fixed answers independent of the archived scores. / 不从回执反推答案。
    labels = {
        "compact": ("system", "unknown", "task", "unknown", "unknown", "task"),
        "context": ("system", "service", "unknown", "system", "service", "task"),
    }
    return [dict(profile=profile, text=text, label=answer)
            for profile, answers in labels.items()
            for (text, _), answer in zip(rating_replay.STATUS_V1, answers, strict=True)]


def compare_decision(reply, rows, available):
    # Bind only policy fields. Guest dispatch is real in the protocol, whereas
    # offline replay always dispatches zero times. / 离线复算不派发用户请求。
    args = rows, reply["operation"], reply["budget_kib"], available
    expected = rating_replay.replay(*args)
    shared = ("standard", "compact_score", "context_score", "selected", "reason", "charge")
    claims = {k: reply[k] for k in shared if k in reply}
    return rating_replay.verify(expected | claims, *args)


def change_scores(logs, score):
    """Rewrite all eligible decisions together so per-boot comparisons alone cannot detect it."""
    prefix = test_route_audit.PREFIX
    for path in logs:
        lines = path.read_text(encoding="ascii").splitlines()
        for i, line in enumerate(lines):
            if line.startswith(prefix):
                value = json.loads(line[len(prefix):])
                if value["reason"] == "ELIGIBLE":
                    lines[i] = prefix + json.dumps(dict(value, context_score=score))
        path.write_bytes("\n".join(lines).encode("ascii"))


class LiveRegression(unittest.TestCase):
    def archive(self, arch):
        fixture = test_route_audit.RouteAuditTest()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.prepare(arch)
        self.assertEqual(route_audit.audit(arch, fixture.root)["arch"], arch)
        return fixture

    def test_standard_precise_and_limited_agree_with_independent_answers(self):
        for arch in ARCHES:
            for path in self.archive(arch).logs:
                with self.subTest(arch=arch, boot=path.name):
                    replies = route_audit.boot_routes(path)
                    choices = [compare_decision(r, predictions(), BOTH) for r in replies]
                    self.assertEqual([d["selected"] for d in choices],
                                     ["compact", None, "context", "context"])
                    self.assertEqual([d["dispatches"] for d in choices], [0, 0, 0, 0])
                    self.assertEqual([r["dispatches"] for r in replies], [1, 0, 1, 1])
                    self.assertEqual(choices[1]["reason"], "NO_MATCH")

    def test_coordinated_rescore_preserves_winner_but_conflicts_with_predictions(self):
        for arch in ARCHES:
            fixture = self.archive(arch)
            change_scores(fixture.logs, 66)
            # Internally consistent on both boots, but the independent answers still score 83.
            self.assertEqual(route_audit.audit(arch, fixture.root)["precise_selected"], "context")
            for path in fixture.logs:
                for reply in route_audit.boot_routes(path)[2:]:
                    with self.subTest(arch=arch, boot=path.name), self.assertRaises(ValueError):
                        compare_decision(reply, predictions(), BOTH)

    def test_no_precise_dispatch_when_context_disappears_or_loses_eligibility(self):
        for arch in ARCHES:
            fixture = self.archive(arch)
            standard, _, precise, _ = route_audit.boot_routes(fixture.logs[0])
            degraded = predictions()
            for row in degraded:
                if row["profile"] == "context" and row["label"] == "service":
                    row["label"] = "unknown"
            for rows, available in [(predictions(), dict(BOTH, context=False)), (degraded, BOTH)]:
                with self.subTest(arch=arch, available=available):
                    normal = rating_replay.replay(rows, standard["operation"], standard["budget_kib"], available)
                    self.assertEqual(normal["selected"], "compact")
                    refusal = rating_replay.replay(rows, precise["operation"], precise["budget_kib"], available)
                    self.assertEqual((refusal["reason"], refusal["selected"], refusal["dispatches"]),
                                     ("NO_MATCH", None, 0))
                    with self.assertRaises(ValueError):
                        compare_decision(precise, rows, available)
            change_scores(fixture.logs, 50)
            with self.assertRaises(RuntimeError):
                route_audit.audit(arch, fixture.root)

    def test_resumed_boot_from_another_valid_rating_history_is_rejected(self):
        for arch in ARCHES:
            original, other = self.archive(arch), self.archive(arch)
            change_scores(other.logs, 66)
            self.assertEqual(route_audit.audit(arch, other.root)["context_score"], 66)
            original.logs[1].write_bytes(other.logs[1].read_bytes())
            with self.assertRaisesRegex(RuntimeError, "route changed across boots"):
                route_audit.audit(arch, original.root)

    def test_cross_architecture_body_splice_even_with_matching_header_and_routes(self):
        for arch, foreign in zip(ARCHES, reversed(ARCHES)):
            local, donor = self.archive(arch), self.archive(foreign)
            resumed = local.logs[1]
            header = resumed.read_bytes().splitlines()[:5]
            body = donor.logs[1].read_bytes().splitlines()[5:]
            resumed.write_bytes(b"\n".join(header + body))
            self.assertEqual(route_audit.boot_routes(local.logs[0]), route_audit.boot_routes(resumed))
            with self.assertRaises(RuntimeError):
                route_audit.audit(arch, local.root)


if __name__ == "__main__":
    unittest.main()
