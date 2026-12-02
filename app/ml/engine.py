import os
from .preprocessing import BASE_FEATURE_COLUMNS, KidneyPreprocessor
from .organ_models import get_bundle, train_kidney
from .heart_models import get_heart_bundle, train_heart
from .heart_preprocessing import HeartPreprocessor, is_heart_abo_compatible
from .heart_prediction import (
    check_heart_mandatory_eligibility,
    load_saved_heart_pipeline,
    predict_heart_pair,
)
from .prediction import (
    _explain_with_shap_or_tree,
    check_mandatory_eligibility,
    load_saved_pipeline,
    predict_donor_recipient_pair,
)

FEATURES = list(BASE_FEATURE_COLUMNS)
MODEL_DIR = os.path.join(os.path.dirname(__file__), "models")
os.makedirs(MODEL_DIR, exist_ok=True)
BEST = os.path.join(MODEL_DIR, "kidney_best.joblib")
METRICS = os.path.join(MODEL_DIR, "kidney_metrics.joblib")
HEART_BEST = os.path.join(MODEL_DIR, "heart_best.joblib")
HEART_METRICS = os.path.join(MODEL_DIR, "heart_metrics.joblib")

ORGANS = {"Kidney": 24, "Heart": 4}
URGENCY = {"Routine": 1, "Normal": 2, "Urgent": 3, "Critical": 4}
HEART_URGENCY = {"Status 1": 6, "Status 2": 5, "Status 3": 4, "Status 4": 3, "Status 5": 2, "Status 6": 1}


def _is_heart_pair(d, r=None):
    do = str(getattr(d, "organ", d.get("organ", "Kidney") if isinstance(d, dict) else "Kidney")).strip().lower()
    ro = str(getattr(r, "organ", r.get("organ", do) if isinstance(r, dict) else do)).strip().lower() if r is not None else do
    return do == "heart" or ro == "heart"


def train(organ="Kidney"):
    """Trains models cleanly on the requested organ's dataset without mixing organ pipelines."""
    if str(organ).strip().lower() == "heart":
        bundle = train_heart()
        return bundle["metrics"], bundle["best_model"]
    bundle = train_kidney()
    return bundle["metrics"], bundle["best_model"]


def load(organ="Kidney"):
    """Loads the frozen organ-specific pipeline without retraining during inference."""
    if str(organ).strip().lower() == "heart":
        return load_saved_heart_pipeline()
    return load_saved_pipeline()


def metrics(organ="Kidney"):
    """Returns evaluation metrics from organ-specific dataset training."""
    if str(organ).strip().lower() == "heart":
        return get_heart_bundle()
    return get_bundle("kidney")


def feature_row(d, r):
    """Converts a Donor and Recipient record into the exact organ-specific training feature DataFrame."""
    if _is_heart_pair(d, r):
        pipe = load("Heart")
        prep = pipe.named_steps.get("prep") if hasattr(pipe, "named_steps") else HeartPreprocessor()
        return prep.pair_to_features(d, r)
    pipe = load("Kidney")
    prep = pipe.named_steps.get("prep") if hasattr(pipe, "named_steps") else KidneyPreprocessor()
    return prep.pair_to_features(d, r)


def blood_compatibility(donor_blood, recipient_blood, organ="Kidney"):
    """Mandatory blood compatibility gate (ABO+Rh for Kidney; ABO for Heart matching)."""
    donor, recipient = str(donor_blood or "").upper(), str(recipient_blood or "").upper()
    if not donor or not recipient:
        return False
    if str(organ).strip().lower() == "heart":
        return is_heart_abo_compatible(donor, recipient)
    abo_d, abo_r = donor[:-1], recipient[:-1]
    rh_d, rh_r = donor[-1:], recipient[-1:]
    abo_ok = {
        "O": {"O", "A", "B", "AB"},
        "A": {"A", "AB"},
        "B": {"B", "AB"},
        "AB": {"AB"},
    }.get(abo_d, set())
    rh_ok = rh_d == "-" or rh_r == "+"
    return abo_r in abo_ok and rh_ok


def eligibility_details(d, r):
    """Mandatory organ-specific medical compatibility & eligibility checks."""
    d_organ = str(getattr(d, "organ", "Kidney")).strip().lower()
    r_organ = str(getattr(r, "organ", "Kidney")).strip().lower()
    if d_organ == "heart" or r_organ == "heart":
        if d_organ != r_organ:
            return {
                "organ_match": False,
                "abo_compatibility": is_heart_abo_compatible(getattr(d, "blood_group", ""), getattr(r, "blood_group", "")),
                "donor_available": getattr(d, "status", "Available") == "Available",
                "recipient_waiting": getattr(r, "status", "Waiting") == "Waiting",
            }
        checks, _ = check_heart_mandatory_eligibility(d, r)
        return checks
    checks = check_mandatory_eligibility(d, r)
    checks["blood_compatibility"] = blood_compatibility(d.blood_group, r.blood_group, organ="Kidney")
    return checks


def eligibility(d, r):
    return all(eligibility_details(d, r).values())


def kidney_predict(d, r):
    """Predicts kidney-pair compatibility probability using the saved kidney_dataset.csv pipeline."""
    try:
        res = predict_donor_recipient_pair(d, r)
        return float(res["probability_suitable"])
    except Exception:
        return None


def heart_predict(d, r):
    """Predicts heart-pair compatibility probability using the saved heart_transplant_matching.csv pipeline."""
    try:
        res = predict_heart_pair(d, r)
        return float(res["probability_suitable"])
    except Exception:
        return None


def score(d, r):
    """Computes organ-specific ML compatibility probability, matching reasons, and explanations."""
    if _is_heart_pair(d, r):
        hres = predict_heart_pair(d, r)
        prob = hres["compatibility_score"] / 100.0
        shap_values = [
            {
                "feature": item["feature"],
                "value": item.get("feature_value", 0.0),
                "impact": item["impact"],
            }
            for item in hres.get("all_feature_contributions", [])
        ]
        raw = hres.get("raw_features_used", {})
        reasons = []
        if raw.get("abo_compatible") == 1 or is_heart_abo_compatible(getattr(d, "blood_group", ""), getattr(r, "blood_group", "")):
            reasons.append(("ABO blood compatibility confirmed", 100.0, "positive"))
        lvef = raw.get("donor_lvef")
        if lvef is not None and float(lvef) >= 50.0:
            reasons.append((f"Preserved donor LVEF ({float(lvef):.1f}% >= 50%)", min(100.0, float(lvef) * 1.4), "positive"))
        phm_r = raw.get("donor_recipient_phm_ratio")
        if phm_r is not None and 0.86 <= float(phm_r) <= 1.30:
            reasons.append((f"Optimal PHM cardiac sizing ratio ({float(phm_r):.2f})", 95.0, "positive"))
        pvr = raw.get("recipient_pvr")
        if pvr is not None and float(pvr) <= 4.5:
            reasons.append((f"Acceptable recipient PVR ({float(pvr):.1f} WU)", max(50.0, 100.0 - float(pvr) * 10.0), "positive"))
        rv = raw.get("donor_rv_function")
        if rv in {"Normal", "Mild dysfunction"}:
            reasons.append((f"Donor RV function: {rv}", 95.0 if rv == "Normal" else 75.0, "positive"))
        isch = raw.get("ischemic_time")
        if isch is not None and float(isch) <= 4.0:
            reasons.append((f"Cold ischemic time {float(isch):.1f}h (<= 4.0h target)", max(50.0, 100.0 - float(isch) * 12.0), "positive"))
        if not reasons:
            reasons.append(("Learned heart_transplant_matching.csv compatibility pattern", prob * 100.0, "positive"))
        return prob * 100.0, reasons, shap_values

    kres = predict_donor_recipient_pair(d, r)
    prob = kres["compatibility_score"] / 100.0
    shap_values = [
        {
            "feature": item["feature"],
            "value": item.get("feature_value", 0.0),
            "impact": item["impact"],
        }
        for item in kres.get("all_feature_contributions", [])
    ]

    raw = kres.get("raw_features_used", {})
    age_gap = abs(float(raw.get("Donor_Age", 0)) - float(raw.get("Patient_Age", 0)))
    weight_diff = abs(float(raw.get("Donor_Weight", 65)) - float(raw.get("Patient_Weight", 65)))
    health_score = float(raw.get("RealTime_Organ_HealthScore", 0.8))

    reasons = []
    if raw.get("Donor_Medical_Approval") == "Yes":
        reasons.append(("Donor medical approval verified", 100.0, "positive"))
    if raw.get("Organ_Condition_Alert") == "Normal":
        reasons.append(("Normal organ condition alert", health_score * 100.0, "positive"))
    if health_score >= 0.65:
        reasons.append(("Organ health score >= 0.65", health_score * 100.0, "positive"))
    if age_gap <= 25:
        reasons.append(("Age gap <= 25 years", max(0.0, 100.0 - age_gap * 2.5), "positive"))
    if weight_diff <= 25:
        reasons.append(("Compatible donor-patient weight", max(0.0, 100.0 - weight_diff * 2.0), "positive"))
    if not reasons:
        reasons.append(("Learned kidney_dataset.csv compatibility pattern", prob * 100.0, "positive"))

    return prob * 100.0, reasons, shap_values


def explain(x, m=None, organ="Kidney"):
    """Generates SHAP local feature contributions using the saved organ-specific pipeline."""
    pipe = m if (m is not None and hasattr(m, "named_steps")) else load(organ)
    prep = pipe.named_steps["prep"]
    model = pipe.named_steps["model"]
    x_trans = prep.transform(x)
    if str(organ).strip().lower() == "heart":
        from .heart_prediction import _explain_heart_prediction
        _, items = _explain_heart_prediction(model, x_trans, prep.get_feature_names_out())
    else:
        _, items = _explain_with_shap_or_tree(model, x_trans, prep.get_feature_names_out())
    return [
        {
            "feature": item["feature"],
            "value": item.get("feature_value", 0.0),
            "impact": item["impact"],
        }
        for item in items
    ]
