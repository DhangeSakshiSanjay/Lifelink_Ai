<<<<<<< HEAD
"""Decision-support & research utilities for LifeLink-AI.

All cross-validation, dataset quality, fairness diagnostics, and multi-factor ranking
evaluate strictly on the same dataset (`datasets/kidney/kidney_dataset.csv`) and the
saved `kidney_best.joblib` pipeline without data leakage.
"""
import time
import numpy as np
from sklearn.base import clone
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline

from .ml.engine import eligibility_details, load, score
from .ml.heart_models import get_heart_bundle
from .ml.heart_prediction import check_heart_mandatory_eligibility, predict_heart_pair
from .ml.heart_preprocessing import HeartPreprocessor, clean_heart_dataset, load_heart_dataset
from .ml.organ_models import _fit_pipeline, build_candidate_models, get_bundle
from .ml.preprocessing import (
    KidneyPreprocessor,
    RAW_NUMERICAL_FEATURES,
    clean_and_validate_features,
    load_kidney_dataset,
    prepare_kidney_splits,
)
from .transport import check_transport_feasibility, find_fastest_route

URGENCY_SCORE = {"Normal": 25, "Urgent": 65, "Critical": 95}


def compatibility_components(d, r):
    blood = (
        100.0
        if d.blood_group == r.blood_group
        else (75.0 if str(d.blood_group).startswith("O") or str(r.blood_group).startswith("AB") else 0.0)
    )
    hla = max(0.0, min(100.0, float(getattr(d, "hla_match", 85) or 85)))
    antibody = max(0.0, min(100.0, 100.0 - float(getattr(d, "antibodies", 15) or 15)))
    medical = max(0.0, min(100.0, 100.0 - float(getattr(d, "medical_history", 15) or 15)))
    age_gap = abs(int(d.age or 0) - int(r.age or 0))
    age = max(0.0, 100.0 - age_gap * 3.0)
    urgency = URGENCY_SCORE.get(getattr(r, "urgency", "Normal"), 25)
    waiting = min(100.0, float(getattr(r, "waiting_days", 0) or 0) / 5.0)
    return {
        "blood_compatibility": blood,
        "hla_compatibility": hla,
        "antibody_safety": antibody,
        "medical_condition": medical,
        "age_compatibility": age,
        "urgency": urgency,
        "waiting_priority": waiting,
    }
=======
"""Research-grade decision-support utilities for LifeLink-AI.

These functions intentionally remain academic/demo decision-support logic. They do
not provide clinical eligibility or transplant recommendations.
"""
import json, math, time
from datetime import datetime
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold, cross_validate
from sklearn.metrics import confusion_matrix
from .ml.engine import load, feature_row, eligibility, compatibility_gate, score, synth
from .transport import find_fastest_route, check_transport_feasibility

URGENCY_SCORE = {'Normal': 25, 'Urgent': 65, 'Critical': 95}
ORGAN_QUALITY_DEFAULT = 80


def compatibility_components(d, r):
    blood = 100.0 if d.blood_group == r.blood_group else (75.0 if d.blood_group.startswith('O') or r.blood_group.startswith('AB') else 0.0)
    hla = max(0.0, min(100.0, float(d.hla_match or 0)))
    antibody = max(0.0, min(100.0, 100.0 - float(d.antibodies or 0)))
    medical = max(0.0, min(100.0, 100.0 - float(d.medical_history or 0)))
    age_gap = abs(int(d.age or 0) - int(r.age or 0))
    age = max(0.0, 100.0 - age_gap * 5.0)
    urgency = URGENCY_SCORE.get(r.urgency, 25)
    waiting = min(100.0, float(r.waiting_days or 0) / 5.0)
    return {'blood_compatibility': blood, 'hla_compatibility': hla,
            'antibody_safety': antibody, 'medical_condition': medical,
            'age_compatibility': age, 'urgency': urgency, 'waiting_priority': waiting}
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad


def transport_component(d, r):
    try:
        route = find_fastest_route(d.location, r.location)
<<<<<<< HEAD
        f = check_transport_feasibility(d.organ, route["travel_hours"], d.harvest_hours)
        max_m = max(1, f["maximum_minutes"])
        remaining = max(0.0, f["remaining_minutes"])
        feasibility = min(100.0, max(0.0, remaining / max_m * 100.0))
        return feasibility, route, f
    except Exception:
        return 50.0, None, {
            "feasible": True,
            "estimated_minutes": None,
            "remaining_minutes": None,
            "maximum_minutes": None,
        }


HEART_URGENCY_SCORE = {
    "Status 1": 100.0,
    "Status 2": 85.0,
    "Status 3": 70.0,
    "Status 4": 55.0,
    "Status 5": 40.0,
    "Status 6": 25.0,
    "Critical": 95.0,
    "Urgent": 65.0,
    "Normal": 30.0,
}


def _heart_enhanced_match(d, r):
    """Multi-objective ranking anchored strictly on the heart_transplant_matching.csv ML model."""
    checks, missing_notes = check_heart_mandatory_eligibility(d, r)
    if not all(checks.values()):
        return None

    hres = predict_heart_pair(d, r)
    ml_score = float(hres["compatibility_score"])
    raw = hres.get("raw_features_used", {})
    shap_values = [
        {"feature": item["feature"], "value": item.get("feature_value", 0.0), "impact": item["impact"]}
        for item in hres.get("all_feature_contributions", [])
    ]

    lvef = float(raw.get("donor_lvef") or 55.0)
    rv = str(raw.get("donor_rv_function") or "Normal")
    rv_pts = {"Normal": 100.0, "Mild dysfunction": 75.0, "Moderate dysfunction": 30.0}.get(rv, 50.0)
    cardiac_fn = max(0.0, min(100.0, 0.6 * min(100.0, lvef / 65.0 * 100.0) + 0.4 * rv_pts))

    phm_ratio = raw.get("donor_recipient_phm_ratio")
    if phm_ratio is not None:
        phm_sizing = max(0.0, min(100.0, 100.0 - abs(float(phm_ratio) - 1.0) * 200.0))
    else:
        phm_sizing = 50.0

    hla_mm = float(raw.get("hla_mismatch") if raw.get("hla_mismatch") is not None else 3.0)
    dsa = str(raw.get("recipient_dsa_status") or "Negative")
    dsa_pts = {"Negative": 100.0, "Low-level positive": 65.0, "High-level positive": 10.0}.get(dsa, 70.0)
    immunology = max(0.0, min(100.0, 0.5 * ((6.0 - hla_mm) / 6.0 * 100.0) + 0.5 * dsa_pts))

    pvr = float(raw.get("recipient_pvr") or 2.5)
    hemodynamics = max(0.0, min(100.0, 100.0 - max(0.0, pvr - 1.5) * 18.0))

    urgency_label = str(raw.get("recipient_urgency") or getattr(r, "urgency", "Status 4"))
    urgency_pts = HEART_URGENCY_SCORE.get(urgency_label, 50.0)
    waiting = min(100.0, float(getattr(r, "waiting_days", 0) or 0) / 5.0)
    transport, route, feasibility = transport_component(d, r)

    weights = {
        "ml_compatibility": 0.40,
        "cardiac_function": 0.15,
        "phm_sizing": 0.12,
        "immunology_hla": 0.13,
        "hemodynamic_pvr": 0.08,
        "urgency": 0.05,
        "transport_feasibility": 0.07,
    }
    values = {
        "ml_compatibility": ml_score,
        "cardiac_function": cardiac_fn,
        "phm_sizing": phm_sizing,
        "immunology_hla": immunology,
        "hemodynamic_pvr": hemodynamics,
        "urgency": urgency_pts,
        "transport_feasibility": transport,
    }
    final = sum(values[k] * weights[k] for k in weights)
    clinical_anchor = 0.35 * cardiac_fn + 0.30 * phm_sizing + 0.35 * immunology
    agreement = 100.0 - min(100.0, abs(ml_score - clinical_anchor))
    confidence = max(50.0, min(99.5, 0.7 * max(ml_score, 100.0 - ml_score) + 0.3 * agreement))
    risk = "LOW" if final >= 75 else "MEDIUM" if final >= 55 else "HIGH"
    priority = min(100.0, 0.65 * urgency_pts + 0.20 * waiting + 0.15 * transport)
    breakdown = {k: round(values[k], 2) for k in values}
    breakdown["weights"] = weights

    _, reasons, _ = score(d, r)
    phm_str = f"{float(phm_ratio):.2f}" if phm_ratio is not None else "N/A"
    isch_val = raw.get("ischemic_time")
    isch_str = f"{float(isch_val):.1f}h" if isch_val is not None else "pending"
    explanation = [
        f"Heart compatibility score is {ml_score:.1f}% (automated clinical decision support only).",
        f"Multi-factor heart score is {final:.1f}% (PHM ratio {phm_str}, Donor LVEF {lvef:.1f}%, RV {rv}, HLA mismatch {int(hla_mm)}/6).",
        f"Immunology & hemodynamics: DSA {dsa}, Recipient PVR {pvr:.1f} WU, cold ischemic time {isch_str}.",
        f"Transport feasibility contribution is {transport:.1f}% (4–6 hr cardiac survival window). Physician final review is mandatory.",
    ]
    if missing_notes:
        explanation.append("Clinical notes: " + " ".join(missing_notes[:2]))

    model_name = get_heart_bundle().get("best_model", "Random Forest")
    return {
        "score": round(final, 2),
        "ml_score": round(ml_score, 2),
        "confidence": round(confidence, 2),
        "priority": round(priority, 2),
        "risk": risk,
        "model": model_name,
        "breakdown": breakdown,
        "reasons": reasons,
        "shap": shap_values,
        "route": route,
        "feasibility": feasibility,
        "explanation": explanation,
        "eligibility": checks,
        "missing_clinical_notes": missing_notes,
        "matching_stage": [
            "Mandatory heart medical & ABO/crossmatch/PVR/LVEF checks passed",
            "Predicted Heart Mass (PHM) sizing & coronary/infection screening verified",
            "Heart ML compatibility prediction (heart_transplant_matching.csv)",
            "SHAP explanation & ischemic-window transport check",
            "Final donor ranking (doctor holds final authority)",
        ],
    }


def enhanced_match(d, r):
    """Multi-objective ranking anchored on the organ-specific ML model."""
    if str(getattr(d, "organ", "Kidney")).strip().lower() == "heart" or str(getattr(r, "organ", "Kidney")).strip().lower() == "heart":
        if str(getattr(d, "organ", "")).strip().lower() != str(getattr(r, "organ", "")).strip().lower():
            return None
        return _heart_enhanced_match(d, r)
    gate = eligibility_details(d, r)
    if not all(gate.values()):
=======
        f = check_transport_feasibility(d.organ, route['travel_hours'], d.harvest_hours)
        max_m = max(1, f['maximum_minutes'])
        remaining = max(0.0, f['remaining_minutes'])
        feasibility = min(100.0, max(0.0, remaining / max_m * 100.0))
        return feasibility, route, f
    except Exception:
        return 50.0, None, {'feasible': True, 'estimated_minutes': None, 'remaining_minutes': None, 'maximum_minutes': None}


def enhanced_match(d, r):
    """Return a transparent multi-objective ranking built on the existing ML model."""
    gate = compatibility_gate(d, r)
    if not gate['passed']:
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
        return None
    ml_score, reasons, shap_values = score(d, r)
    c = compatibility_components(d, r)
    transport, route, feasibility = transport_component(d, r)
    weights = {
<<<<<<< HEAD
        "ml_compatibility": 0.35,
        "medical_condition": 0.10,
        "hla_compatibility": 0.15,
        "blood_compatibility": 0.15,
        "urgency": 0.08,
        "waiting_priority": 0.05,
        "age_compatibility": 0.04,
        "transport_feasibility": 0.08,
    }
    values = {
        "ml_compatibility": ml_score,
        "medical_condition": c["medical_condition"],
        "hla_compatibility": c["hla_compatibility"],
        "blood_compatibility": c["blood_compatibility"],
        "urgency": c["urgency"],
        "waiting_priority": c["waiting_priority"],
        "age_compatibility": c["age_compatibility"],
        "transport_feasibility": transport,
    }
    final = sum(values[k] * weights[k] for k in weights)
    agreement = 100.0 - min(
        100.0,
        abs(ml_score - (c["hla_compatibility"] * 0.45 + c["blood_compatibility"] * 0.30 + c["medical_condition"] * 0.25)),
    )
    confidence = max(50.0, min(99.5, 0.7 * max(ml_score, 100.0 - ml_score) + 0.3 * agreement))
    risk = "LOW" if final >= 75 else "MEDIUM" if final >= 55 else "HIGH"
    priority = min(100.0, 0.65 * c["urgency"] + 0.25 * c["waiting_priority"] + 0.10 * transport)
    breakdown = {k: round(values[k], 2) for k in values}
    breakdown["weights"] = weights
    explanation = [
        f"Predicted compatibility score is {ml_score:.1f}% (automated decision support, not a clinical survival guarantee).",
        f"Multi-factor ranking score is {final:.1f}% with {confidence:.1f}% clinical confidence index.",
        f"Blood compatibility is {c['blood_compatibility']:.1f}% and HLA compatibility is {c['hla_compatibility']:.1f}%.",
        f"Recipient urgency is {getattr(r, 'urgency', 'Normal')} and waiting-time priority is {c['waiting_priority']:.1f}%.",
        f"Transport feasibility contribution is {transport:.1f}%. Doctor approval is mandatory.",
    ]
    model_name = get_bundle("kidney").get("best_model", "Random Forest")
    return {
        "score": round(final, 2),
        "ml_score": round(ml_score, 2),
        "confidence": round(confidence, 2),
        "priority": round(priority, 2),
        "risk": risk,
        "model": model_name,
        "breakdown": breakdown,
        "reasons": reasons,
        "shap": shap_values,
        "route": route,
        "feasibility": feasibility,
        "explanation": explanation,
        "eligibility": gate,
        "matching_stage": [
            "Mandatory medical & eligibility checks passed",
            "Donor approval & organ condition verified",
            "Kidney ML compatibility prediction (kidney_dataset.csv)",
            "SHAP explanation & priority assessment",
            "Final donor ranking (awaiting doctor review)",
        ],
=======
        'ml_compatibility': .25, 'medical_condition': .10,
        'hla_compatibility': .20, 'blood_compatibility': .15,
        'urgency': .10, 'waiting_priority': .08,
        'age_compatibility': .04, 'transport_feasibility': .08
    }
    values = {
        'ml_compatibility': ml_score, 'medical_condition': c['medical_condition'],
        'hla_compatibility': c['hla_compatibility'], 'blood_compatibility': c['blood_compatibility'],
        'urgency': c['urgency'], 'waiting_priority': c['waiting_priority'],
        'age_compatibility': c['age_compatibility'], 'transport_feasibility': transport
    }
    final = sum(values[k] * weights[k] for k in weights)
    # Confidence combines model probability and agreement with deterministic factors.
    agreement = 100.0 - min(100.0, abs(ml_score - (c['hla_compatibility'] * .55 + c['blood_compatibility'] * .25 + c['medical_condition'] * .20)))
    confidence = max(50.0, min(99.0, .7 * ml_score + .3 * agreement))
    risk = 'LOW' if final >= 80 else 'MEDIUM' if final >= 60 else 'HIGH'
    priority = min(100.0, .65 * c['urgency'] + .25 * c['waiting_priority'] + .10 * transport)
    breakdown = {k: round(values[k], 2) for k in values}
    breakdown['weights'] = weights
    explanation = [
        f"Final multi-factor score is {final:.1f}%.",
        f"ML compatibility contributes {ml_score:.1f}% with {confidence:.1f}% estimated model agreement confidence.",
        f"HLA compatibility is {c['hla_compatibility']:.1f}% and blood compatibility is {c['blood_compatibility']:.1f}%.",
        f"Recipient urgency is {r.urgency} and waiting-time priority is {c['waiting_priority']:.1f}%.",
        f"Transport feasibility contribution is {transport:.1f}%.",
    ]
    return {
        'score': round(final, 2), 'ml_score': round(ml_score, 2),
        'gate': gate,
        'model_source': 'Organ-specific kidney model when available; otherwise general matching benchmark',
        'confidence': round(confidence, 2), 'priority': round(priority, 2),
        'risk': risk, 'breakdown': breakdown, 'reasons': reasons,
        'shap': shap_values, 'route': route, 'feasibility': feasibility,
        'explanation': explanation
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
    }


def model_cross_validation():
<<<<<<< HEAD
    """Leak-free 5-fold Stratified CV strictly on the 80% training split (800 rows)."""
    splits = prepare_kidney_splits(test_size=0.2, random_state=42, deduplicate=True)
    X_tr = splits["X_train_raw"].reset_index(drop=True)
    y_tr = splits["y_train"].values
    candidates = build_candidate_models(y_tr)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    rows = []
    for name, model in candidates.items():
        started = time.perf_counter()
        accs, precs, recs, f1s, bal_accs, aucs, pr_aucs = [], [], [], [], [], [], []
        for tr_idx, val_idx in cv.split(X_tr, y_tr):
            pipe = Pipeline([("prep", KidneyPreprocessor()), ("model", clone(model))])
            _fit_pipeline(pipe, X_tr.iloc[tr_idx], y_tr[tr_idx], name)
            preds = pipe.predict(X_tr.iloc[val_idx])
            probs = pipe.predict_proba(X_tr.iloc[val_idx])[:, 1] if hasattr(pipe, "predict_proba") else preds
            accs.append(accuracy_score(y_tr[val_idx], preds))
            precs.append(precision_score(y_tr[val_idx], preds, pos_label=1, zero_division=0))
            recs.append(recall_score(y_tr[val_idx], preds, pos_label=1, zero_division=0))
            f1s.append(f1_score(y_tr[val_idx], preds, pos_label=1, zero_division=0))
            bal_accs.append(balanced_accuracy_score(y_tr[val_idx], preds))
            aucs.append(roc_auc_score(y_tr[val_idx], probs))
            pr_aucs.append(average_precision_score(y_tr[val_idx], probs))
        rows.append({
            "model": name,
            "accuracy": round(float(np.mean(accs)), 4),
            "std_accuracy": round(float(np.std(accs)), 4),
            "precision": round(float(np.mean(precs)), 4),
            "std_precision": round(float(np.std(precs)), 4),
            "recall": round(float(np.mean(recs)), 4),
            "std_recall": round(float(np.std(recs)), 4),
            "f1": round(float(np.mean(f1s)), 4),
            "std_f1": round(float(np.std(f1s)), 4),
            "balanced_accuracy": round(float(np.mean(bal_accs)), 4),
            "std_balanced_accuracy": round(float(np.std(bal_accs)), 4),
            "roc_auc": round(float(np.mean(aucs)), 4),
            "std_roc_auc": round(float(np.std(aucs)), 4),
            "pr_auc": round(float(np.mean(pr_aucs)), 4),
            "std_pr_auc": round(float(np.std(pr_aucs)), 4),
            "training_seconds": round(time.perf_counter() - started, 2),
        })
    return rows


def dataset_quality(task=None):
    """Validates quality, missingness, duplicates, and class balance of organ dataset."""
    if str(task or "").strip().lower() == "heart":
        df = load_heart_dataset()
        X, y, stats = clean_heart_dataset(df, deduplicate=True)
        return {
            "rows": stats["rows_after_dedup"],
            "features": X.shape[1],
            "engineered_features": len(get_heart_bundle().get("features", [])),
            "missing": int(df.isna().sum().sum()),
            "missing_cardiac_arrest_normalized_to_none": stats["missing_cardiac_arrest_normalized_to_none"],
            "duplicates": stats["feature_duplicates_removed"],
            "class_balance": {"negative": stats["negative_count"], "positive": stats["positive_count"]},
            "source": "Heart Transplant Matching Dataset (datasets/heart/heart_transplant_matching.csv)",
        }
    df = load_kidney_dataset()
    X, y, stats = clean_and_validate_features(df, deduplicate=True)
    outliers = {}
    for c in RAW_NUMERICAL_FEATURES:
        q1, q3 = X[c].quantile(0.25), X[c].quantile(0.75)
        iqr = q3 - q1
        outliers[c] = int(((X[c] < q1 - 1.5 * iqr) | (X[c] > q3 + 1.5 * iqr)).sum())
    return {
        "rows": stats["rows_after_dedup"],
        "features": X.shape[1],
        "engineered_features": len(get_bundle("kidney").get("features", [])),
        "missing": int(df.isna().sum().sum()),
        "duplicates": stats["feature_duplicates_removed"],
        "outliers": outliers,
        "class_balance": {"negative": int((y == 0).sum()), "positive": int((y == 1).sum())},
        "source": "Synthetic Kaggle Kidney Transplant Dataset (datasets/kidney/kidney_dataset.csv)",
    }


def fairness_audit():
    """Evaluates error rates of the saved kidney model strictly on the held-out 20% test set."""
    splits = prepare_kidney_splits(test_size=0.2, random_state=42, deduplicate=True)
    X_te = splits["X_test_raw"].reset_index(drop=True)
    y_te = splits["y_test"].values
    model = load()
    pred = model.predict(X_te)
    age_gap = (X_te["Donor_Age"] - X_te["Patient_Age"]).abs()
    groups = {
        "Low gap (0-10)": age_gap <= 10,
        "Medium gap (11-25)": (age_gap > 10) & (age_gap <= 25),
        "High gap (>25)": age_gap > 25,
    }
    rows = []
    for name, mask in groups.items():
        yy = y_te[mask]
        pp = np.asarray(pred)[mask]
        cm = confusion_matrix(yy, pp, labels=[0, 1])
        tn, fp, fn, tp = cm.ravel()
        rows.append({
            "group": name,
            "records": int(mask.sum()),
            "positive_prediction_rate": round(float(pp.mean()), 3) if len(pp) else 0.0,
            "false_positive_rate": round(fp / max(1, fp + tn), 3),
            "false_negative_rate": round(fn / max(1, fn + tp), 3),
        })
    return rows


def what_if(d, r, changes):
    class Obj:
        pass

    dd = Obj()
    rr = Obj()
    dd.__dict__.update(d.__dict__)
    rr.__dict__.update(r.__dict__)
    for k, v in changes.items():
        if hasattr(dd, k):
            setattr(dd, k, v)
        elif hasattr(rr, k):
            setattr(rr, k, v)
    return enhanced_match(dd, rr)
=======
    """5-fold evaluation of the same academic feature generator used by the baseline."""
    from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
    from sklearn.base import clone
    try:
        from xgboost import XGBClassifier
    except Exception:
        XGBClassifier = None
    try:
        from lightgbm import LGBMClassifier
    except Exception:
        LGBMClassifier = None
    X, y = synth(n=3200, seed=42)
    candidates = {
        'Random Forest': RandomForestClassifier(n_estimators=160, max_depth=10, random_state=42),
        'Gradient Boosting': GradientBoostingClassifier(n_estimators=120, max_depth=3, random_state=42)
    }
    if XGBClassifier:
        candidates['XGBoost'] = XGBClassifier(n_estimators=160, max_depth=5, learning_rate=.05, eval_metric='logloss', random_state=42)
    if LGBMClassifier:
        candidates['LightGBM'] = LGBMClassifier(n_estimators=160, num_leaves=31, learning_rate=.05, verbose=-1, random_state=42)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    rows=[]
    for name, model in candidates.items():
        started=time.perf_counter()
        out=cross_validate(model,X,y,cv=cv,scoring=['accuracy','precision','recall','f1','roc_auc'],n_jobs=1)
        rows.append({'model':name,'accuracy':round(out['test_accuracy'].mean(),4),'precision':round(out['test_precision'].mean(),4),'recall':round(out['test_recall'].mean(),4),'f1':round(out['test_f1'].mean(),4),'roc_auc':round(out['test_roc_auc'].mean(),4),'std_f1':round(out['test_f1'].std(),4),'training_seconds':round(time.perf_counter()-started,2)})
    return rows


def dataset_quality():
    X,y=synth(n=3200,seed=42)
    df=X.copy(); df['target']=y
    missing=int(df.isna().sum().sum()); duplicates=int(df.duplicated().sum())
    outliers={}
    for c in X.columns:
        q1,q3=X[c].quantile(.25),X[c].quantile(.75); iqr=q3-q1
        outliers[c]=int(((X[c]<q1-1.5*iqr)|(X[c]>q3+1.5*iqr)).sum())
    return {'rows':len(df),'features':len(X.columns),'missing':missing,'duplicates':duplicates,'outliers':outliers,'class_balance':{'negative':int((y==0).sum()),'positive':int((y==1).sum())},'source':'Academic synthetic benchmark generated transparently from configurable factors'}


def fairness_audit():
    X,y=synth(n=3200,seed=42); model=load(); pred=model.predict(X)
    age=X['age_gap']; groups={'Low gap (0-10)':age<=10,'Medium gap (11-25)':(age>10)&(age<=25),'High gap (>25)':age>25}
    rows=[]
    for name,mask in groups.items():
        yy=y[mask]; pp=np.asarray(pred)[mask]
        cm=confusion_matrix(yy,pp,labels=[0,1]); tn,fp,fn,tp=cm.ravel()
        rows.append({'group':name,'records':int(mask.sum()),'positive_prediction_rate':round(float(pp.mean()),3),'false_positive_rate':round(fp/max(1,fp+tn),3),'false_negative_rate':round(fn/max(1,fn+tp),3)})
    return rows


def what_if(d,r,changes):
    class Obj: pass
    dd=Obj(); rr=Obj(); dd.__dict__.update(d.__dict__); rr.__dict__.update(r.__dict__)
    for k,v in changes.items():
        if hasattr(dd,k): setattr(dd,k,v)
        elif hasattr(rr,k): setattr(rr,k,v)
    return enhanced_match(dd,rr)
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
