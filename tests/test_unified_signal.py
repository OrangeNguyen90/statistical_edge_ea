"""Artificial fixtures verify software only, never market/model evidence."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import unittest

from ict_statistical_edge.confluence import ConfluenceSnapshot, Zone, ZoneFrame, combine
from ict_statistical_edge.data import Bar
from ict_statistical_edge.entry import FrameEvidence, Structure, Swing
from ict_statistical_edge.unified_signal import closed_zone_reaction, evaluate_unified, select_signal

NOW = datetime(2026, 1, 4, tzinfo=timezone.utc)
OPEN = NOW-timedelta(minutes=5)


def fixture(direction=1):
    def p(x):
        return x if direction == 1 else 10-x
    high = Swing(4. if direction == 1 else 9., NOW-timedelta(days=3), NOW-timedelta(days=2))
    low = Swing(1. if direction == 1 else 6., NOW-timedelta(days=3), NOW-timedelta(days=2))
    structure = Structure(direction, 0, high, high, low, low)
    zones = []
    for tf, kind, lo, hi in (("H1", "OB", 1.5, 3.), ("D1", "FVG", 2., 3.5)):
        lower, upper = sorted((p(lo), p(hi)))
        zones.append(Zone(tf, tf, kind, direction, lower, upper,
                          NOW-timedelta(days=3), NOW-timedelta(days=1), NOW,
                          NOW+timedelta(days=1), tf))
    frames = tuple(ZoneFrame(FrameEvidence(tf, 240, NOW-timedelta(days=240), NOW, 0, "a"*64),
                             1., structure, tuple(z for z in zones if z.timeframe == tf), False, False)
                   for tf in ("M5", "H1", "D1"))
    snap = ConfluenceSnapshot(NOW, frames, combine(tuple(zones), 1., NOW), True, "fixture")
    bar = Bar(OPEN, p(2.3), max(p(2.9), p(2.2)), min(p(2.9), p(2.2)), p(2.8), 1, 1.)
    return snap, bar


class SignalTests(unittest.TestCase):
    def test_symmetric_filtered_reactions_never_authorize_execution(self):
        for d, state in ((1, "FILTERED_BUY"), (-1, "FILTERED_SELL")):
            snap, bar = fixture(d)
            signal = select_signal(snap, bar)
            self.assertEqual(signal.state, state)
            self.assertEqual(signal.decision, "NO TRADE")
            self.assertFalse(signal.execution_allowed)
            self.assertIsNone(signal.probability)

    def test_formation_bar_cannot_confirm_its_own_retest(self):
        snap, bar = fixture()
        snap = replace(snap, confluences=(replace(snap.confluences[0], available_at=NOW),))
        self.assertEqual(select_signal(snap, bar).state, "WATCH_BUY")

    def test_structure_known_after_open_prevents_filtered_signal(self):
        snap, bar = fixture()
        htf = snap.frames[2]
        changed = replace(htf.structure, high=replace(htf.structure.high, confirmed_at=NOW))
        snap = replace(snap, frames=(*snap.frames[:2], replace(htf, structure=changed)))
        self.assertEqual(select_signal(snap, bar).state, "WATCH_BUY")

    def test_target_taken_veto_and_ltf_conflict(self):
        snap, bar = fixture()
        taken = replace(snap, frames=(*snap.frames[:2], replace(snap.frames[2], high_taken=True)))
        result = select_signal(taken, bar)
        self.assertEqual(result.reason, "target_taken_or_not_ahead")
        self.assertIsNone(result.target_reference)
        conflict = replace(snap.frames[0], structure=replace(snap.frames[0].structure, direction=-1))
        self.assertEqual(select_signal(replace(snap, frames=(conflict, *snap.frames[1:])), bar).state, "WATCH_BUY")

    def test_distance_and_point_contact_are_not_filtered_zones(self):
        snap, bar = fixture()
        self.assertEqual(select_signal(snap, replace(bar, open=4., high=5., low=4., close=4.5)).state, "NO_TRADE")
        point = replace(snap.confluences[0], geometry=replace(snap.confluences[0].geometry, kind="LEVEL", upper=2.))
        self.assertEqual(select_signal(replace(snap, confluences=(point,)), bar).state, "NO_TRADE")

    def test_invalid_candle_and_exact_close(self):
        snap, bar = fixture()
        args = (NOW, "M5", 1, 2., 3., NOW-timedelta(days=1), NOW-timedelta(days=1))
        for bad in (replace(bar, high=float("nan")), replace(bar, time=OPEN+timedelta(seconds=1)),
                    replace(bar, low=0.), replace(bar, open=4.)):
            self.assertFalse(closed_zone_reaction(bad, *args))
        self.assertFalse(closed_zone_reaction(replace(bar, low=2.), *args))
        with self.assertRaises(ValueError):
            select_signal(snap, replace(bar, time=NOW))

    def test_missing_and_stale_inputs_fail_closed(self):
        snap, bar = fixture()
        stale = replace(snap.frames[2], evidence=replace(snap.frames[2].evidence, available_at=NOW-timedelta(days=1)))
        with self.assertRaises(ValueError):
            select_signal(replace(snap, frames=(*snap.frames[:2], stale)), bar)
        result, signal = evaluate_unified(dict.fromkeys(("M5", "H1", "D1"), ()), "M5", NOW)
        self.assertIsNone(result)
        self.assertEqual(signal.state, "BLOCKED")

    def test_future_suffix_unread_and_generators_supported(self):
        # Three independent artificial time series; no claim of real market data.
        sources = {}
        for tf, minutes in (("M5", 5), ("H1", 60), ("D1", 1440)):
            sources[tf] = [Bar(NOW-timedelta(minutes=minutes*(240-i)),
                               2., 2.2, 1.8, 2.01, 1, 1.) for i in range(240)]
        expected = evaluate_unified(sources, "M5", NOW)
        def stream(bars):
            yield from bars
            yield Bar(NOW, float("nan"), 0., 0., 0., -1, -1.)
            raise AssertionError("future suffix was consumed")
        self.assertEqual(expected, evaluate_unified({tf: stream(b) for tf, b in sources.items()}, "M5", NOW))


if __name__ == "__main__":
    unittest.main()
