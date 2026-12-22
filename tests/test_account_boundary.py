"""Source containment tests only; no MT5 execution or simulated market data."""
from pathlib import Path
import unittest


BASE = Path(__file__).resolve().parents[1] / "mql5"
AUTO = (BASE / "Experts/ICT_Edge_Auto.mq5").read_text()
LEDGER = (BASE / "Include/AccountLedger.mqh").read_text()
PLAN = (BASE / "Include/EdgePlan.mqh").read_text()


class AccountBoundary(unittest.TestCase):
    def test_modes_bind_to_the_exact_account_and_symbol(self):
        self.assertIn("input AccountMode Mode=SIGNAL_ONLY;", AUTO)
        self.assertIn("mode==DEMO_AUTO && actual==ACCOUNT_TRADE_MODE_DEMO", LEDGER)
        self.assertIn("mode==LIVE_AUTO && actual==ACCOUNT_TRADE_MODE_REAL", LEDGER)
        for veto in ("tester ||", "login!=expected", "server!=expectedServer", "symbol!=expectedSymbol"):
            self.assertIn(veto, LEDGER)
        for permission in ("TERMINAL_TRADE_ALLOWED", "MQL_TRADE_ALLOWED",
                           "ACCOUNT_TRADE_ALLOWED", "ACCOUNT_TRADE_EXPERT"):
            self.assertIn(permission, AUTO)

    def test_single_dispatch_persists_intent_and_rechecks_permission(self):
        self.assertEqual(AUTO.count("OrderSend("), 1)
        self.assertNotIn("OrderSendAsync", AUTO)
        submit = AUTO.split("bool Submit(", 1)[1].split("void Manage(", 1)[0]
        checks = ["!Permitted()", "OrderCheck(", "state.pending=opening?1:2",
                  "if(!Save())", "!Permitted()", "OrderSend(", "return Reconcile()"]
        offset = 0
        for check in checks:
            offset = submit.index(check, offset) + len(check)
        self.assertIn("!Owned(r.position)", submit)
        self.assertIn("!Positive(r.sl) || !Positive(r.tp)", submit)

    def test_ledger_cannot_be_reinitialized_automatically(self):
        self.assertIn("Mode==SIGNAL_ONLY && InitializeRiskOnly", AUTO)
        self.assertIn("if(setup==exists)", AUTO)
        self.assertIn("!ReadRecord(ledger,state) || !ValidRecord(", AUTO)
        self.assertIn("state.pending!=0 ||", AUTO)
        self.assertIn("stored==ByteCheck(bytes)", LEDGER)
        self.assertNotIn("FILE_SHARE_", AUTO)
        self.assertNotIn("FileDelete", AUTO + LEDGER)

    def test_no_watch_or_startup_entry(self):
        tick = AUTO.split("void OnTick()", 1)[1]
        self.assertIn('consecutive && previous!="" && previous!=s.state', tick)
        self.assertIn('!ready || !fresh || (s.state!="FILTERED_BUY" && s.state!="FILTERED_SELL")', tick)
        self.assertLess(tick.index("if(!Reconcile())"), tick.index("Submit(plan,"))
        self.assertNotIn("OrderSend(", PLAN)
        for ea in (AUTO, (BASE / "Experts/ICT_Edge_Tester.mq5").read_text()):
            self.assertIn("BuildPlan(", ea)
            self.assertIn("Analyze(bar-ServerMinusUTCMinutes*60", ea)
