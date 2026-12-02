"""Unit and Integration Tests for Kidney Donor-Recipient Prediction & Ranking."""
import unittest
import numpy as np

from app.ml.prediction import (
    load_saved_pipeline,
    validate_candidate_data,
    predict_donor_recipient_pair,
    rank_donors_for_recipient,
    get_global_feature_importance,
    CLASS_LABEL_SUITABLE,
    CLASS_LABEL_INCOMPATIBLE,
    DISCLAIMER_TEXT,
)


class TestPredictionWorkflow(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.pipeline = load_saved_pipeline()
        assert cls.pipeline is not None

    def test_01_candidate_validation_safe_imputation(self):
        """Validates missing or corrupt attributes are safely imputed with warnings."""
        corrupt_donor = {
            "name": "Corrupt Donor",
            "age": None,
            "blood_group": "XYZ",
            "hla_match": 150,
            "antibodies": None,
        }
        sanitized, warnings = validate_candidate_data(corrupt_donor, role="donor")

        self.assertEqual(sanitized["age"], 44.0)
        self.assertEqual(sanitized["blood_group"], "O")
        self.assertEqual(sanitized["hla_match"], 100.0)
        self.assertEqual(sanitized["antibodies"], 15.0)
        self.assertGreater(len(warnings), 0)

    def test_02_predict_suitable_pair(self):
        """Tests prediction on an eligible pair matching kidney_dataset.csv criteria."""
        donor = {
            "name": "Optimal Donor",
            "organ": "Kidney",
            "blood_group": "A+",
            "age": 34,
            "weight": 68.0,
            "medical_approval": "Yes",
            "organ_health_score": 0.90,
            "organ_condition_alert": "Normal",
        }
        recipient = {
            "name": "Standard Recipient",
            "organ": "Kidney",
            "blood_group": "A+",
            "age": 38,
            "weight": 65.0,
            "bmi": 22.5,
            "diagnosis_result": "CKD Stage 5",
            "biological_markers": 4.2,
            "urgency": "Urgent",
        }

        res = predict_donor_recipient_pair(donor, recipient, pipeline=self.pipeline)
        self.assertTrue(res["is_suitable"])
        self.assertEqual(res["prediction_label"], CLASS_LABEL_SUITABLE)
        self.assertGreaterEqual(res["probability_suitable"], 0.70)
        self.assertEqual(res["disclaimer"], DISCLAIMER_TEXT)

        top_factors = res["top_matching_factors"]
        self.assertGreater(len(top_factors), 0)
        for f in top_factors:
            self.assertIn("impact", f)
            self.assertIn(f["direction"], ["increased", "decreased", "neutral"])

    def test_03_predict_incompatible_criteria(self):
        """Tests that critical alert, unapproved donor, and ABO mismatch are classified Incompatible."""
        # Case A: Critical organ alert / unapproved donor (learned directly from kidney_dataset.csv)
        bad_donor = {
            "name": "Critical Unapproved Donor",
            "organ": "Kidney",
            "blood_group": "A+",
            "age": 35,
            "weight": 65.0,
            "medical_approval": "No",
            "organ_health_score": 0.60,
            "organ_condition_alert": "Critical",
        }
        recipient = {
            "name": "Recipient A",
            "organ": "Kidney",
            "blood_group": "A+",
            "age": 38,
            "weight": 64.0,
        }
        res_crit = predict_donor_recipient_pair(bad_donor, recipient, pipeline=self.pipeline)
        self.assertFalse(res_crit["is_suitable"])
        self.assertEqual(res_crit["prediction_label"], CLASS_LABEL_INCOMPATIBLE)
        self.assertLess(res_crit["probability_suitable"], 0.50)

        # Case B: ABO blood mismatch
        abo_donor = {
            "name": "ABO Incompatible Donor",
            "organ": "Kidney",
            "blood_group": "A+",
            "age": 35,
            "medical_approval": "Yes",
            "organ_health_score": 0.90,
            "organ_condition_alert": "Normal",
        }
        recipient_b = {"name": "Recipient B", "organ": "Kidney", "blood_group": "B+", "age": 38}
        res_abo = predict_donor_recipient_pair(abo_donor, recipient_b, pipeline=self.pipeline)
        self.assertFalse(res_abo["is_suitable"])
        self.assertEqual(res_abo["prediction_label"], CLASS_LABEL_INCOMPATIBLE)
        all_contribs = {item["feature"]: item for item in res_abo["all_feature_contributions"]}
        self.assertLess(all_contribs["Donor_BloodType_A"]["impact"], 0.0)

    def test_04_rank_multiple_donors_for_one_recipient(self):
        """Evaluates 1 recipient against multiple donor candidates and verifies ranking order."""
        recipient = {
            "name": "Patient R",
            "organ": "Kidney",
            "blood_group": "O+",
            "age": 42,
            "weight": 66.0,
            "urgency": "Urgent",
        }
        candidates = [
            {"id": 101, "name": "Donor Incompat ABO", "organ": "Kidney", "blood_group": "A+", "age": 40, "medical_approval": "Yes", "organ_health_score": 0.90, "organ_condition_alert": "Normal"},
            {"id": 102, "name": "Donor Best Match", "organ": "Kidney", "blood_group": "O+", "age": 40, "weight": 66.0, "medical_approval": "Yes", "organ_health_score": 0.94, "organ_condition_alert": "Normal"},
            {"id": 103, "name": "Donor High Age Gap", "organ": "Kidney", "blood_group": "O+", "age": 70, "weight": 66.0, "medical_approval": "Yes", "organ_health_score": 0.85, "organ_condition_alert": "Normal"},
            {"id": 104, "name": "Donor Critical Alert", "organ": "Kidney", "blood_group": "O+", "age": 43, "weight": 66.0, "medical_approval": "No", "organ_health_score": 0.62, "organ_condition_alert": "Critical"},
        ]
        report = rank_donors_for_recipient(recipient, candidates, pipeline=self.pipeline)

        self.assertEqual(report["total_candidates"], 4)
        self.assertGreaterEqual(report["suitable_count"], 1)
        ranked = report["ranked_candidates"]
        self.assertEqual([c["rank"] for c in ranked], [1, 2, 3, 4])

        top = report["top_candidate"]
        self.assertEqual(top["donor_name"], "Donor Best Match")
        self.assertTrue(top["is_suitable"])
        self.assertGreater(top["compatibility_score"], 80.0)
        self.assertFalse(ranked[-1]["is_suitable"])

    def test_05_zero_retraining_immutability(self):
        """Verifies running predictions does not retrain or mutate the saved model."""
        model = self.pipeline.named_steps["model"]
        params_before = dict(model.get_params())
        donor = {"name": "Test Donor", "blood_group": "O+", "age": 30, "hla_match": 90, "antibodies": 10}
        recipient = {"name": "Test Recip", "blood_group": "O+", "age": 32, "hla_match": 90, "antibodies": 10}
        scores = [predict_donor_recipient_pair(donor, recipient, pipeline=self.pipeline)["compatibility_score"] for _ in range(5)]

        self.assertEqual(dict(model.get_params()), params_before)
        self.assertEqual(len(set(scores)), 1)

    def test_06_global_feature_importance_report(self):
        """Verifies global feature importance extracts all 22 preprocessed features."""
        report = get_global_feature_importance(self.pipeline)
        self.assertEqual(len(report), 22)
        self.assertAlmostEqual(sum(item["importance_pct"] for item in report), 100.0, places=1)
        top_features = {item["feature"] for item in report[:8]}
        self.assertTrue(
            top_features & {"Donor_Medical_Approval_No", "Donor_Medical_Approval_Yes", "Organ_Condition_Alert_Critical", "Organ_Condition_Alert_Normal", "RealTime_Organ_HealthScore", "Donor_Age", "Patient_Age"}
        )

    def test_07_multiple_new_donors_and_recipients_shap_consistency(self):
        """Tests ranking, mandatory eligibility filtering, zero retraining, and SHAP alignment."""
        from app.ml.engine import explain, feature_row, load, score

        recipients = [
            {"id": 201, "name": "New Recipient A", "organ": "Kidney", "blood_group": "A+", "age": 38, "weight": 64.0, "bmi": 22.1, "diagnosis_result": "CKD Stage 5", "biological_markers": 3.4, "status": "Waiting"},
            {"id": 202, "name": "New Recipient O", "organ": "Kidney", "blood_group": "O-", "age": 52, "weight": 72.0, "bmi": 24.5, "diagnosis_result": "ESRD", "biological_markers": 5.8, "status": "Waiting"},
        ]
        donors = [
            {"id": 301, "name": "Donor Ideal A+", "organ": "Kidney", "blood_group": "A+", "age": 36, "weight": 65.0, "medical_approval": "Yes", "organ_health_score": 0.95, "organ_condition_alert": "Normal", "status": "Available"},
            {"id": 302, "name": "Donor Universal O-", "organ": "Kidney", "blood_group": "O-", "age": 55, "weight": 72.0, "medical_approval": "Yes", "organ_health_score": 0.88, "organ_condition_alert": "Normal", "status": "Available"},
            {"id": 303, "name": "Donor Unapproved", "organ": "Kidney", "blood_group": "O-", "age": 49, "weight": 70.0, "medical_approval": "No", "organ_health_score": 0.90, "organ_condition_alert": "Normal", "status": "Available"},
            {"id": 304, "name": "Donor Critical", "organ": "Kidney", "blood_group": "A+", "age": 37, "weight": 65.0, "medical_approval": "Yes", "organ_health_score": 0.55, "organ_condition_alert": "Critical", "status": "Available"},
            {"id": 305, "name": "Donor Blood Mismatch B+", "organ": "Kidney", "blood_group": "B+", "age": 37, "weight": 65.0, "medical_approval": "Yes", "organ_health_score": 0.91, "organ_condition_alert": "Normal", "status": "Available"},
        ]

        # Recipient A+: Eligible donors are 301 (A+) and 302 (O-); 303/304/305 filtered by mandatory checks
        rep_a = rank_donors_for_recipient(recipients[0], donors, pipeline=self.pipeline, require_eligibility=True)
        self.assertEqual(rep_a["eligible_count"], 2)
        self.assertEqual(rep_a["ineligible_filtered"], 3)
        self.assertGreaterEqual(
            rep_a["ranked_candidates"][0]["compatibility_score"],
            rep_a["ranked_candidates"][1]["compatibility_score"],
        )

        # Recipient O-: Only O- approved normal donor (302) is eligible
        rep_o = rank_donors_for_recipient(recipients[1], donors, pipeline=self.pipeline, require_eligibility=True)
        self.assertEqual(rep_o["eligible_count"], 1)
        self.assertEqual(rep_o["top_candidate"]["donor_name"], "Donor Universal O-")
        self.assertTrue(rep_o["top_candidate"]["is_suitable"])

        # Verify prediction, ranking, and SHAP share the exact same model and 22 feature definitions
        from types import SimpleNamespace
        d_ns = SimpleNamespace(**donors[0], hla_match=90, antibodies=12, medical_history=10, location="Pune", harvest_hours=4)
        r_ns = SimpleNamespace(**recipients[0], hla_match=85, antibodies=15, medical_history=15, waiting_days=100, location="Pune", urgency="Urgent")
        prob_pct, _, shap_from_score = score(d_ns, r_ns)
        shap_from_explain = explain(feature_row(d_ns, r_ns), load())
        top_a_for_301 = next(c for c in rep_a["ranked_candidates"] if c["donor_name"] == "Donor Ideal A+")
        self.assertAlmostEqual(prob_pct, top_a_for_301["compatibility_score"], places=2)
        self.assertEqual([x["feature"] for x in shap_from_score], [x["feature"] for x in shap_from_explain])
        self.assertEqual(len(shap_from_explain), 22)


if __name__ == "__main__":
    unittest.main()
