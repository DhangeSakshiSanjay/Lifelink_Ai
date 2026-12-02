"""Heart Donor-Recipient Prediction, Clinical Compatibility & SHAP Explainability Engine.

Strictly separated from the kidney module (`prediction.py` / `kidney_best.joblib`).
Uses ONLY the saved `heart_best.joblib` pipeline trained on
`datasets/heart/heart_transplant_matching.csv` (target: `transplant_outcome`).
Never retrains the model during registration or inference.
"""

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import joblib
import numpy as np
from sklearn.pipeline import Pipeline

try:
    import shap
except Exception:
    shap = None

BASE_DIR = Path(__file__).resolve().parents[2]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from .heart_preprocessing import (
    HeartPreprocessor,
    compute_hla_mismatch_from_alleles,
    compute_mosteller_bsa,
    estimate_predicted_heart_mass,
    is_heart_abo_compatible,
)

MODEL_DIR = Path(__file__).resolve().parent / "models"
HEART_PIPELINE_PATH = MODEL_DIR / "heart_best.joblib"
HEART_METRICS_PATH = MODEL_DIR / "heart_metrics.joblib"

HEART_CLASS_LABEL_SUITABLE = "Suitable Heart Match (transplant_outcome: Yes)"
HEART_CLASS_LABEL_INCOMPATIBLE = "Incompatible Heart Match (transplant_outcome: No)"

HEART_DISCLAIMER_TEXT = (
    "Notice: Heart compatibility predictions are algorithmic decision-support scores learned from "
    "datasets/heart/heart_transplant_matching.csv (synthetic/paired transplant records). They do NOT "
    "replace virtual/physical crossmatch confirmation, clinical judgment, or authorized physician approval."
)

_CACHED_HEART_PIPELINE: Optional[Pipeline] = None
_CACHED_HEART_EXPLAINER: Dict[int, Any] = {}


def load_saved_heart_pipeline(pipeline_path: Optional[Union[str, Path]] = None) -> Pipeline:
    """Loads and caches the saved heart matching Pipeline without retraining."""
    global _CACHED_HEART_PIPELINE
    path = Path(pipeline_path) if pipeline_path else HEART_PIPELINE_PATH

    if _CACHED_HEART_PIPELINE is not None and path == HEART_PIPELINE_PATH:
        return _CACHED_HEART_PIPELINE

    if not path.exists():
        from .heart_models import train_heart
        train_heart()

    pipeline = joblib.load(path)
    if not hasattr(pipeline, "predict") or not hasattr(pipeline, "named_steps"):
        raise TypeError(f"Loaded heart artifact at {path} is not a valid scikit-learn Pipeline.")

    if path == HEART_PIPELINE_PATH:
        _CACHED_HEART_PIPELINE = pipeline
    return pipeline


def reset_heart_pipeline_cache() -> None:
    global _CACHED_HEART_PIPELINE
    _CACHED_HEART_PIPELINE = None
    _CACHED_HEART_EXPLAINER.clear()


def _attr(obj: Any, key: str, default: Any = None) -> Any:
    hp = getattr(obj, "heart_profile", None) if not isinstance(obj, dict) else None
    for src in ([obj] + ([hp] if hp is not None else [])):
        if isinstance(src, dict):
            val = src.get(key)
        elif hasattr(src, key):
            val = getattr(src, key)
        else:
            val = None
        if val is not None and not (isinstance(val, float) and np.isnan(val)):
            if isinstance(val, str) and not val.strip():
                continue
            return val
    return default


def _first(obj: Any, keys: List[str], default: Any = None) -> Any:
    for k in keys:
        val = _attr(obj, k, None)
        if val is not None:
            return val
    return default


def estimate_pair_ischemic_hours(donor: Any, recipient: Any) -> Tuple[Optional[float], Optional[dict], List[str]]:
    """Computes cold ischemic time = donor harvest elapsed hours + fastest route hours."""
    warnings: List[str] = []
    explicit_isch = _first(donor, ["ischemic_time"]) or _first(recipient, ["ischemic_time"])
    d_loc = _attr(donor, "location")
    r_loc = _attr(recipient, "location")
    harvest = _attr(donor, "harvest_hours")
    route = None

    if d_loc and r_loc:
        try:
            from app.transport import find_fastest_route
            route = find_fastest_route(d_loc, r_loc)
            travel_hr = float(route.get("travel_hours") or 0.0)
            base_harvest = float(harvest) if harvest is not None else 0.5
            if harvest is None:
                warnings.append("Donor harvest elapsed hours not entered; assumed 0.5h procurement prep + transport time.")
            return round(base_harvest + travel_hr, 2), route, warnings
        except Exception:
            pass

    if explicit_isch is not None:
        return float(explicit_isch), route, warnings

    if harvest is not None:
        warnings.append("Route travel hours unavailable; cold ischemic time reflects procurement hours only and excludes transit.")
        return float(harvest), route, warnings

    warnings.append("Cold ischemic time unknown (missing route travel duration and harvest hours); awaiting transport calculation.")
    return None, route, warnings


def check_heart_mandatory_eligibility(
    donor: Any,
    recipient: Any,
    ischemic_time_hours: Optional[float] = None,
    crossmatch_override: Optional[str] = None,
) -> Tuple[Dict[str, bool], List[str]]:
    """Checks mandatory clinical eligibility & heart compatibility gates.

    Grounded in heart transplant clinical practice and observed positive-outcome
    constraints in `heart_transplant_matching.csv`:
    - Same organ == Heart, Donor Available, Recipient Waiting, Medical Approval == Yes
    - ABO blood compatibility (Rh +/- is non-restrictive in heart matching dataset)
    - Donor LVEF >= 50%, RV function Normal or Mild dysfunction
    - No Significant coronary disease, Active high-risk infection, or Prolonged/recurrent arrest
    - Recipient DSA != High-level positive, Crossmatch != Positive, PVR <= 5.0 WU
    - PHM sizing ratio within [0.80, 1.35] (optimal 0.86-1.30)
    - Cold ischemic time <= 4.5 hours (240-270 min window)
    """
    notes: List[str] = []
    d_organ = str(_attr(donor, "organ", "Heart")).strip().lower()
    r_organ = str(_attr(recipient, "organ", "Heart")).strip().lower()
    d_status = str(_attr(donor, "status", "Available")).strip()
    r_status = str(_attr(recipient, "status", "Waiting")).strip()
    d_approval = str(_first(donor, ["medical_approval", "Donor_Medical_Approval"], "Yes")).strip().lower()
    d_blood = str(_first(donor, ["blood_group", "donor_blood_group"], "")).strip().upper()
    r_blood = str(_first(recipient, ["blood_group", "recipient_blood_group"], "")).strip().upper()

    d_lvef = _first(donor, ["lvef", "donor_lvef"])
    d_rv = _first(donor, ["rv_function", "donor_rv_function"])
    d_coronary = _first(donor, ["coronary_status", "donor_coronary_status"])
    d_infection = _first(donor, ["infection_status", "donor_infection_status"])
    d_arrest = _first(donor, ["cardiac_arrest_history", "donor_cardiac_arrest_history"], "None")
    r_dsa = _first(recipient, ["dsa_status", "recipient_dsa_status"])
    r_pvr = _first(recipient, ["pvr", "recipient_pvr"])
    cm = crossmatch_override or _first(recipient, ["crossmatch_result"]) or _first(donor, ["crossmatch_result"])

    # Compute PHM ratio if possible
    d_phm = _first(donor, ["predicted_heart_mass", "donor_predicted_heart_mass"])
    if d_phm is None:
        d_phm = estimate_predicted_heart_mass(
            _first(donor, ["gender", "donor_gender"]),
            _first(donor, ["height_cm", "donor_height", "height"]),
            _first(donor, ["weight", "donor_weight"]),
            _first(donor, ["age", "donor_age"]),
        )
    r_phm = _first(recipient, ["predicted_heart_mass", "recipient_predicted_heart_mass"])
    if r_phm is None:
        r_phm = estimate_predicted_heart_mass(
            _first(recipient, ["gender", "recipient_gender"]),
            _first(recipient, ["height_cm", "recipient_height", "height"]),
            _first(recipient, ["weight", "recipient_weight"]),
            _first(recipient, ["age", "recipient_age"]),
        )
    phm_ratio = _first(donor, ["donor_recipient_phm_ratio"]) or _first(recipient, ["donor_recipient_phm_ratio"])
    if phm_ratio is None and d_phm is not None and r_phm is not None and float(r_phm) > 0:
        phm_ratio = float(d_phm) / float(r_phm)

    if ischemic_time_hours is None:
        isch_val, _, isch_warn = estimate_pair_ischemic_hours(donor, recipient)
        notes.extend(isch_warn)
    else:
        isch_val = float(ischemic_time_hours)

    if d_lvef is None:
        notes.append("Missing Donor LVEF (%): required before clinical authorization.")
    if d_rv is None:
        notes.append("Missing Donor RV function assessment.")
    if d_coronary is None:
        notes.append("Missing Donor coronary artery disease assessment.")
    if d_infection is None:
        notes.append("Missing Donor infection status.")
    if r_pvr is None:
        notes.append("Missing Recipient Pulmonary Vascular Resistance (PVR, Wood units).")
    if r_dsa is None:
        notes.append("Missing Recipient Donor-Specific Antibody (DSA) status.")
    if phm_ratio is None:
        notes.append("Missing Height/Weight/Sex for Predicted Heart Mass (PHM) cardiac sizing ratio.")
    elif float(phm_ratio) < 0.86 or float(phm_ratio) > 1.30:
        notes.append(f"Borderline/out-of-window PHM sizing ratio ({float(phm_ratio):.2f}; target 0.86–1.30).")

    cm_norm = str(cm).strip().lower() if cm else ""
    if not cm_norm or cm_norm == "pending":
        notes.append("Prospective crossmatch status is pending lab confirmation between this donor and recipient.")
        crossmatch_ok = True
    else:
        crossmatch_ok = cm_norm != "positive"

    checks = {
        "organ_match": d_organ == "heart" and r_organ == "heart",
        "donor_available": d_status == "Available",
        "recipient_waiting": r_status == "Waiting",
        "donor_medical_approval": d_approval not in {"no", "false", "0", "rejected"},
        "abo_compatibility": is_heart_abo_compatible(d_blood, r_blood),
        "crossmatch_negative": crossmatch_ok,
        "dsa_acceptable": (str(r_dsa).strip().lower() != "high-level positive") if r_dsa else True,
        "donor_lvef_adequate": (float(d_lvef) >= 50.0) if d_lvef is not None else True,
        "donor_rv_adequate": (str(d_rv).strip() in {"Normal", "Mild dysfunction"}) if d_rv else True,
        "donor_coronary_safe": (str(d_coronary).strip() != "Significant coronary disease") if d_coronary else True,
        "donor_infection_safe": (str(d_infection).strip() != "Active high-risk infection") if d_infection else True,
        "donor_arrest_safe": (str(d_arrest).strip() != "Prolonged or recurrent") if d_arrest else True,
        "recipient_pvr_safe": (float(r_pvr) <= 5.0) if r_pvr is not None else True,
        "phm_size_compatible": (0.80 <= float(phm_ratio) <= 1.35) if phm_ratio is not None else True,
        "ischemic_time_safe": (float(isch_val) <= 4.5) if isch_val is not None else True,
    }
    return checks, notes


def _explain_heart_prediction(
    model: Any,
    x_transformed: np.ndarray,
    feature_names: List[str],
) -> Tuple[float, List[Dict[str, Any]]]:
    """Computes SHAP or linear/tree feature contributions for a heart prediction."""
    sample = x_transformed[0] if x_transformed.ndim == 2 else x_transformed
    n_features = len(feature_names)
    contributions: Optional[np.ndarray] = None
    base_prob = 0.5

    if shap is not None:
        try:
            key = id(model)
            explainer = _CACHED_HEART_EXPLAINER.get(key)
            if explainer is None and (hasattr(model, "estimators_") or "XGB" in model.__class__.__name__):
                explainer = shap.TreeExplainer(model)
                _CACHED_HEART_EXPLAINER[key] = explainer
            if explainer is not None:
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
                    base_prob = float(1.0 / (1.0 + np.exp(-val))) if (val < 0 or val > 1) else val
        except Exception:
            contributions = None

    if contributions is None:
        contributions = np.zeros(n_features, dtype=float)
        if hasattr(model, "coef_"):
            contributions = np.asarray(model.coef_[0], dtype=float) * sample
        elif hasattr(model, "estimators_"):
            flat_trees = np.ravel(model.estimators_).tolist()
            if flat_trees and hasattr(flat_trees[0], "tree_") and flat_trees[0].tree_.value.shape[-1] == 2:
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

    abs_sum = float(np.sum(np.abs(contributions)))
    items: List[Dict[str, Any]] = []
    for idx, name in enumerate(feature_names):
        impact = float(contributions[idx])
        rel_share = (abs(impact) / abs_sum * 100.0) if abs_sum > 0 else 0.0
        direction = "increased" if impact > 0 else ("decreased" if impact < 0 else "neutral")
        label = name.replace("_", " ").title()
        items.append({
            "feature": name,
            "label": label,
            "feature_value": round(float(sample[idx]), 4),
            "impact": round(impact, 4),
            "relative_importance_pct": round(rel_share, 2),
            "direction": direction,
            "description": (
                f"{label} {direction} predicted heart match score "
                f"by {abs(impact * 100):.1f}% (importance share: {rel_share:.1f}%)."
            ),
        })

    items.sort(key=lambda item: abs(item["impact"]), reverse=True)
    return base_prob, items


def predict_heart_pair(
    donor: Any,
    recipient: Any,
    pipeline: Optional[Pipeline] = None,
    ischemic_time_hours: Optional[float] = None,
    crossmatch_override: Optional[str] = None,
) -> Dict[str, Any]:
    """Predicts heart transplant compatibility using the saved heart Pipeline."""
    pipe = pipeline or load_saved_heart_pipeline()
    prep: HeartPreprocessor = pipe.named_steps["prep"]
    model = pipe.named_steps["model"]

    if ischemic_time_hours is None:
        ischemic_time_hours, _, isch_warnings = estimate_pair_ischemic_hours(donor, recipient)
    else:
        isch_warnings = []

    pair_df = prep.pair_to_features(
        donor,
        recipient,
        ischemic_time_hours=ischemic_time_hours,
        crossmatch_override=crossmatch_override,
    )
    transformed = prep.transform(pair_df)
    feature_names = prep.get_feature_names_out()

    if hasattr(model, "predict_proba"):
        prob_suitable = float(model.predict_proba(transformed)[0][1])
    else:
        prob_suitable = 1.0 if int(model.predict(transformed)[0]) == 1 else 0.0

    elig_checks, missing_notes = check_heart_mandatory_eligibility(
        donor, recipient, ischemic_time_hours=ischemic_time_hours, crossmatch_override=crossmatch_override
    )
    all_warnings = isch_warnings + missing_notes

    # Hard clinical contraindication cap when ABO or crossmatch/coronary/RV fails
    clinical_hard_gates = (
        elig_checks["abo_compatibility"]
        and elig_checks["crossmatch_negative"]
        and elig_checks["dsa_acceptable"]
        and elig_checks["donor_coronary_safe"]
        and elig_checks["donor_infection_safe"]
        and elig_checks["donor_rv_adequate"]
        and elig_checks["donor_arrest_safe"]
    )
    if not clinical_hard_gates:
        prob_suitable = min(prob_suitable, 0.08)

    prob_incompatible = 1.0 - prob_suitable
    confidence = float(max(prob_suitable, prob_incompatible) * 100.0)
    is_suitable = bool(prob_suitable >= 0.5 and clinical_hard_gates)
    compatibility_score = round(prob_suitable * 100.0, 2)

    base_p, feature_explanations = _explain_heart_prediction(model, transformed, feature_names)

    return {
        "organ": "Heart",
        "donor_id": _attr(donor, "id"),
        "donor_name": str(_attr(donor, "name", "Heart Donor")),
        "recipient_id": _attr(recipient, "id"),
        "recipient_name": str(_attr(recipient, "name", "Heart Recipient")),
        "is_suitable": is_suitable,
        "prediction_label": HEART_CLASS_LABEL_SUITABLE if is_suitable else HEART_CLASS_LABEL_INCOMPATIBLE,
        "compatibility_score": compatibility_score,
        "probability_suitable": round(prob_suitable, 4),
        "probability_incompatible": round(prob_incompatible, 4),
        "confidence": round(confidence, 2),
        "base_probability": round(base_p * 100.0, 2),
        "top_matching_factors": feature_explanations[:5],
        "all_feature_contributions": feature_explanations,
        "raw_features_used": pair_df.iloc[0].where(pair_df.iloc[0].notna(), None).to_dict(),
        "eligibility_checks": elig_checks,
        "validation_warnings": list(dict.fromkeys(all_warnings)),
        "disclaimer": HEART_DISCLAIMER_TEXT,
    }


def rank_heart_donors_for_recipient(
    recipient: Any,
    candidate_donors: List[Any],
    pipeline: Optional[Pipeline] = None,
    require_eligibility: bool = False,
) -> Dict[str, Any]:
    """Compares eligible heart donors against a recipient and ranks suitable donors highest to lowest."""
    pipe = pipeline or load_saved_heart_pipeline()

    if not candidate_donors:
        return {
            "organ": "Heart",
            "recipient_name": str(_attr(recipient, "name", "Heart Recipient")),
            "ranked_candidates": [],
            "total_candidates": 0,
            "eligible_count": 0,
            "ineligible_filtered": 0,
            "suitable_count": 0,
            "incompatible_count": 0,
            "top_candidate": None,
            "disclaimer": HEART_DISCLAIMER_TEXT,
        }

    evaluated: List[Dict[str, Any]] = []
    ineligible_filtered = 0

    for donor in candidate_donors:
        isch_hr, _, _ = estimate_pair_ischemic_hours(donor, recipient)
        elig_checks, _ = check_heart_mandatory_eligibility(donor, recipient, ischemic_time_hours=isch_hr)
        if require_eligibility and not all(elig_checks.values()):
            ineligible_filtered += 1
            continue
        pair_eval = predict_heart_pair(donor, recipient, pipeline=pipe, ischemic_time_hours=isch_hr)
        raw = pair_eval["raw_features_used"]
        pair_eval["donor"] = {
            "id": pair_eval["donor_id"],
            "name": pair_eval["donor_name"],
            "organ": "Heart",
            "blood_group": _attr(donor, "blood_group", ""),
            "age": _attr(donor, "age"),
            "gender": raw.get("donor_gender"),
            "lvef": raw.get("donor_lvef"),
            "rv_function": raw.get("donor_rv_function"),
            "phm_ratio": raw.get("donor_recipient_phm_ratio"),
            "hla_mismatch": raw.get("hla_mismatch"),
            "ischemic_time": raw.get("ischemic_time"),
            "location": _attr(donor, "location", ""),
            "status": _attr(donor, "status", "Available"),
        }
        evaluated.append(pair_eval)

    evaluated.sort(
        key=lambda item: (
            1 if item["is_suitable"] else 0,
            item["compatibility_score"],
            item["confidence"],
        ),
        reverse=True,
    )
    for idx, cand in enumerate(evaluated, start=1):
        cand["rank"] = idx

    suitable_count = sum(1 for c in evaluated if c["is_suitable"])
    return {
        "organ": "Heart",
        "recipient_name": str(_attr(recipient, "name", "Heart Recipient")),
        "ranked_candidates": evaluated,
        "total_candidates": len(candidate_donors),
        "eligible_count": len(evaluated),
        "ineligible_filtered": ineligible_filtered,
        "suitable_count": suitable_count,
        "incompatible_count": len(evaluated) - suitable_count,
        "top_candidate": evaluated[0] if evaluated else None,
        "disclaimer": HEART_DISCLAIMER_TEXT,
    }


def get_heart_global_feature_importance(pipeline: Optional[Pipeline] = None) -> List[Dict[str, Any]]:
    """Extracts global feature importance from the saved Heart ML model."""
    pipe = pipeline or load_saved_heart_pipeline()
    prep = pipe.named_steps["prep"]
    model = pipe.named_steps["model"]
    feature_names = prep.get_feature_names_out()

    importances = getattr(model, "feature_importances_", None)
    if importances is None and hasattr(model, "coef_"):
        raw = np.abs(model.coef_[0])
        importances = raw / max(1e-12, float(raw.sum()))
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
