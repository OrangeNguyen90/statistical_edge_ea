from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone
import unittest

from ict_statistical_edge.confluence import (
    ACTIVE, Zone, advance, combine, mapping, research_score, scan_frame, spatial,
)
from ict_statistical_edge.data import Bar


UTC = timezone.utc
T0 = datetime(2026, 1, 1, tzinfo=UTC)


def zone(name: str, lower: float, upper: float, *, kind: str = "FVG",
         direction: int = 1, tf: str = "M5", group: str | None = None) -> Zone:
    return Zone(name, tf, kind, direction, lower, upper, T0, T0 + timedelta(minutes=5),
                T0 + timedelta(minutes=5), T0 + timedelta(minutes=305), group or name)


class SpatialTests(unittest.TestCase):
    def test_nested_exact_point_and_proximity(self) -> None:
        self.assertEqual(spatial(((1., 5.), (2., 3.)), 1.).kind, "NESTED")
        exact = spatial(((1., 4.), (3., 6.)), 1.)
        self.assertEqual(exact.kind, "EXACT")
        self.assertAlmostEqual(exact.iou, 1 / 5)
        self.assertAlmostEqual(exact.coefficient, 1 / 3)
        self.assertEqual(spatial(((1., 2.), (2., 3.)), 1.).kind, "LEVEL")
        self.assertEqual(spatial(((1., 2.), (2.05, 3.)), 1.).kind, "PROXIMITY")
        self.assertEqual(spatial(((1., 2.), (2.11, 3.)), 1.).kind, "NONE")

    def test_triple_uses_global_intersection_not_connected_chain(self) -> None:
        chained = (zone("ob", 1., 2., kind="OB"), zone("fvg", 1.9, 3.),
                   zone("ote", 2.9, 4., kind="OTE"))
        found = combine(chained, 1., T0 + timedelta(minutes=10))
        self.assertFalse(any(len(item.members) == 3 for item in found))
        self.assertTrue(all(item.geometry.kind != "NONE" for item in found))

    def test_event_group_count_discloses_shared_source(self) -> None:
        items = (zone("a", 1., 3., group="same"), zone("b", 2., 4., kind="OB", group="same"))
        result = combine(items, 1., T0 + timedelta(minutes=10))
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].source_event_groups, 1)


class LifecycleTests(unittest.TestCase):
    def test_touch_partial_full_then_invalidation(self) -> None:
        z = zone("z", 1., 2.)
        start = T0 + timedelta(minutes=10)
        touch = Bar(start, 2.1, 2.2, 2., 2.1, 1, 1.)
        z = advance(z, touch, start + timedelta(minutes=5))
        self.assertEqual(z.state, "TOUCHED")
        self.assertEqual(z.depth, 0.)
        self.assertEqual(z.touches, 1)
        partial_time = start + timedelta(minutes=5)
        partial = Bar(partial_time, 2.1, 2.2, 1.5, 1.6, 1, 1.)
        z = advance(z, partial, partial_time + timedelta(minutes=5))
        self.assertEqual(z.state, "PARTIALLY_MITIGATED")
        self.assertAlmostEqual(z.depth, .5)
        full_time = partial_time + timedelta(minutes=5)
        full = Bar(full_time, 1.5, 2.1, 0.9, 0.9, 1, 1.)
        z = advance(z, full, full_time + timedelta(minutes=5))
        self.assertEqual(z.state, "INVALIDATED")
        self.assertIsNotNone(z.fully_filled_at)
        self.assertIsNotNone(z.invalidated_at)
        self.assertEqual(advance(z, full, full_time + timedelta(minutes=10)), z)

    def test_gap_through_distal_invalidates_without_overlap(self) -> None:
        z = zone("z", 1., 2.)
        when = T0 + timedelta(minutes=10)
        bar = Bar(when, .8, .9, .7, .85, 1, 1.)
        changed = advance(z, bar, when + timedelta(minutes=5))
        self.assertEqual(changed.state, "INVALIDATED")
        self.assertEqual(changed.touches, 0)

    def test_expiry_is_wall_clock_and_terminal(self) -> None:
        z = zone("z", 1., 2.)
        expired = advance(z, Bar(T0 + timedelta(minutes=305), 1.5, 1.7, 1.3, 1.5, 1, 1.),
                          T0 + timedelta(minutes=305))
        self.assertEqual(expired.state, "EXPIRED")
        self.assertEqual(expired.updated_at, z.expires_at)


class ConfigurationAndCausalityTests(unittest.TestCase):
    def test_mapping_and_score_fail_closed(self) -> None:
        self.assertEqual(mapping("M5"), ("M5", "H1", "D1"))
        self.assertEqual(mapping("M15"), ("M15", "H4", "D1"))
        self.assertEqual(mapping("M5", ("M5", "M15", "H1")), ("M5", "M15", "H1"))
        with self.assertRaises(ValueError):
            mapping("M5", ("M5", "H1", "M15"))
        with self.assertRaises(ValueError):
            mapping("M5", ("M5", "H1", "W1"))
        self.assertIsNone(research_score(dict.fromkeys(("htf", "liquidity", "spatial", "position",
                                                        "structure", "intermarket", "time"), None)))
        with self.assertRaises(ValueError):
            research_score({"htf": 1.})

    def test_future_unclosed_suffix_does_not_change_frame(self) -> None:
        bars = []
        for i in range(240):
            t = T0 + timedelta(minutes=5 * i)
            center = 1.1 + .0001 * (i % 13)
            bars.append(Bar(t, center, center + .0002, center - .0002, center + .00001, 1, 1.))
        asof = bars[-1].time + timedelta(minutes=5)
        baseline = scan_frame(bars, "M5", asof)
        future = Bar(asof, 999., 1000., 998., 999.5, 1, 1.)
        changed = scan_frame([*bars, future], "M5", asof)
        self.assertEqual(baseline, changed)

    def test_invalid_price_and_frame_rejected(self) -> None:
        with self.assertRaises(ValueError):
            zone("bad", 0., 1.)
        with self.assertRaises(ValueError):
            spatial(((2., 1.), (1., 3.)), 1.)
        with self.assertRaises(ValueError):
            mapping("M5", ("M5", "H1", "H1"))


if __name__ == "__main__":
    unittest.main()
