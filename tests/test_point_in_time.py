"""Artificial software fixtures only; no empirical market evidence."""
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
import unittest

from ict_statistical_edge.point_in_time import Feature, Observation, SeriesKey, asof_history, feature_vector

STAMP = datetime(2026, 1, 9, 20, tzinfo=timezone.utc)
KEY = SeriesKey("fixture", "000001", "tff", "futures_only", "dealer")
HASH = "a" * 64


def observation(day=date(2026, 1, 6), available=STAMP, revision=HASH, value=10):
    return Observation(KEY, day, STAMP, available, revision, HASH, (("x", value),))


class PointInTimeTests(unittest.TestCase):
    def history(self, rows, stamp=STAMP, **kwargs):
        return asof_history(rows, KEY, stamp, max_age=kwargs.get("max_age", timedelta(days=14)))

    def test_exact_publication_boundary_and_no_backdating(self):
        row = observation()
        self.assertEqual(self.history([row], STAMP - timedelta(microseconds=1)), ())
        self.assertEqual(self.history([row]), (row,))

    def test_later_revision_cannot_change_earlier_signal(self):
        original = observation()
        revision = replace(original, available_at=STAMP + timedelta(days=1), revision="b" * 64, values=(("x", 99),))
        self.assertEqual(self.history([original, revision]), (original,))
        self.assertEqual(self.history([revision, original], STAMP + timedelta(days=1)), (revision,))

    def test_old_date_revision_does_not_displace_newer_observation(self):
        old = observation()
        new = replace(old, observation_date=date(2026, 1, 13), published_at=None, available_at=STAMP + timedelta(days=7))
        revision = replace(old, available_at=STAMP + timedelta(days=8), revision="c" * 64)
        self.assertEqual(self.history([new, old, revision], STAMP + timedelta(days=8)), (revision, new))

    def test_same_timestamp_revisions_are_rejected(self):
        for rows in ([observation(), observation()], [observation(), observation(revision="b" * 64)]):
            with self.assertRaisesRegex(ValueError, "ambiguous"):
                self.history(rows)

    def test_scope_group_source_and_family_are_never_mixed(self):
        row = observation()
        for field, value in (("family", "legacy"), ("scope", "combined"), ("group", "asset_manager"), ("source", "other")):
            other = replace(row, key=replace(KEY, **{field: value}))
            self.assertEqual(self.history([row, other]), (row,))

    def test_old_observation_does_not_become_fresh_on_new_receipt(self):
        old = observation(day=date(2025, 1, 1))
        self.assertEqual(self.history([old]), ())

    def test_invalid_time_metadata_and_nonfinite_values(self):
        for kwargs in ({"available_at": STAMP.replace(tzinfo=None)}, {"published_at": STAMP + timedelta(seconds=1)},
                       {"values": (("x", float("nan")),)}, {"values": (("x", True),)},
                       {"values": (("x", 1), ("x", 2))}, {"source_sha256": "missing"},
                       {"observation_date": date(2027, 1, 1)}, {"revision": "unknown"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                replace(observation(), **kwargs)
        with self.assertRaises(ValueError):
            self.history([observation()], max_age=timedelta(seconds=-1))

    def test_feature_contract_orders_inputs_and_blocks_missing_or_future_values(self):
        x = Feature("cot", "macro", 1.5, STAMP, HASH)
        y = Feature("range", "htf", 2, STAMP, HASH)
        self.assertEqual(feature_vector((y, x), ("cot", "range"), STAMP), (1.5, 2.0))
        for features, schema, signal in (((x,), ("cot", "range"), STAMP), ((x, x), ("cot",), STAMP),
                                        ((x, y), ("cot",), STAMP), ((x,), ("cot",), STAMP - timedelta(seconds=1))):
            with self.assertRaises(ValueError):
                feature_vector(features, schema, signal)
        with self.assertRaises(ValueError):
            replace(x, value=float("inf"))


if __name__ == "__main__":
    unittest.main()
