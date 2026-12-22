"""Static containment checks, not MQL runtime or trading evidence."""
from pathlib import Path
import unittest


class TesterBoundary(unittest.TestCase):
    source = (Path(__file__).resolve().parents[1] / "mql5/Experts/ICT_Edge_Tester.mq5").read_text()

    def test_only_checked_tester_deals(self):
        source = self.source
        self.assertIn("Mode==TESTER_AUTO && MQLInfoInteger(MQL_TESTER)", source)
        self.assertIn("input RunMode Mode=SIGNAL_ONLY;", source)
        self.assertEqual(source.count("OrderSend("), 1)
        self.assertNotIn("OrderSendAsync", source)
        deal = source.split("bool Deal(", 1)[1].split("void Enter(", 1)[0]
        self.assertLess(deal.index("!Simulation()"), deal.index("OrderCheck("))
        self.assertLess(deal.index("OrderCheck("), deal.index("OrderSend("))

    def test_watch_never_triggers_entry(self):
        gate = self.source.split("if(allowed && fresh", 1)[1].split("Enter(", 1)[0]
        self.assertIn('s.state=="FILTERED_BUY"', gate)
        self.assertIn('s.state=="FILTERED_SELL"', gate)
        self.assertNotIn("WATCH", gate)
