"""Artificial fixtures only: no market, fill or profitability evidence."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import unittest

from ict_statistical_edge.data import Bar, TF_MINUTES
from ict_statistical_edge.entry import (
    COUNTS, EntryConfig, FEATURE_SCHEMA, Quote, _round_tick, _structure,
    _untouched_gap, closed_window, evaluate_entry,
)

ASOF = datetime(2024, 4, 10, 11, 55, tzinfo=timezone.utc)


def history(tf, count, asof=ASOF):
    seconds = TF_MINUTES[tf] * 60
    end = datetime.fromtimestamp(int(asof.timestamp()) // seconds * seconds, timezone.utc)
    return [Bar(end-timedelta(seconds=seconds*(count-i)), 90., 92., 88., 90., 10, 2.)
            for i in range(count)]


def fixture(direction=1, asof=ASOF):
    data = {tf: history(tf, count, asof) for tf, count in COUNTS}
    for tf in ("H4", "H1"):
        for index, changes in ((80, {"high": 100.}), (85, {"low": 70.}),
                               (100, {"high": 110.}), (105, {"low": 80.}),
                               (119, {"high": 113., "close": 112.})):
            data[tf][index] = replace(data[tf][index], **changes)
    data["M15"] = [replace(b, open=88., high=90., low=86., close=88.) for b in data["M15"]]
    data["M15"][-2] = replace(data["M15"][-2], high=95., close=94.)
    data["M15"][-1] = replace(data["M15"][-1], open=94., high=95., low=92., close=94.)
    data["M5"] = [replace(b, high=91., low=89.) for b in data["M5"]]
    data["M5"][-1] = replace(data["M5"][-1], open=89., high=92., low=87., close=91.5)
    # Same prior session is selected at the trigger open even when close is midnight.
    data["D1"] = history("D1", 1, asof-timedelta(minutes=5))
    data["D1"][-1] = replace(data["D1"][-1], high=115., low=88.)
    quote = Quote(asof, 90.9, 91., .01, .01)
    if direction == -1:
        data = {tf: [replace(b, open=300-b.open, high=300-b.low, low=300-b.high,
                             close=300-b.close) for b in bars] for tf, bars in data.items()}
        quote = replace(quote, bid=300-quote.ask, ask=300-quote.bid)
    return data, quote


class EntryTests(unittest.TestCase):
    def test_buy_and_sell_candidates_never_authorize_execution(self):
        for d in (1, -1):
            data, quote = fixture(d)
            result = evaluate_entry(data, ASOF, ASOF, quote)
            self.assertEqual(result.reason, "structural_candidate_only")
            self.assertEqual(result.candidate.direction, d)
            self.assertGreaterEqual(result.candidate.gross_rr, 2)
            self.assertEqual(len(result.features.values), len(FEATURE_SCHEMA))
            self.assertEqual(result.candidate.feature_sha256, result.features.sha256)
            self.assertFalse(result.execution_allowed)
            high_index = 102 if d == 1 else 107
            self.assertEqual(result.h1.high.confirmed_at, data["H1"][high_index].time+timedelta(hours=1))
            self.assertTrue(all(f.available_at <= ASOF for f in result.frames))

    def test_future_ohlc_and_suffix_are_unread_and_identity_unchanged(self):
        class Sealed:
            def __init__(self, stamp):
                self.time = stamp
            def __getattr__(self, key):
                raise AssertionError(f"future read {key}")
        data, quote = fixture()
        expected = evaluate_entry(data, ASOF, ASOF, quote)
        for tf, _ in COUNTS:
            copy = dict(data)
            copy[tf] = data[tf] + [Sealed(data[tf][-1].time+timedelta(minutes=TF_MINUTES[tf])), object()]
            self.assertEqual(evaluate_entry(copy, ASOF, ASOF, quote), expected)

    def test_swing_confirmation_requires_both_closed_right_bars(self):
        bars = fixture()[0]["H1"]
        self.assertIsNone(_structure(tuple(bars[:107]), "H1"))
        confirmed = _structure(tuple(bars[:108]), "H1")
        self.assertEqual(confirmed.low.opened_at, bars[105].time)
        self.assertEqual(confirmed.low.confirmed_at, bars[107].time+timedelta(hours=1))

    def test_equal_swings_and_bos_are_not_strict_breaks(self):
        data, quote = fixture()
        data["H1"][101] = replace(data["H1"][101], high=110.)
        self.assertEqual(evaluate_entry(data, ASOF, ASOF, quote).reason, "unconfirmed_structure")
        data, quote = fixture()
        data["H1"][-1] = replace(data["H1"][-1], close=110.)
        self.assertEqual(evaluate_entry(data, ASOF, ASOF, quote).reason, "awaiting_h1_bos")

    def test_bos_switch_changes_policy_identity(self):
        data, quote = fixture()
        data["H1"][-1] = replace(data["H1"][-1], close=110.)
        result = evaluate_entry(data, ASOF, ASOF, quote, EntryConfig(require_latest_bos=False))
        self.assertEqual(result.reason, "structural_candidate_only")
        self.assertNotEqual(result.policy_sha256, EntryConfig().sha256)

    def test_midnight_uses_day_available_at_trigger_open(self):
        midnight = ASOF.replace(hour=0, minute=0)
        data, quote = fixture(asof=midnight)
        previous = data["D1"][-1]
        next_day = replace(previous, time=previous.time+timedelta(days=1), high=1000., low=1.)
        data["D1"].append(next_day)
        result = evaluate_entry(data, midnight, midnight, quote)
        self.assertEqual(result.reason, "structural_candidate_only")
        day = next(f for f in result.frames if f.timeframe == "D1")
        self.assertEqual(day.first_open, previous.time)
        self.assertEqual(result.candidate.target, 115.)

    def test_intraday_gap_rejected_htf_gaps_disclosed(self):
        for tf in ("M5", "M15", "H1", "H4"):
            data, quote = fixture()
            data[tf][0] = replace(data[tf][0], time=data[tf][0].time-timedelta(minutes=TF_MINUTES[tf]))
            result = evaluate_entry(data, ASOF, ASOF, quote)
            if tf in ("M5", "M15"):
                self.assertEqual(result.reason, f"{tf}:noncontiguous_frame")
            else:
                self.assertEqual(result.reason, "structural_candidate_only")
                self.assertEqual(next(f.gaps for f in result.frames if f.timeframe == tf), 1)

    def test_stale_prior_day_and_htf_rejected(self):
        for tf in ("D1", "H1", "H4"):
            data, quote = fixture()
            data[tf] = [replace(b, time=b.time-timedelta(minutes=TF_MINUTES[tf])) for b in data[tf]]
            self.assertEqual(evaluate_entry(data, ASOF, ASOF, quote).reason, f"{tf}:stale_frame")

    def test_invalid_ohlc_time_volume_spread_and_missing_frames(self):
        for changes in ({"close": float("nan")}, {"high": float("inf")}, {"low": 0},
                        {"open": True}, {"spread_points": None}, {"tick_volume": True},
                        {"time": ASOF.replace(tzinfo=None)}):
            data, quote = fixture()
            data["M5"][-1] = replace(data["M5"][-1], **changes)
            result = evaluate_entry(data, ASOF, ASOF, quote)
            self.assertIsNone(result.candidate)
            self.assertTrue(result.reason.startswith("M5:"))
        with self.assertRaises(ValueError):
            evaluate_entry({}, ASOF, ASOF)

    def test_derived_overflow_fails_closed(self):
        data, quote = fixture()
        for i in range(106, 120):
            data["H1"][i] = replace(data["H1"][i], high=1e308)
        self.assertEqual(evaluate_entry(data, ASOF, ASOF, quote).reason, "invalid_atr")

    def test_fvg_partial_full_and_gap_over_rejected(self):
        bars = tuple(fixture()[0]["M15"])
        self.assertIsNotNone(_untouched_gap(bars, 1, .1))
        for changes in ({"low": 92.}, {"low": 90.}, {"open": 88., "high": 89., "low": 87., "close": 88.}):
            following = replace(bars[-1], time=bars[-1].time+timedelta(minutes=15), **changes)
            self.assertIsNone(_untouched_gap(bars+(following,), 1, .1))

    def test_newer_opposite_gap_does_not_hide_older_aligned_gap(self):
        bars = tuple(fixture()[0]["M15"])
        later = [replace(bars[-1], time=bars[-1].time+timedelta(minutes=15*i),
                         open=o, high=h, low=l, close=c)
                 for i, (o,h,l,c) in enumerate(((102,105,100,103),(102,104,99,103),(96,98,94,97)),1)]
        gap = _untouched_gap(bars+tuple(later), 1, .1)
        self.assertEqual((gap.lower,gap.upper), (90.,92.))

    def test_ambiguous_sweep_strict_reclaim_and_trigger(self):
        for changes, reason in (({"high": 116.}, "ambiguous_dual_sweep"),
                                ({"low": 88.}, "awaiting_prior_day_sweep"),
                                ({"close": 88.}, "awaiting_prior_day_sweep"),
                                ({"close": 91.}, "awaiting_m5_trigger")):
            data, quote = fixture()
            data["M5"][-1] = replace(data["M5"][-1], **changes)
            self.assertEqual(evaluate_entry(data, ASOF, ASOF, quote).reason, reason)

    def test_quotes_are_execution_observations_not_ml_features(self):
        data, quote = fixture()
        missing = evaluate_entry(data, ASOF, ASOF)
        self.assertEqual(missing.reason, "quote_unavailable")
        actual = evaluate_entry(data, ASOF, ASOF+timedelta(seconds=5), replace(quote,time=ASOF+timedelta(seconds=5)))
        self.assertEqual(actual.features, missing.features)
        self.assertEqual(actual.features.signal_time, ASOF)

    def test_quote_time_boundaries(self):
        data, quote = fixture()
        for stamp, observed, expected in ((-1,0,False),(1,0,False),(0,10,True),(0,11,False),(120,120,True)):
            result = evaluate_entry(data, ASOF, ASOF+timedelta(seconds=observed),
                                    replace(quote,time=ASOF+timedelta(seconds=stamp)))
            self.assertEqual(result.candidate is not None, expected)
        for delay in (-1,121):
            with self.assertRaises(ValueError):
                evaluate_entry(data, ASOF, ASOF+timedelta(seconds=delay), quote)

    def test_spread_zone_rr_and_exit_side_distances(self):
        data, quote = fixture()
        for changes, reason in (({"bid": 90.}, "spread_above_limit"),
                                ({"bid": 89.8,"ask": 89.9}, "quote_outside_gap"),
                                ({"stops_level_points": 395}, "broker_distance_rejected"),
                                ({"freeze_level_points": 395}, "broker_distance_rejected")):
            self.assertEqual(evaluate_entry(data, ASOF, ASOF, replace(quote, **changes)).reason, reason)
        self.assertEqual(evaluate_entry(data,ASOF,ASOF,quote,EntryConfig(minimum_rr=10)).reason,
                         "gross_rr_below_minimum")

    def test_tick_rounding_and_stops_both_directions(self):
        self.assertEqual(_round_tick(1.2345, .0005, False), 1.2345)
        self.assertEqual(_round_tick(1.2346, .0005, False), 1.2345)
        self.assertEqual(_round_tick(1.2346, .0005, True), 1.235)
        for d in (1,-1):
            data, quote = fixture(d)
            quote = replace(quote, tick_size=.25)
            c = evaluate_entry(data,ASOF,ASOF,quote).candidate
            for price in (c.stop,c.target):
                self.assertEqual(Decimal(str(price)) % Decimal('.25'), 0)
            extreme = data["M5"][-1].low if d == 1 else data["M5"][-1].high
            self.assertGreaterEqual(d*(extreme-c.stop), .25)

    def test_invalid_configuration_and_quotes(self):
        for args in ({"minimum_rr":1.9},{"minimum_rr":float("nan")},{"max_spread_points":True},
                     {"require_latest_bos":1},{"max_spread_points":float("inf")}):
            with self.assertRaises(ValueError):
                EntryConfig(**args)
        quote=fixture()[1]
        for args in ({"bid":0},{"ask":90.8},{"tick_size":-1},{"point":True},
                     {"stops_level_points":-1},{"freeze_level_points":float("inf")}):
            with self.assertRaises(ValueError):
                replace(quote,**args)

    def test_feature_packet_rejects_future_missing_and_nonfinite_inputs(self):
        data, quote = fixture()
        packet = evaluate_entry(data,ASOF,ASOF,quote).features
        for changes in ({"values": (float("nan"),)+packet.values[1:]},
                        {"values": packet.values[:-1]}, {"sources": packet.sources[:-1]},
                        {"schema_sha256":"a"*64}, {"policy_sha256":"unknown"},
                        {"sources": (replace(packet.sources[0],available_at=ASOF+timedelta(seconds=1)),)+packet.sources[1:]}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                replace(packet,**changes)


if __name__ == "__main__":
    unittest.main()
