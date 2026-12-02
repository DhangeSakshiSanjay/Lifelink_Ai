"""Heart Transplant Matching ML Training & Evaluation Pipeline.

Strictly separated from Kidney models (`organ_models.py` / `kidney_best.joblib`).
Trains and evaluates ONLY 3 suitable models on `datasets/heart/heart_transplant_matching.csv`:
1. Logistic Regression (interpretable linear clinical baseline)
2. Random Forest (nonlinear bagging tree ensemble)
3. XGBoost (regularized gradient boosted trees)

All preprocessing fits strictly inside the training split / CV folds to prevent leakage.
"""

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
import joblib
import numpy as np
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline

try:
    from xgboost import XGBClassifier
except Exception:
    XGBClassifier = None

BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

try:
    from .heart_preprocessing import HEART_DATASET_PATH, HeartPreprocessor, prepare_heart_splits
except (ImportError, ValueError):
    from app.ml.heart_preprocessing import HEART_DATASET_PATH, HeartPreprocessor, prepare_heart_splits

MODEL_DIR = Path(__file__).resolve().parent / "models"
MODEL_DIR.mkdir(exist_ok=True)
HEART_BEST_PATH = MODEL_DIR / "heart_best.joblib"
HEART_METRICS_PATH = MODEL_DIR / "heart_metrics.joblib"
HEART_REPORT_PATH = MODEL_DIR / "heart_evaluation_report.json"


def _dataset_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:12]


def build_heart_candidate_models(y_train: np.ndarray) -> dict:
    """Returns 3 suitable ML models for balanced heart donor-recipient matching."""
    n_pos = max(1, int((y_train == 1).sum()))
    n_neg = max(1, int((y_train == 0).sum()))
    pos_weight = n_neg / n_pos

    models = {
        "Logistic Regression": LogisticRegression(
            C=1.0, max_iter=1000, class_weight="balanced", random_state=42
        ),
        "Random Forest": RandomForestClassifier(
            n_estimators=200, max_depth=12, min_samples_leaf=2, class_weight="balanced", random_state=42
        ),
    }
    if XGBClassifier is not None:
        models["XGBoost"] = XGBClassifier(
            n_estimators=200,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.9,
            colsample_bytree=0.9,
            scale_pos_weight=pos_weight,
            eval_metric="logloss",
            random_state=42,
        )
    else:
        from sklearn.ensemble import GradientBoostingClassifier
        models["Gradient Boosting"] = GradientBoostingClassifier(
            n_estimators=200, max_depth=4, learning_rate=0.05, random_state=42
        )
    return models


def train_heart() -> dict:
    """Trains and evaluates the 3 heart matching models cleanly without data leakage."""
    splits = prepare_heart_splits(test_size=0.2, random_state=42, deduplicate=True)
    X_tr_raw = splits["X_train_raw"].reset_index(drop=True)
    y_tr = splits["y_train"].values
    X_te_raw = splits["X_test_raw"].reset_index(drop=True)
    y_te = splits["y_test"].values
    feature_names = splits["feature_names"]
    clean_stats = splits["stats"]

    candidates = build_heart_candidate_models(y_tr)
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    rows = []
    fitted_pipes = {}

    for name, base_model in candidates.items():
        accs, precs, recs, f1s, bal_accs, roc_aucs, pr_aucs = [], [], [], [], [], [], []
        cms = np.zeros((2, 2), dtype=int)

        # Stratified 5-fold CV strictly on training split (preprocessor fitted per fold)
        for tr_idx, val_idx in skf.split(X_tr_raw, y_tr):
            fold_pipe = Pipeline([("prep", HeartPreprocessor()), ("model", clone(base_model))])
            fold_pipe.fit(X_tr_raw.iloc[tr_idx], y_tr[tr_idx])
            preds = fold_pipe.predict(X_tr_raw.iloc[val_idx])
            probs = (
                fold_pipe.predict_proba(X_tr_raw.iloc[val_idx])[:, 1]
                if hasattr(fold_pipe, "predict_proba")
                else preds
            )
            accs.append(accuracy_score(y_tr[val_idx], preds))
            precs.append(precision_score(y_tr[val_idx], preds, pos_label=1, zero_division=0))
            recs.append(recall_score(y_tr[val_idx], preds, pos_label=1, zero_division=0))
            f1s.append(f1_score(y_tr[val_idx], preds, pos_label=1, zero_division=0))
            bal_accs.append(balanced_accuracy_score(y_tr[val_idx], preds))
            roc_aucs.append(roc_auc_score(y_tr[val_idx], probs))
            pr_aucs.append(average_precision_score(y_tr[val_idx], probs))
            cms += confusion_matrix(y_tr[val_idx], preds, labels=[0, 1])

        # Fit final model pipeline strictly on X_train, evaluate once on held-out X_test
        full_pipe = Pipeline([("prep", HeartPreprocessor()), ("model", clone(base_model))])
        full_pipe.fit(X_tr_raw, y_tr)
        te_preds = full_pipe.predict(X_te_raw)
        te_probs = (
            full_pipe.predict_proba(X_te_raw)[:, 1]
            if hasattr(full_pipe, "predict_proba")
            else te_preds
        )
        te_cm = confusion_matrix(y_te, te_preds, labels=[0, 1])
        cls_rep_dict = classification_report(
            y_te,
            te_preds,
            labels=[0, 1],
            target_names=["No (Incompatible, 0)", "Yes (Suitable Match, 1)"],
            output_dict=True,
            zero_division=0,
        )
        cls_rep_text = classification_report(
            y_te,
            te_preds,
            labels=[0, 1],
            target_names=["No (Incompatible, 0)", "Yes (Suitable Match, 1)"],
            digits=4,
            zero_division=0,
        )
        fitted_pipes[name] = full_pipe

        rows.append({
            "model": name,
            "accuracy": round(float(accuracy_score(y_te, te_preds)), 4),
            "precision": round(float(precision_score(y_te, te_preds, pos_label=1, zero_division=0)), 4),
            "recall": round(float(recall_score(y_te, te_preds, pos_label=1, zero_division=0)), 4),
            "f1": round(float(f1_score(y_te, te_preds, pos_label=1, zero_division=0)), 4),
            "balanced_accuracy": round(float(balanced_accuracy_score(y_te, te_preds)), 4),
            "roc_auc": round(float(roc_auc_score(y_te, te_probs)), 4),
            "pr_auc": round(float(average_precision_score(y_te, te_probs)), 4),
            "cv_accuracy_mean": round(float(np.mean(accs)), 4),
            "cv_accuracy_std": round(float(np.std(accs)), 4),
            "cv_recall_mean": round(float(np.mean(recs)), 4),
            "cv_recall_std": round(float(np.std(recs)), 4),
            "cv_precision_mean": round(float(np.mean(precs)), 4),
            "cv_precision_std": round(float(np.std(precs)), 4),
            "cv_f1_mean": round(float(np.mean(f1s)), 4),
            "cv_f1_std": round(float(np.std(f1s)), 4),
            "cv_balanced_acc_mean": round(float(np.mean(bal_accs)), 4),
            "cv_balanced_acc_std": round(float(np.std(bal_accs)), 4),
            "cv_roc_auc_mean": round(float(np.mean(roc_aucs)), 4),
            "cv_roc_auc_std": round(float(np.std(roc_aucs)), 4),
            "cv_pr_auc_mean": round(float(np.mean(pr_aucs)), 4),
            "cv_pr_auc_std": round(float(np.std(pr_aucs)), 4),
            "cv_confusion_matrix": cms.tolist(),
            "test_confusion_matrix": te_cm.tolist(),
            "classification_report": cls_rep_dict,
            "classification_report_text": cls_rep_text,
        })

    # Select best model prioritizing 5-fold CV F1, Balanced Accuracy, Recall, ROC-AUC, PR-AUC
    best_row = max(
        rows,
        key=lambda r: (
            r["cv_f1_mean"],
            r["cv_balanced_acc_mean"],
            r["cv_roc_auc_mean"],
            r["f1"],
            r["roc_auc"],
        ),
    )
    best_name = best_row["model"]
    best_pipe = fitted_pipes[best_name]
    best_pipe.named_steps["prep"].save()
    joblib.dump(best_pipe, HEART_BEST_PATH)

    now_utc = datetime.now(timezone.utc)
    ds_hash = _dataset_sha256(HEART_DATASET_PATH)
    model_version = f"heart-v2.0-{now_utc.strftime('%Y%m%d%H%M%S')}-{ds_hash[:6]}"

    bundle = {
        "task": "heart",
        "model_version": model_version,
        "evaluated_at": now_utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
        "dataset": "heart_transplant_matching.csv",
        "dataset_sha256": ds_hash,
        "is_synthetic": True,
        "target": "transplant_outcome",
        "positive_class": "1 (transplant_outcome == 'Yes')",
        "negative_class": "0 (transplant_outcome == 'No')",
        "class_imbalance_note": (
            f"Dataset is balanced ({clean_stats['positive_count']} Yes / {clean_stats['negative_count']} No, "
            f"positive rate {clean_stats['positive_rate']*100:.1f}%). Stratified train/test split and 5-fold CV "
            f"used with class_weight='balanced'/scale_pos_weight safeguards; artificial SMOTE oversampling not needed."
        ),
        "missing_clinical_fields_note": [
            "Specific donor-specific antibody (DSA) MFI values and cPRA % (only qualitative recipient_dsa_status is provided)",
            "Crossmatch and cold ischemic time are pair-level measurements that depend on donor-recipient pairing and transport distance",
            "Donor echocardiographic wall thickness, valvular status, vasopressor dosing, and infectious serology panel details",
            "Mechanical circulatory support type (ECMO / LVAD / IABP) and recipient renal/hepatic end-organ labs beyond UNOS urgency status & PVR",
        ],
        "rows_total": clean_stats["rows_initial"],
        "rows_used": clean_stats["rows_after_dedup"],
        "train_rows": int(len(X_tr_raw)),
        "test_rows": int(len(X_te_raw)),
        "train_class_balance": {"negative": int((y_tr == 0).sum()), "positive": int((y_tr == 1).sum())},
        "test_class_balance": {"negative": int((y_te == 0).sum()), "positive": int((y_te == 1).sum())},
        "best_model": best_name,
        "best_metrics": best_row,
        "metrics": rows,
        "features": feature_names,
        "source": "Heart Transplant Matching Dataset (datasets/heart/heart_transplant_matching.csv)",
    }
    joblib.dump(bundle, HEART_METRICS_PATH)
    with open(HEART_REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(bundle, f, indent=2)

    return bundle


def get_heart_bundle() -> dict:
    if not HEART_METRICS_PATH.exists():
        return train_heart()
    bundle = joblib.load(HEART_METRICS_PATH)
    if bundle.get("dataset") != "heart_transplant_matching.csv":
        return train_heart()
    return bundle


if __name__ == "__main__":
    print("Training 3 Heart Matching Models on datasets/heart/heart_transplant_matching.csv...")
    hb = train_heart()
    print(f"Model Version: {hb['model_version']} | Best Model: {hb['best_model']}")
    print(f"Split: {hb['train_rows']} train / {hb['test_rows']} test | Preprocessed Features: {len(hb['features'])}")
    for r in hb["metrics"]:
        print(
            f"  {r['model']:22s} | Test Acc={r['accuracy']:.4f} BalAcc={r['balanced_accuracy']:.4f} "
            f"Prec={r['precision']:.4f} Rec={r['recall']:.4f} F1={r['f1']:.4f} "
            f"ROC-AUC={r['roc_auc']:.4f} PR-AUC={r['pr_auc']:.4f} | "
            f"CV F1={r['cv_f1_mean']:.4f}+/-{r['cv_f1_std']:.4f}"
        )
    print("\nBest Model Classification Report (Held-out Test Set):")
    print(hb["best_metrics"]["classification_report_text"])
    print("Test Confusion Matrix [[TN, FP], [FN, TP]]:", hb["best_metrics"]["test_confusion_matrix"])
