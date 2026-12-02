"""Comprehensive tests for the separated Heart Organ Matching Module & Kidney Preservation."""
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

from app import create_app
from app.models import (
    Donor,
    HeartDonorProfile,
    HeartRecipientProfile,
    Match,
    Recipient,
    User,
    UserProfile,
    db,
)
from app.ml.engine import blood_compatibility, eligibility_details, load, metrics, score
from app.ml.heart_models import HEART_BEST_PATH, HEART_REPORT_PATH, get_heart_bundle
from app.ml.heart_prediction import (
    HEART_DISCLAIMER_TEXT,
    load_saved_heart_pipeline,
    predict_heart_pair,
    rank_heart_donors_for_recipient,
)
from app.ml.heart_preprocessing import (
    HEART_PREPROCESSOR_PATH,
    clean_heart_dataset,
    compute_hla_mismatch_from_alleles,
    compute_mosteller_bsa,
    load_heart_dataset,
    prepare_heart_splits,
)


class HeartModulePipelineTests(unittest.TestCase):
    def test_kidney_retained_best_3_models_without_retraining(self):
        rep = json.loads(Path("app/ml/models/kidney_evaluation_report.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rep["metrics"]), 3)
        self.assertEqual(
            {r["model"] for r in rep["metrics"]},
            {"HistGradientBoosting", "Gradient Boosting", "XGBoost"},
        )
        self.assertEqual(rep["best_model"], "HistGradientBoosting")
        self.assertAlmostEqual(rep["best_metrics"]["f1"], 0.8387, places=4)

    def test_heart_dataset_cleaning_and_splits(self):
        df = load_heart_dataset()
        self.assertEqual(len(df), 3000)
        X, y, stats = clean_heart_dataset(df, deduplicate=True)
        self.assertEqual(stats["rows_after_dedup"], 3000)
        self.assertEqual(stats["positive_count"], 1500)
        self.assertEqual(stats["negative_count"], 1500)
        self.assertEqual(stats["missing_cardiac_arrest_normalized_to_none"], 1829)
        self.assertFalse(X["donor_cardiac_arrest_history"].isna().any())

        splits = prepare_heart_splits(test_size=0.2, random_state=42)
        self.assertEqual(len(splits["X_train_raw"]), 2400)
        self.assertEqual(len(splits["X_test_raw"]), 600)
        self.assertEqual(splits["y_train"].sum(), 1200)
        self.assertEqual(splits["y_test"].sum(), 300)

    def test_heart_helpers_bsa_hla_abo(self):
        self.assertEqual(compute_mosteller_bsa(180.0, 80.0), 2.0)
        mm = compute_hla_mismatch_from_alleles(
            "A*26:01; A*11:01; B*35:01; B*44:02; DRB1*16:01; DRB1*07:01",
            "A*26:01; A*32:01; B*27:05; B*44:02; DRB1*07:01; DRB1*04:01",
        )
        self.assertEqual(mm, 3)
        # Heart ABO allows O+ donor -> O- recipient (ABO compatible, Rh not restrictive)
        self.assertTrue(blood_compatibility("O+", "O-", organ="Heart"))
        self.assertFalse(blood_compatibility("A+", "B+", organ="Heart"))

    def test_heart_saved_models_and_zero_retraining(self):
        self.assertTrue(HEART_BEST_PATH.exists())
        self.assertTrue(HEART_PREPROCESSOR_PATH.exists())
        bundle = get_heart_bundle()
        self.assertEqual(bundle["dataset"], "heart_transplant_matching.csv")
        self.assertEqual(len(bundle["metrics"]), 3)
        self.assertEqual({m["model"] for m in bundle["metrics"]}, {"Logistic Regression", "Random Forest", "XGBoost"})
        self.assertGreater(bundle["best_metrics"]["f1"], 0.95)

        pipe = load_saved_heart_pipeline()
        model = pipe.named_steps["model"]
        params_before = dict(model.get_params())

        good_donor = {
            "id": 1, "name": "Heart Donor Optimal", "organ": "Heart",
            "blood_group": "O+", "age": 32, "gender": "Male", "height_cm": 176.0, "weight": 76.0,
            "lvef": 62.0, "rv_function": "Normal", "infection_status": "No active infection",
            "coronary_status": "No known significant disease", "cardiac_arrest_history": "None",
            "hla_type": "A*26:01; A*11:01; B*35:01; B*44:02; DRB1*16:01; DRB1*07:01",
            "location": "Pune", "harvest_hours": 0.5, "medical_approval": "Yes", "status": "Available",
        }
        good_recip = {
            "id": 10, "name": "Heart Patient Stable", "organ": "Heart",
            "blood_group": "A+", "age": 45, "gender": "Male", "height_cm": 175.0, "weight": 75.0,
            "dsa_status": "Negative", "crossmatch_result": "Negative", "pvr": 2.1, "heart_urgency": "Status 2",
            "hla_type": "A*26:01; A*11:01; B*35:01; B*44:02; DRB1*16:01; DRB1*07:01",
            "location": "Pune", "status": "Waiting",
        }
        res = predict_heart_pair(good_donor, good_recip, pipeline=pipe)
        self.assertTrue(res["is_suitable"])
        self.assertGreater(res["compatibility_score"], 75.0)
        self.assertEqual(res["disclaimer"], HEART_DISCLAIMER_TEXT)
        self.assertEqual(dict(model.get_params()), params_before)

        bad_donor = dict(good_donor, id=2, name="Heart Donor Low LVEF", lvef=35.0, rv_function="Severe dysfunction", coronary_status="Significant coronary disease")
        rep = rank_heart_donors_for_recipient(good_recip, [bad_donor, good_donor], pipeline=pipe, require_eligibility=True)
        self.assertEqual(rep["eligible_count"], 1)
        self.assertEqual(rep["ineligible_filtered"], 1)
        self.assertEqual(rep["top_candidate"]["donor_name"], "Heart Donor Optimal")


class HeartWebWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": False,
        })
        self.ctx = self.app.app_context()
        self.ctx.push()
        self.client = self.app.test_client()

        from werkzeug.security import generate_password_hash
        self.doc = User(name="Dr. Heart", email="dr_h@lifelink.ai", password=generate_password_hash("pass123"), role="Doctor", hospital="Pune Heart")
        self.admin = User(name="Admin Heart", email="admin_h@lifelink.ai", password=generate_password_hash("pass123"), role="Admin", hospital="HQ")
        db.session.add_all([self.doc, self.admin])
        db.session.flush()
        db.session.add(UserProfile(user_id=self.doc.id, verification_status="Verified", account_status="Active"))
        db.session.add(UserProfile(user_id=self.admin.id, verification_status="Verified", account_status="Active"))
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def _login(self, email):
        return self.client.post("/login", data={"email": email, "password": "pass123"}, follow_redirects=True)

    def test_register_kidney_and_heart_separately_and_match_flow(self):
        # 1. Register Heart Donor via /register (uses saved model for schema check, no retraining)
        r1 = self.client.post("/register", data={
            "role": "Donor",
            "organ": "Heart",
            "name": "Heart Donor Alpha",
            "email": "hdonor@lifelink.ai",
            "password": "password123",
            "phone": "9999999901",
            "government_id": "GOV-HD-1",
            "address": "Pune",
            "age": "30",
            "blood_group": "O+",
            "location": "Pune",
            "weight": "75.0",
            "donor_gender": "Male",
            "donor_height": "176.0",
            "donor_lvef": "62.0",
            "donor_rv_function": "Normal",
            "donor_infection_status": "No active infection",
            "donor_coronary_status": "No known significant disease",
            "donor_cardiac_arrest_history": "None",
            "medical_approval": "Yes",
            "harvest_hours": "0.5",
        }, follow_redirects=True)
        self.assertEqual(r1.status_code, 200)
        hd = Donor.query.filter_by(name="Heart Donor Alpha", organ="Heart").first()
        self.assertIsNotNone(hd)
        self.assertIsNotNone(hd.heart_profile)
        self.assertAlmostEqual(hd.heart_profile.lvef, 62.0)

        # 2. Register Heart Recipient via /register
        r2 = self.client.post("/register", data={
            "role": "Recipient",
            "organ": "Heart",
            "name": "Heart Recipient Beta",
            "email": "hrecip@lifelink.ai",
            "password": "password123",
            "phone": "9999999902",
            "government_id": "GOV-HR-1",
            "address": "Pune",
            "age": "42",
            "blood_group": "A+",
            "location": "Pune",
            "weight": "74.0",
            "recipient_gender": "Male",
            "recipient_height": "174.0",
            "recipient_dsa_status": "Negative",
            "crossmatch_result": "Negative",
            "recipient_pvr": "2.1",
            "recipient_urgency": "Status 2",
            "waiting_days": "90",
        }, follow_redirects=True)
        self.assertEqual(r2.status_code, 200)
        hr = Recipient.query.filter_by(name="Heart Recipient Beta", organ="Heart").first()
        self.assertIsNotNone(hr)
        self.assertIsNotNone(hr.heart_profile)
        self.assertAlmostEqual(hr.heart_profile.pvr, 2.1)

        # 3. Also register a Kidney Donor to verify complete separation in same DB
        r3 = self.client.post("/register", data={
            "role": "Donor",
            "organ": "Kidney",
            "name": "Kidney Donor Gamma",
            "email": "kdonor@lifelink.ai",
            "password": "password123",
            "phone": "9999999903",
            "government_id": "GOV-KD-1",
            "address": "Pune",
            "age": "35",
            "blood_group": "A+",
            "location": "Pune",
            "weight": "66.0",
            "organ_health_score": "0.92",
            "medical_approval": "Yes",
            "organ_condition_alert": "Normal",
            "hla_match": "90",
            "antibodies": "10",
            "medical_history": "12",
            "harvest_hours": "2.0",
        }, follow_redirects=True)
        self.assertEqual(r3.status_code, 200)
        kd = Donor.query.filter_by(name="Kidney Donor Gamma", organ="Kidney").first()
        self.assertIsNotNone(kd)
        self.assertIsNone(kd.heart_profile)

        # Verify Kidney donor is ineligible for Heart recipient (organ mismatch)
        self.assertFalse(eligibility_details(kd, hr)["organ_match"])

        # Admin verifies the newly registered donor and recipient accounts before clinical matching
        self._login("admin_h@lifelink.ai")
        for reg_email in ("hdonor@lifelink.ai", "hrecip@lifelink.ai", "kdonor@lifelink.ai"):
            reg_u = User.query.filter_by(email=reg_email).first()
            self.client.post(f"/security/user/{reg_u.id}/verification/decision", data={"decision": "APPROVE", "remarks": "Verified test user"})

        # 4. Login as Doctor -> run /matching?organ=Heart&recipient_id=hr.id
        self._login("dr_h@lifelink.ai")
        resp_match = self.client.get(f"/matching?organ=Heart&recipient_id={hr.id}")
        self.assertEqual(resp_match.status_code, 200)
        body = resp_match.data.decode("utf-8")
        self.assertIn("Heart Donor Alpha", body)
        self.assertNotIn("Kidney Donor Gamma", body)
        self.assertIn("Heart Clinical Screening", body)
        for hidden_model in ["Random Forest", "HistGradientBoosting", "XGBoost"]:
            self.assertNotIn(hidden_model, body)

        # 5. API prediction & ranking endpoints
        api_pred = self.client.post("/api/predict-heart-pair", json={"donor_id": hd.id, "recipient_id": hr.id})
        self.assertEqual(api_pred.status_code, 200)
        self.assertTrue(api_pred.get_json()["is_suitable"])

        api_rank = self.client.post("/api/rank-heart-donors", json={"recipient_id": hr.id})
        self.assertEqual(api_rank.status_code, 200)
        self.assertEqual(api_rank.get_json()["top_candidate"]["donor_name"], "Heart Donor Alpha")

        # 6. Send Heart match for doctor review & doctor approves
        resp_send = self.client.post(f"/match/{hd.id}/{hr.id}", follow_redirects=True)
        self.assertEqual(resp_send.status_code, 200)
        m = Match.query.filter_by(donor_id=hd.id, recipient_id=hr.id).first()
        self.assertIsNotNone(m)
        self.assertEqual(m.workflow_state, "DOCTOR_PENDING")

        resp_app = self.client.post(f"/approve/{m.id}", data={"reason": "Heart LVEF & PHM verified.", "reports_verified": "on"}, follow_redirects=True)
        self.assertEqual(resp_app.status_code, 200)
        db.session.refresh(m)
        self.assertEqual(m.workflow_state, "HOSPITAL_PENDING")
        self.assertEqual(m.doctor_decision, "ACCEPT")

        # 7. Admin dashboard & user pages hide ML model names & model performance metrics
        self._login("admin_h@lifelink.ai")
        admin_dash = self.client.get("/dashboard")
        self.assertEqual(admin_dash.status_code, 200)
        dash_html = admin_dash.data.decode("utf-8")
        for forbidden in ["ACTIVE KIDNEY ML MODEL", "ACTIVE HEART ML MODEL", "Test F1", "ROC-AUC", "HistGradientBoosting", "Random Forest", "XGBoost"]:
            self.assertNotIn(forbidden, dash_html)

        # 8. Transport organ selection differentiates Kidney (24-36h) vs Heart (4-6h) feasibility
        from app.routes import admin_seed
        from app.models import HospitalCapability
        admin_seed()
        t_page = self.client.get("/transport")
        self.assertEqual(t_page.status_code, 200)
        t_html = t_page.data.decode("utf-8")
        self.assertIn("Kidney (24–36 hr)", t_html)
        self.assertIn("Heart (4–6 hr)", t_html)

        pune_cap = HospitalCapability.query.filter_by(city="Pune").first()
        nagpur_cap = HospitalCapability.query.filter_by(city="Nagpur").first()
        self.assertIsNotNone(pune_cap)
        self.assertIsNotNone(nagpur_cap)

        k_route = self.client.post("/api/transport/routes", json={
            "source_hospital_id": pune_cap.hospital_user_id, "dest_hospital_id": nagpur_cap.hospital_user_id, "organ": "Kidney", "harvest_hours": 0, "traffic": "LOW", "mode": "GROUND"
        })
        self.assertEqual(k_route.status_code, 200)
        self.assertTrue(k_route.get_json()["feasibility"]["feasible"])

        h_route = self.client.post("/api/transport/routes", json={
            "source_hospital_id": pune_cap.hospital_user_id, "dest_hospital_id": nagpur_cap.hospital_user_id, "organ": "Heart", "harvest_hours": 0, "traffic": "LOW", "mode": "GROUND"
        })
        self.assertEqual(h_route.status_code, 200)
        self.assertFalse(h_route.get_json()["feasibility"]["feasible"])
        self.assertEqual(h_route.get_json()["feasibility"]["status_tier"], "EXCEEDED")

        # 9. Verify landing, before-report, and factor page do not show ML model names or performance metrics
        for url in ["/", f"/report/before/{m.id}", f"/shap-dashboard?match_id={m.id}"]:
            html = self.client.get(url).data.decode("utf-8")
            for hidden in ["HistGradientBoosting", "Random Forest", "XGBoost", "LightGBM", "ROC-AUC", "PR-AUC", "selected by F1"]:
                self.assertNotIn(hidden, html)

        # 10. Recipient cannot send another donor request once a donor accepts/marks available or a match is active/verified
        from app.models import DonationRequest
        self._login("hrecip@lifelink.ai" if False else "admin_h@lifelink.ai")
        # Create second available Heart donor and verify recipient with active match is locked out
        hd2 = Donor(name="Heart Donor Beta", organ="Heart", blood_group="O+", age=28, weight=72.0, medical_approval="Yes", location="Pune", harvest_hours=0.5, status="Available")
        db.session.add(hd2)
        db.session.flush()
        db.session.add(HeartDonorProfile(donor_id=hd2.id, organ="Heart", gender="Male", height_cm=175.0, bsa=1.87, predicted_heart_mass=185.0, lvef=60.0, rv_function="Normal", infection_status="No active infection", coronary_status="No known significant disease", cardiac_arrest_history="None"))
        hrecip_user = User.query.filter_by(email="hrecip@lifelink.ai").first()
        hrecip_prof = UserProfile.query.filter_by(user_id=hrecip_user.id).first()
        hrecip_prof.verification_status = "Verified"
        # Add a second DonationRequest test state: m is already HOSPITAL_PENDING (active match)
        db.session.commit()
        self.client.post("/login", data={"email": "hrecip@lifelink.ai", "password": "password123"}, follow_redirects=True)
        r_dash = self.client.get("/dashboard").data.decode("utf-8")
        self.assertIn("Request Locked", r_dash)
        r_blocked_post = self.client.post("/patient/send-request", data={"donor_id": hd2.id}, follow_redirects=True)
        self.assertEqual(r_blocked_post.status_code, 200)
        self.assertIsNone(DonationRequest.query.filter_by(recipient_id=hr.id, donor_id=hd2.id).first())


if __name__ == "__main__":
    unittest.main(verbosity=2)
