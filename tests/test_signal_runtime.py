"""Artificial unit fixtures: software checks, never market evidence."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
import unittest

from ict_statistical_edge.data import Bar, TF_MINUTES
from ict_statistical_edge.patterns import PATTERNS, signals_at
from ict_statistical_edge.signal_runtime import RuntimeConfig, frame_observation, observe


ASOF = datetime(2024, 4, 10, tzinfo=timezone.utc)


def history(tf, count=21):
    interval = timedelta(minutes=TF_MINUTES[tf])
    return [Bar(ASOF - (count-i)*interval, 100+i, 102+i, 99+i, 101+i, 10, 2)
            for i in range(count)]


class RuntimeTests(unittest.TestCase):
    def test_context_includes_candle_only_at_exact_close(self):
        bars = history("H1")
        bars[-1] = replace(bars[-1], open=1, high=1, low=1, close=1)
        self.assertEqual(frame_observation(bars,"H1",ASOF-timedelta(seconds=1),base=False).direction,1)
        self.assertEqual(frame_observation(bars,"H1",ASOF,base=False).direction,-1)

    def test_current_and_future_ohlc_not_read(self):
        class Sealed:
            time = ASOF
            def __getattr__(self, name):
                raise AssertionError(f"future field read: {name}")
        for tf in ("M5", "M15", "H1", "H4", "D1"):
            bars = history(tf)
            before = frame_observation(bars,tf,ASOF,base=tf=="M5")
            self.assertEqual(before,frame_observation(bars+[Sealed()],tf,ASOF,base=tf=="M5"))

    def test_existing_pattern_bits_preserved(self):
        bars = history("M5")
        bars[-1] = replace(bars[-1], high=140, close=139)
        mask = sum(1 << (2*PATTERNS.index(s.pattern)+(s.direction<0)) for s in signals_at(bars,20))
        self.assertNotEqual(mask,0)
        self.assertEqual(frame_observation(bars,"M5",ASOF,base=True).candidate_mask,mask)

    def test_base_gaps_refused_context_gaps_disclosed(self):
        for tf in ("M5", "H1"):
            bars = history(tf)
            bars[0] = replace(bars[0],time=bars[0].time-timedelta(minutes=TF_MINUTES[tf]))
            if tf=="M5":
                with self.assertRaisesRegex(ValueError,"gap"):
                    frame_observation(bars,tf,ASOF,base=True)
            else:
                # Last twenty context bars are the contract's actual lookback.
                bars = bars[1:]
                bars[0] = replace(bars[0],time=bars[0].time-timedelta(hours=1))
                self.assertEqual(frame_observation(bars,tf,ASOF,base=False).gaps,1)

    def test_stale_and_missing_frames_refused(self):
        with self.assertRaisesRegex(ValueError,"stale"):
            frame_observation(history("H1"),"H1",ASOF+timedelta(hours=1),base=False)
        with self.assertRaisesRegex(ValueError,"insufficient"):
            frame_observation(history("M5")[:-1],"M5",ASOF,base=True)
        with self.assertRaisesRegex(ValueError,"missing"):
            observe({"M5":history("M5")},ASOF,ASOF)

    def test_invalid_data_fail_closed(self):
        for changes in ({"close":float("nan")},{"high":float("inf")},{"low":-1},
                        {"tick_volume":True},{"spread_points":None},{"spread_points":-1},
                        {"time":ASOF.replace(tzinfo=None)}, {"time":ASOF-timedelta(minutes=6)}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                bars=history("M5")
                bars[-1]=replace(bars[-1],**changes)
                frame_observation(bars,"M5",ASOF,base=True)

    def test_overflow_fail_closed(self):
        bars=[replace(b,open=1e308,high=1e308,low=1e308,close=1e308) for b in history("M5")]
        with self.assertRaisesRegex(ValueError,"non-finite"):
            frame_observation(bars,"M5",ASOF,base=True)

    def test_observation_delay_and_no_auto_execution(self):
        datasets={tf:history(tf) for tf in ("M5","M15","H1","H4","D1")}
        result=observe(datasets,ASOF,ASOF+timedelta(seconds=120))
        self.assertFalse(result.execution_allowed)
        for seconds in (-1,121):
            with self.assertRaisesRegex(ValueError,"delayed"):
                observe(datasets,ASOF,ASOF+timedelta(seconds=seconds))

    def test_invalid_configuration(self):
        for config in ({"mode":"LIVE"},{"contexts":("M15","H1","H4","H4")},
                       {"contexts":("H1","M15","H4","D1")},{"base":"M2"},
                       {"max_delay_seconds":True},{"max_delay_seconds":300}):
            with self.subTest(config=config),self.assertRaises(ValueError):
                RuntimeConfig(**config)


if __name__ == "__main__":
    unittest.main()
