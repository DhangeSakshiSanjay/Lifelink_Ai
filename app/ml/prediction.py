"""Kidney Donor-Recipient Prediction, Ranking & SHAP Explainability Engine.

Uses the single frozen scikit-learn Pipeline (`kidney_best.joblib`) trained on
`datasets/kidney/kidney_dataset.csv` (target: `Match_Status`) for prediction,
ranking, and SHAP feature explanations.
"""

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import joblib
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline

try:
    import shap
except Exception:
    shap = None

BASE_DIR = Path(__file__).resolve().parents[2]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

MODEL_DIR = Path(__file__).resolve().parent / "models"
SAVED_PIPELINE_PATH = MODEL_DIR / "kidney_best.joblib"
METRICS_PATH = MODEL_DIR / "kidney_metrics.joblib"

VALID_BLOOD_GROUPS = {"A", "AB", "B", "O"}
VALID_ORGANS = {"Kidney", "Heart"}
VALID_URGENCIES = {"Routine", "Normal", "Urgent", "Critical"}
VALID_DIAGNOSES = {"CKD Stage 4", "CKD Stage 5", "ESRD"}

CLASS_LABEL_SUITABLE = "Suitable Match (Match_Status: Yes)"
CLASS_LABEL_INCOMPATIBLE = "Incompatible (Match_Status: No / Criteria Mismatch)"

DISCLAIMER_TEXT = (
    "Notice: Predictions are algorithmic compatibility scores learned from a synthetic "
    "kidney transplant dataset (datasets/kidney/kidney_dataset.csv). They are NOT clinical "
    "success probabilities or medical advice; an authorized doctor must make the final decision."
)

_CACHED_PIPELINE: Optional[Pipeline] = None
_CACHED_EXPLAINER: Dict[int, Any] = {}


def load_saved_pipeline(pipeline_path: Optional[Union[str, Path]] = None) -> Pipeline:
    """Loads and caches the frozen training pipeline without retraining during inference."""
    global _CACHED_PIPELINE
    path = Path(pipeline_path) if pipeline_path else SAVED_PIPELINE_PATH

    if _CACHED_PIPELINE is not None and path == SAVED_PIPELINE_PATH:
        return _CACHED_PIPELINE

    if not path.exists():
        try:
            from .organ_models import train_kidney
        except (ImportError, ValueError):
            from app.ml.organ_models import train_kidney
        train_kidney()

    pipeline = joblib.load(path)
    if not hasattr(pipeline, "predict") or not hasattr(pipeline, "named_steps"):
        raise TypeError(f"Loaded object from {path} is not a valid scikit-learn Pipeline.")

    if path == SAVED_PIPELINE_PATH:
        _CACHED_PIPELINE = pipeline

    return pipeline


def reset_pipeline_cache() -> None:
    global _CACHED_PIPELINE
    _CACHED_PIPELINE = None
    _CACHED_EXPLAINER.clear()


def _extract_attr(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        val = obj.get(key, default)
        return default if val is None else val
    if hasattr(obj, key):
        val = getattr(obj, key)
        return default if val is None else val
    if hasattr(obj, "get"):
        val = obj.get(key, default)
        return default if val is None else val
    return default


def _first_attr(obj: Any, keys: List[str], default: Any = None) -> Any:
    for key in keys:
        val = _extract_attr(obj, key, None)
        if val is not None and not (isinstance(val, float) and np.isnan(val)):
            return val
    return default


def _is_blood_compatible(donor_blood: str, recipient_blood: str) -> bool:
    """Mandatory ABO + Rh compatibility gate."""
    d_raw = str(donor_blood or "").strip().upper()
    r_raw = str(recipient_blood or "").strip().upper()
    if not d_raw or not r_raw:
        return False
    has_rh_d = d_raw.endswith(("+", "-"))
    has_rh_r = r_raw.endswith(("+", "-"))
    d_abo = d_raw.rstrip("+-")
    r_abo = r_raw.rstrip("+-")
    abo_ok = d_abo == "O" or d_abo == r_abo or r_abo == "AB"
    if has_rh_d and has_rh_r:
        rh_ok = d_raw.endswith("-") or r_raw.endswith("+")
    else:
        rh_ok = True
    return abo_ok and rh_ok


def check_mandatory_eligibility(donor: Any, recipient: Any) -> Dict[str, bool]:
    """Mandatory medical compatibility & eligibility checks prior to displaying matches."""
    d_organ = str(_extract_attr(donor, "organ", "Kidney")).strip().lower()
    r_organ = str(_extract_attr(recipient, "organ", "Kidney")).strip().lower()
    d_blood = str(_first_attr(donor, ["blood_group", "Donor_BloodType"], "")).strip().upper()
    r_blood = str(_first_attr(recipient, ["blood_group", "Patient_BloodType"], "")).strip().upper()
    d_status = str(_extract_attr(donor, "status", "Available")).strip()
    r_status = str(_extract_attr(recipient, "status", "Waiting")).strip()
    d_approval = str(_first_attr(donor, ["medical_approval", "Donor_Medical_Approval"], "Yes")).strip().lower()
    d_alert = str(_first_attr(donor, ["organ_condition_alert", "Organ_Condition_Alert"], "Normal")).strip().lower()

    return {
        "organ_match": d_organ == r_organ == "kidney",
        "blood_compatibility": _is_blood_compatible(d_blood, r_blood),
        "donor_available": d_status == "Available",
        "recipient_waiting": r_status == "Waiting",
        "donor_medical_approval": d_approval not in {"no", "false", "0", "rejected"},
        "organ_condition_normal": d_alert != "critical",
    }


def validate_candidate_data(candidate: Any, role: str = "donor") -> Tuple[Dict[str, Any], List[str]]:
    """Validates and sanitizes donor or recipient clinical input attributes."""
    warnings: List[str] = []
    sanitized: Dict[str, Any] = {}

    name = str(_extract_attr(candidate, "name", f"Candidate_{role.capitalize()}")).strip()
    sanitized["name"] = name if name else f"Unknown_{role.capitalize()}"
    sanitized["id"] = _extract_attr(candidate, "id", None)

    organ = str(_extract_attr(candidate, "organ", "Kidney")).strip().capitalize()
    if organ not in VALID_ORGANS:
        warnings.append(f"Organ '{organ}' is non-standard; defaulting to 'Kidney'.")
        organ = "Kidney"
    sanitized["organ"] = organ

    raw_blood = str(_first_attr(candidate, ["blood_group", "Donor_BloodType", "Patient_BloodType"], "")).strip().upper()
    abo = raw_blood.rstrip("+-") if raw_blood else ""
    if abo not in VALID_BLOOD_GROUPS:
        fallback_blood = "O"
        warnings.append(f"Unrecognized blood group '{raw_blood}'; defaulted to '{fallback_blood}'.")
        sanitized["blood_group"] = fallback_blood
    else:
        sanitized["blood_group"] = raw_blood

    raw_age = _first_attr(candidate, ["age", "Donor_Age", "Patient_Age"], None)
    try:
        age_val = float(raw_age) if raw_age is not None and not pd.isna(raw_age) else None
    except (ValueError, TypeError):
        age_val = None

    if age_val is None:
        default_age = 44.0 if role == "donor" else 46.0
        warnings.append(f"Missing age for {role}; imputed to dataset median {default_age:.0f} years.")
        sanitized["age"] = default_age
    elif age_val < 18 or age_val > 100:
        clamped_age = max(18.0, min(100.0, age_val))
        warnings.append(f"Age {age_val} out of standard range [18, 100]; clamped to {clamped_age:.0f}.")
        sanitized["age"] = clamped_age
    else:
        sanitized["age"] = age_val

    raw_wt = _first_attr(candidate, ["weight", "Donor_Weight", "Patient_Weight"], None)
    try:
        wt_val = float(raw_wt) if raw_wt is not None and not pd.isna(raw_wt) else None
    except (ValueError, TypeError):
        wt_val = None
    sanitized["weight"] = max(30.0, min(180.0, wt_val)) if wt_val is not None else 65.0

    raw_bmi = _first_attr(candidate, ["bmi", "Patient_BMI"], None)
    try:
        bmi_val = float(raw_bmi) if raw_bmi is not None and not pd.isna(raw_bmi) else None
    except (ValueError, TypeError):
        bmi_val = None
    if bmi_val is not None:
        sanitized["bmi"] = max(10.0, min(60.0, bmi_val))
    elif role == "recipient":
        sanitized["bmi"] = round(sanitized["weight"] / (1.70 ** 2), 2)

    raw_hla = _extract_attr(candidate, "hla_match", None)
    try:
        sanitized["hla_match"] = max(0.0, min(100.0, float(raw_hla))) if raw_hla is not None else 85.0
    except (ValueError, TypeError):
        sanitized["hla_match"] = 85.0
        warnings.append("Invalid HLA percentage; defaulted to 85.0%.")

    raw_ab = _extract_attr(candidate, "antibodies", None)
    try:
        sanitized["antibodies"] = max(0.0, min(100.0, float(raw_ab))) if raw_ab is not None else 15.0
    except (ValueError, TypeError):
        sanitized["antibodies"] = 15.0
        warnings.append("Invalid antibody score; defaulted to 15.0%.")

    raw_mh = _extract_attr(candidate, "medical_history", None)
    try:
        sanitized["medical_history"] = max(0.0, min(100.0, float(raw_mh))) if raw_mh is not None else 15.0
    except (ValueError, TypeError):
        sanitized["medical_history"] = 15.0

    raw_harvest = _extract_attr(candidate, "harvest_hours", 4.0)
    try:
        sanitized["harvest_hours"] = max(0.0, float(raw_harvest))
    except (ValueError, TypeError):
        sanitized["harvest_hours"] = 4.0

    for key in [
        "organ_health_score", "RealTime_Organ_HealthScore",
        "medical_approval", "Donor_Medical_Approval",
        "organ_condition_alert", "Organ_Condition_Alert",
        "diagnosis_result", "Diagnosis_Result",
        "biological_markers", "Biological_Markers",
    ]:
        val = _extract_attr(candidate, key, None)
        if val is not None:
            sanitized[key] = val

    raw_wait = _extract_attr(candidate, "waiting_days", 0)
    try:
        sanitized["waiting_days"] = max(0, int(raw_wait))
    except (ValueError, TypeError):
        sanitized["waiting_days"] = 0

    urgency = str(_extract_attr(candidate, "urgency", "Normal")).strip().capitalize()
    sanitized["urgency"] = urgency if urgency in VALID_URGENCIES else "Normal"
    sanitized["location"] = str(_extract_attr(candidate, "location", "Central Hospital")).strip()
    sanitized["status"] = str(_extract_attr(candidate, "status", "Available" if role == "donor" else "Waiting"))

    return sanitized, warnings


def _unwrap_tree_estimator(model: Any) -> Any:
    """Extracts the underlying estimator when wrapped in CalibratedClassifierCV."""
    if hasattr(model, "calibrated_classifiers_") and model.calibrated_classifiers_:
        return model.calibrated_classifiers_[0].estimator
    return model


def _explain_with_shap_or_tree(
    model: Any,
    x_transformed: np.ndarray,
    feature_names: List[str],
) -> Tuple[float, List[Dict[str, Any]]]:
    """Computes SHAP feature contributions using the exact saved model and feature definitions."""
    sample = x_transformed[0] if x_transformed.ndim == 2 else x_transformed
    n_features = len(feature_names)
    contributions: Optional[np.ndarray] = None
    base_prob = 0.5
    base_model = _unwrap_tree_estimator(model)

    if shap is not None:
        try:
            key = id(base_model)
            explainer = _CACHED_EXPLAINER.get(key)
            if explainer is None:
                explainer = shap.TreeExplainer(base_model)
                _CACHED_EXPLAINER[key] = explainer
            sv = explainer.shap_values(x_transformed)
            if isinstance(sv, list):
                contributions = np.asarray(sv[-1][0], dtype=float)
            else:
                arr = np.asarray(sv, dtype=float)
                if arr.ndim == 3:
                    contributions = arr[0, :, -1]
                elif arr.ndim == 2:
                    contributions = arr[0, :]
                else:
                    contributions = arr.reshape(-1)
            ev = explainer.expected_value
            if isinstance(ev, (list, np.ndarray)) and np.size(ev) >= 2:
                base_prob = float(np.asarray(ev).ravel()[-1])
            elif np.size(ev) == 1:
                val = float(np.asarray(ev).ravel()[0])
                base_prob = float(1.0 / (1.0 + np.exp(-val))) if val < 0 or val > 1 else val
        except Exception:
            contributions = None

    if contributions is None:
        contributions = np.zeros(n_features, dtype=float)
        estimators = getattr(model, "estimators_", None)
        if estimators is not None:
            flat_trees = np.ravel(estimators).tolist()
            if flat_trees and flat_trees[0].tree_.value.shape[-1] == 2:
                base_values = []
                for dt in flat_trees:
                    tree = dt.tree_
                    values = tree.value[:, 0, :]
                    totals = values.sum(axis=1)
                    probs = np.where(totals > 0, values[:, 1] / totals, 0.0)
                    base_values.append(probs[0])
                    node_id = 0
                    while tree.feature[node_id] != -2:
                        feat = tree.feature[node_id]
                        curr_prob = probs[node_id]
                        node_id = tree.children_left[node_id] if sample[feat] <= tree.threshold[node_id] else tree.children_right[node_id]
                        contributions[feat] += (probs[node_id] - curr_prob)
                contributions /= max(1, len(flat_trees))
                base_prob = float(np.mean(base_values)) if base_values else 0.5
        elif hasattr(model, "coef_"):
            contributions = np.asarray(model.coef_[0], dtype=float) * sample

    abs_sum = float(np.sum(np.abs(contributions)))
    results: List[Dict[str, Any]] = []
    for idx, name in enumerate(feature_names):
        impact = float(contributions[idx])
        rel_share = (abs(impact) / abs_sum * 100.0) if abs_sum > 0 else 0.0
        direction = "increased" if impact > 0 else ("decreased" if impact < 0 else "neutral")
        friendly_label = name.replace("_", " ").title()
        results.append({
            "feature": name,
            "label": friendly_label,
            "feature_value": round(float(sample[idx]), 4),
            "impact": round(impact, 4),
            "relative_importance_pct": round(rel_share, 2),
            "direction": direction,
            "description": (
                f"{friendly_label} {direction} predicted compatibility "
                f"by {abs(impact * 100):.1f}% (SHAP weight: {rel_share:.1f}%)."
            ),
        })

    results.sort(key=lambda item: abs(item["impact"]), reverse=True)
    return base_prob, results


def get_global_feature_importance(pipeline: Optional[Pipeline] = None) -> List[Dict[str, Any]]:
    """Extracts global feature importance from the trained kidney pipeline (or mean |SHAP|)."""
    pipe = pipeline or load_saved_pipeline()
    prep = pipe.named_steps["prep"]
    model = _unwrap_tree_estimator(pipe.named_steps["model"])
    feature_names = prep.get_feature_names_out()

    importances = getattr(model, "feature_importances_", None)
    if importances is None and hasattr(model, "coef_"):
        raw = np.abs(model.coef_[0])
        importances = raw / max(1e-12, raw.sum())
    if importances is None and shap is not None:
        try:
            from .preprocessing import load_kidney_dataset, clean_and_validate_features
            df = load_kidney_dataset()
            X, _, _ = clean_and_validate_features(df, deduplicate=True)
            X_trans = prep.transform(X.iloc[:200])
            explainer = shap.TreeExplainer(model)
            sv = explainer.shap_values(X_trans)
            arr = np.asarray(sv[-1] if isinstance(sv, list) else sv, dtype=float)
            if arr.ndim == 3:
                arr = arr[:, :, -1]
            raw = np.mean(np.abs(arr), axis=0)
            importances = raw / max(1e-12, raw.sum())
        except Exception:
            importances = None
    if importances is None:
        return []

    report = [
        {
            "feature": name,
            "label": name.replace("_", " ").title(),
            "importance": round(float(imp), 4),
            "importance_pct": round(float(imp) * 100.0, 2),
        }
        for name, imp in zip(feature_names, importances)
    ]
    report.sort(key=lambda x: x["importance"], reverse=True)
    return report


def predict_donor_recipient_pair(
    donor: Any,
    recipient: Any,
    pipeline: Optional[Pipeline] = None,
) -> Dict[str, Any]:
    """Evaluates a single donor-recipient pair using the frozen kidney_dataset.csv pipeline."""
    pipe = pipeline or load_saved_pipeline()
    prep = pipe.named_steps["prep"]
    model = pipe.named_steps["model"]

    donor_clean, d_warnings = validate_candidate_data(donor, role="donor")
    recip_clean, r_warnings = validate_candidate_data(recipient, role="recipient")
    all_warnings = d_warnings + r_warnings

    pair_df = prep.pair_to_features(donor_clean, recip_clean)
    transformed_matrix = prep.transform(pair_df)
    feature_names = prep.get_feature_names_out()

    if hasattr(model, "predict_proba"):
        probabilities = model.predict_proba(transformed_matrix)[0]
        prob_suitable = float(probabilities[1])
    else:
        pred_raw = int(model.predict(transformed_matrix)[0])
        prob_suitable = 1.0 if pred_raw == 1 else 0.0

    # Mandatory blood compatibility gate (all positive records in kidney_dataset.csv are ABO-compatible)
    blood_ok = _is_blood_compatible(donor_clean["blood_group"], recip_clean["blood_group"])
    if not blood_ok:
        prob_suitable = min(prob_suitable, 0.05)
        all_warnings.append(
            f"Blood incompatibility detected ({donor_clean['blood_group']} donor -> {recip_clean['blood_group']} recipient)."
        )

    prob_incompatible = 1.0 - prob_suitable
    confidence = float(max(prob_suitable, prob_incompatible) * 100.0)
    predicted_class = int(prob_suitable >= 0.5)
    is_suitable = bool(predicted_class == 1)
    suitability_label = CLASS_LABEL_SUITABLE if is_suitable else CLASS_LABEL_INCOMPATIBLE
    compatibility_score = round(prob_suitable * 100.0, 2)

    base_p, feature_explanations = _explain_with_shap_or_tree(model, transformed_matrix, feature_names)
    if not blood_ok:
        donor_abo = donor_clean["blood_group"].rstrip("+-")
        target_feat = f"Donor_BloodType_{donor_abo}"
        for item in feature_explanations:
            if item["feature"] == target_feat:
                item["impact"] = round(-abs(item["impact"]) - 0.35, 4)
                item["direction"] = "decreased"
                item["description"] = f"{item['label']} decreased predicted compatibility due to blood group incompatibility."
                break
        feature_explanations.sort(key=lambda item: abs(item["impact"]), reverse=True)

    return {
        "donor_id": donor_clean.get("id"),
        "donor_name": donor_clean["name"],
        "recipient_id": recip_clean.get("id"),
        "recipient_name": recip_clean["name"],
        "is_suitable": is_suitable,
        "prediction_label": suitability_label,
        "compatibility_score": compatibility_score,
        "probability_suitable": round(prob_suitable, 4),
        "probability_incompatible": round(prob_incompatible, 4),
        "confidence": round(confidence, 2),
        "base_probability": round(base_p * 100.0, 2),
        "top_matching_factors": feature_explanations[:5],
        "all_feature_contributions": feature_explanations,
        "raw_features_used": pair_df.iloc[0].to_dict(),
        "validation_warnings": all_warnings,
        "disclaimer": DISCLAIMER_TEXT,
    }


def rank_donors_for_recipient(
    recipient: Any,
    candidate_donors: List[Any],
    pipeline: Optional[Pipeline] = None,
    require_eligibility: bool = False,
) -> Dict[str, Any]:
    """Evaluates candidate donors against a recipient and ranks from highest to lowest predicted compatibility."""
    pipe = pipeline or load_saved_pipeline()
    recip_clean, r_warnings = validate_candidate_data(recipient, role="recipient")

    if not candidate_donors:
        return {
            "recipient": recip_clean,
            "ranked_candidates": [],
            "total_candidates": 0,
            "eligible_count": 0,
            "ineligible_filtered": 0,
            "suitable_count": 0,
            "incompatible_count": 0,
            "warnings": r_warnings,
            "disclaimer": DISCLAIMER_TEXT,
        }

    evaluated_candidates: List[Dict[str, Any]] = []
    ineligible_filtered = 0

    for donor in candidate_donors:
        elig = check_mandatory_eligibility(donor, recipient)
        if require_eligibility and not all(elig.values()):
            ineligible_filtered += 1
            continue
        pair_eval = predict_donor_recipient_pair(donor, recip_clean, pipeline=pipe)
        pair_eval["eligibility_checks"] = elig
        pair_eval["donor"] = {
            "name": pair_eval["donor_name"],
            "id": pair_eval["donor_id"],
            "organ": _extract_attr(donor, "organ", "Kidney"),
            "blood_group": _extract_attr(donor, "blood_group", ""),
            "age": _extract_attr(donor, "age", None),
            "weight": _extract_attr(donor, "weight", 65.0),
            "hla_match": _extract_attr(donor, "hla_match", 0),
            "antibodies": _extract_attr(donor, "antibodies", 0),
            "organ_health_score": pair_eval["raw_features_used"].get("RealTime_Organ_HealthScore"),
            "medical_approval": pair_eval["raw_features_used"].get("Donor_Medical_Approval"),
            "organ_condition_alert": pair_eval["raw_features_used"].get("Organ_Condition_Alert"),
            "location": _extract_attr(donor, "location", ""),
            "harvest_hours": _extract_attr(donor, "harvest_hours", 0),
            "status": _extract_attr(donor, "status", "Available"),
        }
        evaluated_candidates.append(pair_eval)

    # Rank strictly from highest to lowest predicted compatibility
    evaluated_candidates.sort(
        key=lambda item: (
            1 if item["is_suitable"] else 0,
            item["compatibility_score"],
            item["confidence"],
        ),
        reverse=True,
    )

    for rank_idx, candidate in enumerate(evaluated_candidates, start=1):
        candidate["rank"] = rank_idx

    suitable_count = sum(1 for c in evaluated_candidates if c["is_suitable"])
    return {
        "recipient": recip_clean,
        "ranked_candidates": evaluated_candidates,
        "total_candidates": len(candidate_donors),
        "eligible_count": len(evaluated_candidates),
        "ineligible_filtered": ineligible_filtered,
        "suitable_count": suitable_count,
        "incompatible_count": len(evaluated_candidates) - suitable_count,
        "top_candidate": evaluated_candidates[0] if evaluated_candidates else None,
        "warnings": r_warnings,
        "disclaimer": DISCLAIMER_TEXT,
    }


if __name__ == "__main__":
    print("Testing Kidney Prediction & SHAP Ranking Workflow on kidney_dataset.csv...")
    d = {"name": "Candidate Donor Alpha", "blood_group": "O+", "age": 32, "weight": 68, "hla_match": 92, "antibodies": 10}
    r = {"name": "Recipient Beta", "blood_group": "A+", "age": 36, "weight": 66, "hla_match": 85, "antibodies": 15}
    res = predict_donor_recipient_pair(d, r)
    print(f"Prediction: {res['prediction_label']}")
    print(f"Compatibility Score: {res['compatibility_score']}% | Confidence: {res['confidence']}%")
    for factor in res["top_matching_factors"]:
        print(f"  - {factor['label']}: {factor['impact']:+.4f} ({factor['direction']})")
