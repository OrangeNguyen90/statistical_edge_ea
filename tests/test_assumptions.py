import unittest

from ict_statistical_edge.research import Assumptions


class AssumptionTests(unittest.TestCase):
    def test_execution_assumptions_reject_nonfinite_values(self):
        values = {
            "point": 0.01,
            "fallback_spread_points": 1.0,
            "slippage_points_each_side": 0.0,
            "commission_r_round_turn": 0.0,
            "stop_atr": 1.0,
            "reward_risk": 2.0,
            "horizon_bars": 24,
        }
        for field in ("point", "fallback_spread_points", "slippage_points_each_side",
                      "commission_r_round_turn", "stop_atr", "reward_risk"):
            for value in (float("nan"), float("inf"), float("-inf")):
                with self.subTest(field=field, value=value):
                    with self.assertRaisesRegex(ValueError, "invalid execution assumptions"):
                        Assumptions(**{**values, field: value}).validate()


if __name__ == "__main__":
    unittest.main()
