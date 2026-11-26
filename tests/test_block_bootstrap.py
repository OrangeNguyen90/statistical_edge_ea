import math
import unittest
from datetime import datetime, timedelta, timezone

from ict_statistical_edge.block_bootstrap import bootstrap_mean_net_r


START = datetime(2024, 1, 1, tzinfo=timezone.utc)
DAY = timedelta(days=1)


class BlockBootstrapTests(unittest.TestCase):
    def test_same_timestamp_is_sampled_together(self):
        # Every timestamp contributes +1 and -1: splitting same-time events
        # would generate nonzero bootstrap means.
        data = [(START + i * DAY, value) for i in range(5) for value in (1, -1)]
        result = bootstrap_mean_net_r(data, block_duration=DAY, repetitions=100, seed=7)
        self.assertEqual((result.mean_net_r, result.lower, result.upper), (0, 0, 0))
        self.assertEqual((result.observations, result.blocks, result.nonempty_blocks), (10, 5, 5))

    def test_seed_reproduces_nontrivial_interval_and_event_weighted_mean(self):
        data = [(START, 1), (START, 1), (START + DAY, -1), (START + 2 * DAY, 0)]
        first = bootstrap_mean_net_r(data, block_duration=DAY, repetitions=200, seed=31)
        second = bootstrap_mean_net_r(data, block_duration=DAY, repetitions=200, seed=31)
        self.assertEqual(first, second)
        self.assertEqual(first.mean_net_r, 0.25)
        self.assertLess(first.lower, first.upper)

    def test_empty_blocks_preserved_and_unordered_times_accepted(self):
        data = [(START + 2 * DAY, 0), (START, 0)]
        result = bootstrap_mean_net_r(data, block_duration=DAY, repetitions=2, seed=0)
        self.assertEqual((result.blocks, result.nonempty_blocks), (3, 2))

    def test_empty_replicate_fails_instead_of_silently_resampling(self):
        data = [(START, 0), (START + 2 * DAY, 0)]
        with self.assertRaisesRegex(ValueError, "empty bootstrap replicate"):
            bootstrap_mean_net_r(data, block_duration=DAY, repetitions=200, seed=0)

    def test_utc_normalization_places_equivalent_times_together(self):
        local = timezone(timedelta(hours=7))
        data = [(START, 1), (START.astimezone(local), -1),
                (START + DAY, 1), ((START + DAY).astimezone(local), -1)]
        result = bootstrap_mean_net_r(data, block_duration=DAY, repetitions=50)
        self.assertEqual((result.lower, result.upper), (0, 0))

    def test_invalid_inputs_fail_closed(self):
        valid = [(START, 1), (START + DAY, -1)]
        for bad in (float("nan"), math.inf, -math.inf):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                bootstrap_mean_net_r([(START, bad)], block_duration=DAY)
        with self.assertRaises(ValueError):
            bootstrap_mean_net_r([(START.replace(tzinfo=None), 1)], block_duration=DAY)
        with self.assertRaises(ValueError):
            bootstrap_mean_net_r(valid, block_duration=timedelta(0))
        with self.assertRaises(ValueError):
            bootstrap_mean_net_r(valid, block_duration=2 * DAY)
        with self.assertRaises(ValueError):
            bootstrap_mean_net_r(valid, block_duration=DAY, confidence=float("nan"))


if __name__ == "__main__":
    unittest.main()
