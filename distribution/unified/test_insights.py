"""Saved memory trend regressions. / 已保存内存趋势回归。"""
import unittest

from . import insights


def sample(number, desktop=320, edge=180, low=(False, False)):
    winner = "equal" if desktop == edge else "desktop" if desktop > edge else "edge"
    return dict(number=number, desktop_mib=desktop, edge_mib=edge, winner=winner,
                desktop_low=low[0], edge_low=low[1])


class SavedTrends(unittest.TestCase):
    def render(self, rows):
        original = [row.copy() for row in rows]
        result = insights.lines(rows)
        self.assertIs(type(result), tuple)
        self.assertTrue(1 <= len(result) <= 5)
        for line in result:
            self.assertTrue(line.isascii() and line.isprintable() and 1 <= len(line) <= 42, line)
        self.assertEqual(result, insights.lines(rows))
        self.assertEqual(rows, original)
        return result

    def test_empty_and_single_have_no_delta(self):
        self.assertIn("No saved reports", self.render([])[0])
        view = self.render([sample(512, 768, 0, (False, True))])
        self.assertIn("no trend", view[0])
        self.assertEqual(view[1:3], ("Desktop 768 MiB  Low 0/1", "Edge 0 MiB  Low 1/1"))
        self.assertEqual(view[3], "Last report low on Edge")

    def test_full_window_uses_endpoints_and_counts_all_alerts(self):
        rows = [sample(505, 768, 100, (False, True))]
        rows.extend(sample(i, 200, 200) for i in range(506, 512))
        rows.append(sample(512, 100, 768, (True, False)))
        view = self.render(rows)
        self.assertIn("505 to 512", view[0])
        self.assertEqual(view[1:4], ("Desktop 768 to 100 MiB (-668)  Low 1/8",
                                    "Edge 100 to 768 MiB (+668)  Low 1/8",
                                    "Last report low on Desktop"))
        self.assertIn("Check memory use", view[4])

    def test_past_alerts_are_distinct_from_last(self):
        rows = [sample(1, 1, 0, (True, True)), sample(2)]
        self.assertIn("Desktop and Edge", self.render(rows[:1])[3])
        view = self.render(rows)
        self.assertIn("No low memory", view[3])
        self.assertIn("earlier alerts", view[4])

    def test_rounded_ties_do_not_imply_equal_kib(self):
        for winner in ("desktop", "edge", "equal"):
            view = self.render([sample(1, 200, 200), dict(sample(2, 200, 200), winner=winner)])
            self.assertEqual(view[1], "Desktop 200 to 200 MiB (0)  Low 0/2")
            self.assertIn("Open Files", view[4])

    def reject(self, rows):
        for function in (insights.validate, insights.lines):
            with self.subTest(rows=rows, function=function), self.assertRaises(ValueError):
                function(rows)

    def test_malformed_windows(self):
        for rows in (None, {}, (), [None], [sample(i) for i in range(1, 10)],
                     [sample(2), sample(2)], [sample(2), sample(1)], [sample(1), sample(3)]):
            self.reject(rows)

    def test_malformed_or_private_fields(self):
        row = sample(1)
        for key in row:
            short = row.copy()
            del short[key]
            self.reject([short])
        for key in ("summary_en", "summary_zh", "notification", "extra"):
            self.reject([dict(row, **{key: "private"}), sample(2)])
        for key, values in (
                ("number", (True, 0, 513, 1.0)),
                ("winner", ([], "edge", "equal", "other")),
                ("desktop_mib", (True, -1, 769, 320.0)),
                ("edge_mib", (False, -1, 769, "180")),
                ("desktop_low", (1, None)),
                ("edge_low", (0, "false"))):
            for value in values:
                self.reject([dict(row, **{key: value})])


if __name__ == "__main__":
    unittest.main()
