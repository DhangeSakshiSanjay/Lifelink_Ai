<<<<<<< HEAD
"""Tests for LifeLink-AI decision-support & AI Lab utilities on kidney_dataset.csv."""
import unittest
from types import SimpleNamespace
from app.ai_lab import enhanced_match, dataset_quality, fairness_audit, model_cross_validation
from app.ml.engine import eligibility_details


class AILabTests(unittest.TestCase):
    def setUp(self):
        self.d = SimpleNamespace(
            organ="Kidney", blood_group="A+", age=36, weight=66.0,
            hla_match=94, antibodies=10, medical_history=14,
            medical_approval="Yes", organ_health_score=0.92, organ_condition_alert="Normal",
            location="Pune", harvest_hours=4, status="Available",
        )
        self.r = SimpleNamespace(
            organ="Kidney", blood_group="A+", age=35, weight=64.0, bmi=22.4,
            diagnosis_result="CKD Stage 5", biological_markers=3.2,
            hla_match=80, antibodies=22, medical_history=20,
            waiting_days=240, location="Nashik", urgency="Urgent", status="Waiting",
        )

    def test_multifactor_score_contains_confidence_priority(self):
        out = enhanced_match(self.d, self.r)
        self.assertIsNotNone(out)
        self.assertGreater(out["score"], 0)
        self.assertGreater(out["confidence"], 0)
        self.assertGreater(out["priority"], 0)
        self.assertIn("transport_feasibility", out["breakdown"])

    def test_hierarchical_gate_rejects_organ_and_blood_mismatch(self):
        bad_organ = SimpleNamespace(**self.d.__dict__)
        bad_organ.organ = "Heart"
        checks = eligibility_details(bad_organ, self.r)
        self.assertFalse(checks["organ_match"])

        bad_blood = SimpleNamespace(**self.d.__dict__)
        bad_blood.blood_group = "AB+"
        checks = eligibility_details(bad_blood, self.r)
        self.assertFalse(checks["blood_compatibility"])

    def test_dataset_quality(self):
        q = dataset_quality()
        self.assertEqual(q["rows"], 1000)
        self.assertEqual(q["features"], 12)
        self.assertEqual(q["engineered_features"], 22)
        self.assertIn("kidney_dataset.csv", q["source"])

    def test_fairness_groups(self):
        rows = fairness_audit()
        self.assertEqual(len(rows), 3)

    def test_model_cross_validation(self):
        cv_rows = model_cross_validation()
        self.assertEqual(len(cv_rows), 3)
        self.assertEqual({r["model"] for r in cv_rows}, {"HistGradientBoosting", "Gradient Boosting", "XGBoost"})
        for row in cv_rows:
            self.assertIn("balanced_accuracy", row)
            self.assertIn("pr_auc", row)
            self.assertIn("std_f1", row)
            self.assertGreater(row["f1"], 0.65)
            self.assertGreater(row["roc_auc"], 0.88)

    def test_phase2_saved_bundle_and_evaluation_report(self):
        import json
        from pathlib import Path
        from app.ml.organ_models import REPORT_PATH, get_bundle

        bundle = get_bundle("kidney")
        self.assertTrue(bundle["model_version"].startswith("kidney-v2.0-"))
        self.assertEqual(bundle["train_rows"], 800)
        self.assertEqual(bundle["test_rows"], 200)
        self.assertIn("Yes", bundle["positive_class"])
        bm = bundle["best_metrics"]
        for k in ["accuracy", "precision", "recall", "f1", "balanced_accuracy", "roc_auc", "pr_auc", "cv_f1_mean", "cv_f1_std", "test_confusion_matrix", "classification_report"]:
            self.assertIn(k, bm)
        cm = bm["test_confusion_matrix"]
        self.assertEqual(sum(sum(r) for r in cm), 200)
        self.assertTrue(Path(REPORT_PATH).exists())
        report_json = json.loads(Path(REPORT_PATH).read_text(encoding="utf-8"))
        self.assertEqual(report_json["model_version"], bundle["model_version"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
=======
"""Standalone tests for LifeLink-AI research/decision-support utilities."""
import importlib.util, pathlib, sys, types, unittest
from types import SimpleNamespace
ROOT=pathlib.Path(__file__).parent/'app'
app=types.ModuleType('app'); app.__path__=[str(ROOT)]; sys.modules['app']=app
ml=types.ModuleType('app.ml'); ml.__path__=[str(ROOT/'ml')]; sys.modules['app.ml']=ml
for name,path in [('app.transport',ROOT/'transport.py'),('app.ml.engine',ROOT/'ml'/'engine.py'),('app.ai_lab',ROOT/'ai_lab.py')]:
    spec=importlib.util.spec_from_file_location(name,path); mod=importlib.util.module_from_spec(spec); sys.modules[name]=mod; spec.loader.exec_module(mod)
from app.ai_lab import enhanced_match, dataset_quality, fairness_audit

class AILabTests(unittest.TestCase):
    def setUp(self):
        self.d=SimpleNamespace(organ='Kidney',blood_group='A+',age=36,hla_match=94,antibodies=10,medical_history=14,location='Pune',harvest_hours=4,status='AVAILABLE')
        self.r=SimpleNamespace(organ='Kidney',blood_group='A+',age=35,hla_match=80,antibodies=22,medical_history=20,waiting_days=240,location='Nashik',urgency='Urgent',status='REQUEST_ACTIVE')
    def test_multifactor_score_contains_confidence_priority(self):
        out=enhanced_match(self.d,self.r)
        self.assertIsNotNone(out)
        self.assertGreater(out['score'],0)
        self.assertGreater(out['confidence'],0)
        self.assertGreater(out['priority'],0)
        self.assertIn('transport_feasibility',out['breakdown'])
    def test_dataset_quality(self):
        q=dataset_quality(); self.assertEqual(q['rows'],3200); self.assertGreater(q['features'],5)
    def test_fairness_groups(self):
        rows=fairness_audit(); self.assertEqual(len(rows),3)

if __name__=='__main__': unittest.main(verbosity=2)
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
