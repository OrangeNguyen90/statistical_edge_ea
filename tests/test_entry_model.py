"""Artificial metadata/probabilities test compatibility only; no model is fitted."""
from dataclasses import replace
from datetime import timedelta
import unittest

from ict_statistical_edge.entry import SCHEMA_SHA256, evaluate_entry
from ict_statistical_edge.entry_model import CLASSES, TARGET, ModelBinding, Prediction, assess_prediction
from test_entry import ASOF, fixture


def contracts():
    data, quote = fixture()
    decision = evaluate_entry(data, ASOF, ASOF, quote)
    model = ModelBinding("a"*64,"b"*64,"c"*64,decision.policy_sha256,SCHEMA_SHA256,TARGET,
                         CLASSES,7200,ASOF-timedelta(days=60),ASOF-timedelta(days=59),
                         ASOF-timedelta(days=1),ASOF-timedelta(hours=1),("d"*64,))
    pred = Prediction(model.model_sha256,decision.candidate.sha256,decision.features.sha256,
                      decision.policy_sha256,SCHEMA_SHA256,TARGET,CLASSES,ASOF,
                      ASOF+timedelta(seconds=7200),(.4,.5,.1))
    return decision,model,pred


class EntryModelTests(unittest.TestCase):
    def test_compatible_research_prediction_never_authorizes_trade(self):
        decision, model, pred = contracts()
        result = assess_prediction(decision,model,pred)
        self.assertTrue(result.compatible)
        self.assertFalse(result.execution_allowed)
        self.assertEqual(result.probabilities,pred.probabilities)

    def test_missing_or_blocked_abstains(self):
        decision, model, pred = contracts()
        for binding, prediction in ((None,pred),(model,None),(None,None),(object(),pred)):
            self.assertFalse(assess_prediction(decision,binding,prediction).compatible)
        blocked=evaluate_entry(fixture()[0],ASOF,ASOF)
        self.assertEqual(assess_prediction(blocked,model,pred).reason,"structural_gate_failed")

    def test_candidate_features_policy_schema_and_model_must_match(self):
        decision,model,pred=contracts()
        for field in ("candidate_sha256","feature_sha256","model_sha256","policy_sha256","schema_sha256"):
            with self.subTest(field=field):
                self.assertFalse(assess_prediction(decision,model,replace(pred,**{field:"e"*64})).compatible)

    def test_up_down_flat_and_reordered_targets_rejected(self):
        decision,model,pred=contracts()
        for classes in (("UP","DOWN","FLAT"),("LOSS","WIN","TIMEOUT")):
            with self.assertRaises(ValueError):
                replace(model,classes=classes)
            self.assertFalse(assess_prediction(decision,model,replace(pred,classes=classes)).compatible)
        with self.assertRaises(ValueError):
            replace(model,target="next_bar_direction")
        self.assertFalse(assess_prediction(decision,model,replace(pred,target="next_bar_direction")).compatible)

    def test_purge_full_horizons_and_model_availability(self):
        decision,model,pred=contracts()
        for changes in ({"train_last_horizon_end":model.calibration_start},
                        {"calibration_last_horizon_end":model.fitted_at+timedelta(seconds=1)},
                        {"horizon_seconds":True},{"training_source_sha256":()}):
            with self.assertRaises(ValueError):
                replace(model,**changes)
        future=replace(model,fitted_at=ASOF+timedelta(seconds=1))
        self.assertEqual(assess_prediction(decision,future,pred).reason,"model_unavailable_at_signal")

    def test_prediction_clock_and_planned_horizon_not_early_exit(self):
        decision,model,pred=contracts()
        for changes in ({"produced_at":ASOF-timedelta(seconds=1)},
                        {"produced_at":ASOF+timedelta(seconds=1)},
                        {"horizon_end":ASOF+timedelta(seconds=7199)}):
            self.assertFalse(assess_prediction(decision,model,replace(pred,**changes)).compatible)

    def test_nonfinite_negative_unsummed_and_boolean_probabilities(self):
        pred=contracts()[2]
        for probabilities in ((float("nan"),.5,.5),(float("inf"),0,0),(-.1,.6,.5),
                              (.2,.2,.2),(True,0,0),(.5,.5),[.4,.5,.1]):
            with self.assertRaises(ValueError):
                replace(pred,probabilities=probabilities)


if __name__ == "__main__":
    unittest.main()
