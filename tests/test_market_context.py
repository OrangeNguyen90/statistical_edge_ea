"""Artificial OHLC fixtures only; algorithms, not trading evidence."""
from dataclasses import replace
from datetime import date, datetime, time, timedelta, timezone
import unittest

from ict_statistical_edge.data import Bar
from ict_statistical_edge.market_context import MonthlyBar, ipda_context, monthly_seasonality, relative_strength, session_anchor

BASE = datetime(2026, 1, 1, tzinfo=timezone.utc)


def bars(count=90, slope=1):
    return [Bar(BASE + timedelta(days=i), 100+i*slope, 102+i*slope, 99+i*slope,
                101+i*slope, 10, 1) for i in range(count)]


def months():
    return [MonthlyBar(datetime(year, 1, 1, tzinfo=timezone.utc), datetime(year, 2, 1, tzinfo=timezone.utc),
            datetime(year, 2, 1, tzinfo=timezone.utc), 100, 120, 90, 100+year-2020, "a"*64)
            for year in range(2021, 2026)]


class ContextTests(unittest.TestCase):
    def test_ipda_and_adr_arithmetic(self):
        result = ipda_context(bars(), BASE + timedelta(days=90))
        self.assertEqual(result["adr5"], 3)
        self.assertEqual(result["ranges"]["20"]["low"], 169)
        self.assertEqual(result["ranges"]["20"]["high"], 191)
        self.assertEqual(result["ranges"]["20"]["equilibrium"], 180)
        self.assertAlmostEqual(result["ranges"]["20"]["relative_position"], 21/22)

    def test_closed_boundary_and_future_price_poison_invariance(self):
        rows = bars()
        boundary = BASE + timedelta(days=80)
        expected = ipda_context(rows[:80], boundary)
        poison = replace(rows[80], open=float("nan"), high=float("nan"))
        self.assertEqual(ipda_context(rows[:80] + [poison], boundary), expected)
        self.assertEqual(ipda_context(rows[:80], boundary - timedelta(microseconds=1))["ranges"]["80"]["status"], "UNAVAILABLE")
        with self.assertRaises(ValueError):
            ipda_context(rows[:80] + [poison], boundary + timedelta(days=1))

    def test_gap_counts_staleness_and_duplicate_failure(self):
        rows = bars()
        result = ipda_context(rows[:75] + rows[76:], BASE + timedelta(days=90))
        self.assertEqual(result["ranges"]["20"]["irregular_intervals"], 1)
        stale = ipda_context(rows, BASE + timedelta(days=92))
        self.assertIsNone(stale["adr5"])
        with self.assertRaises(ValueError):
            ipda_context(rows[:10] + [rows[9]], BASE + timedelta(days=90))
        with self.assertRaises(ValueError):
            ipda_context(rows, BASE, windows=(True,))

    def test_relative_strength_sync_ties_and_exclusions(self):
        result = relative_strength({"A": bars(), "B": bars()}, BASE + timedelta(days=90))
        self.assertEqual([row["rank"] for row in result["ranking"]], [1, 1])
        result = relative_strength({"A": bars(), "B": bars()[:-1]}, BASE + timedelta(days=90))
        self.assertEqual(result["reason"], "unsynchronized_calendar")
        result = relative_strength({"A": bars(), "B": bars(3)}, BASE + timedelta(days=90))
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertIn("B", result["excluded"])

    def test_relative_strength_future_invariance_and_roc(self):
        rows = bars()
        boundary = BASE + timedelta(days=80)
        base = relative_strength({"A": rows[:80], "B": rows[:80]}, boundary, window=5)
        actual = relative_strength({"A": rows, "B": rows}, boundary, window=5)
        self.assertEqual(base, actual)
        self.assertAlmostEqual(actual["ranking"][0]["return"], 180/175 - 1)

    def test_monthly_statistics_and_reproducible_interval(self):
        result = monthly_seasonality(months(), BASE, month=1)
        self.assertAlmostEqual(result["mean_return"], 0.03)
        self.assertAlmostEqual(result["max_adverse_from_month_open"], -0.1)
        self.assertAlmostEqual(result["max_favorable_from_month_open"], 0.2)
        self.assertEqual(result["positive_frequency"], 1)
        self.assertEqual(result["downside_deviation_zero_target"], 0)
        self.assertEqual(result, monthly_seasonality(months(), BASE, month=1))

    def test_missing_year_current_year_and_late_vintage(self):
        rows = months()
        future = replace(rows[-1], start=BASE, end=datetime(2026, 2, 1, tzinfo=timezone.utc),
                         available_at=datetime(2026, 2, 1, tzinfo=timezone.utc))
        self.assertEqual(monthly_seasonality(rows, BASE, month=1), monthly_seasonality(rows + [future], BASE, month=1))
        missing = monthly_seasonality(rows[:-1], BASE, month=1)
        self.assertEqual(missing["missing_years"], [2025])
        revised = rows[:-1] + [replace(rows[-1], available_at=BASE + timedelta(days=1))]
        self.assertEqual(monthly_seasonality(revised, BASE, month=1)["status"], "UNAVAILABLE")
        with self.assertRaises(ValueError):
            monthly_seasonality(rows + [rows[-1]], BASE, month=1)

    def test_incomplete_month_and_nonfinite_inputs_reject(self):
        row = months()[0]
        for changes in ({"end": row.end - timedelta(days=1)}, {"available_at": row.end - timedelta(seconds=1)},
                        {"open": float("nan")}, {"low": -1}):
            with self.assertRaises(ValueError):
                replace(row, **changes)

    def test_session_timezone_dst_and_missing_anchor_semantics(self):
        summer = session_anchor(date(2026, 7, 1), time(0), "America/New_York")
        winter = session_anchor(date(2026, 1, 1), time(0), "America/New_York")
        self.assertEqual(summer.hour, 4)
        self.assertEqual(winter.hour, 5)
        for day, clock in ((date(2026, 3, 8), time(2, 30)), (date(2026, 11, 1), time(1, 30))):
            with self.assertRaises(ValueError):
                session_anchor(day, clock, "America/New_York")


if __name__ == "__main__":
    unittest.main()
