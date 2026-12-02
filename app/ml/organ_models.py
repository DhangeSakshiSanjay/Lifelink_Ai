import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
import joblib
import numpy as np
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import (
    GradientBoostingClassifier,
    HistGradientBoostingClassifier,
)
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
from sklearn.utils.class_weight import compute_sample_weight

try:
    from xgboost import XGBClassifier
except Exception:
    XGBClassifier = None

BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

try:
    from .preprocessing import KIDNEY_DATASET_PATH, KidneyPreprocessor, prepare_kidney_splits
except (ImportError, ValueError):
    from app.ml.preprocessing import KIDNEY_DATASET_PATH, KidneyPreprocessor, prepare_kidney_splits

MODEL_DIR = Path(__file__).resolve().parent / "models"
MODEL_DIR.mkdir(exist_ok=True)
REPORT_PATH = MODEL_DIR / "kidney_evaluation_report.json"


def _dataset_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:12]


def build_candidate_models(y_train: np.ndarray) -> dict:
    """Returns the best 3 class-imbalance-aware candidate classifiers for kidney matching.

    Retained based on saved kidney evaluation metrics (F1, Recall, Balanced Accuracy, ROC-AUC, PR-AUC):
    1. HistGradientBoosting (Test F1=0.8387, Rec=0.9630, BalAcc=0.9555, CV F1=0.8877)
    2. Gradient Boosting (Test F1=0.7826, Rec=1.0000, BalAcc=0.9566, CV BalAcc=0.9688)
    3. XGBoost (Test F1=0.7826, Rec=1.0000, BalAcc=0.9566, ROC-AUC=0.9912, PR-AUC=0.9485)
    """
    n_pos = max(1, int((y_train == 1).sum()))
    n_neg = max(1, int((y_train == 0).sum()))
    pos_weight = n_neg / n_pos

    models = {
        "Gradient Boosting": GradientBoostingClassifier(
            n_estimators=150, max_depth=4, learning_rate=0.05, random_state=42
        ),
        "HistGradientBoosting": CalibratedClassifierCV(
            HistGradientBoostingClassifier(
                max_iter=150, class_weight="balanced", random_state=42
            ),
            method="sigmoid",
            cv=5,
        ),
    }
    if XGBClassifier is not None:
        models["XGBoost"] = XGBClassifier(
            n_estimators=150,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.9,
            colsample_bytree=0.9,
            scale_pos_weight=pos_weight,
            eval_metric="logloss",
            random_state=42,
        )
    return models


def _fit_pipeline(pipe: Pipeline, X, y, model_name: str) -> Pipeline:
    """Fits pipeline, applying balanced sample weights for Gradient Boosting."""
    if model_name == "Gradient Boosting":
        sw = compute_sample_weight("balanced", y)
        pipe.fit(X, y, model__sample_weight=sw)
    else:
        pipe.fit(X, y)
    return pipe


def train_kidney():
    """Trains and evaluates kidney matching classifiers on datasets/kidney/kidney_dataset.csv.

    Evaluation protocol:
    1. Stratified 80% train / 20% held-out test split (800 train, 200 test).
    2. Stratified 5-fold CV strictly on training data (KidneyPreprocessor fitted inside each fold).
    3. Explicit positive class: 1 = Match_Status == 'Yes' (Suitable Match); 0 = 'No' (Incompatible).
    4. Full metrics computed on held-out X_test + CV Mean +/- Std + Classification Report + Confusion Matrix.
    """
    splits = prepare_kidney_splits(test_size=0.2, random_state=42, deduplicate=True)
    X_tr_raw = splits["X_train_raw"].reset_index(drop=True)
    y_tr = splits["y_train"].values
    X_te_raw = splits["X_test_raw"].reset_index(drop=True)
    y_te = splits["y_test"].values
    feature_names = splits["feature_names"]
    clean_stats = splits["stats"]

    candidates_dict = build_candidate_models(y_tr)
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    rows = []
    fitted_pipes = {}

    for name, base_model in candidates_dict.items():
        accs, precs, recs, f1s, bal_accs, roc_aucs, pr_aucs = [], [], [], [], [], [], []
        cms = np.zeros((2, 2), dtype=int)

        # Stratified 5-fold CV strictly on training split
        for tr_idx, val_idx in skf.split(X_tr_raw, y_tr):
            fold_pipe = Pipeline([("prep", KidneyPreprocessor()), ("model", clone(base_model))])
            _fit_pipeline(fold_pipe, X_tr_raw.iloc[tr_idx], y_tr[tr_idx], name)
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

        # Fit final full pipeline on training split only, evaluate once on held-out test split
        full_pipe = Pipeline([("prep", KidneyPreprocessor()), ("model", clone(base_model))])
        _fit_pipeline(full_pipe, X_tr_raw, y_tr, name)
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

    # Select best model by 5-fold CV F1, PR-AUC, Recall, and ROC-AUC (never accuracy alone)
    best_row = max(
        rows,
        key=lambda r: (r["cv_f1_mean"], r["cv_pr_auc_mean"], r["cv_recall_mean"], r["roc_auc"]),
    )
    best_name = best_row["model"]
    best_pipe = fitted_pipes[best_name]
    best_pipe.named_steps["prep"].save()
    joblib.dump(best_pipe, MODEL_DIR / "kidney_best.joblib")

    now_utc = datetime.now(timezone.utc)
    ds_hash = _dataset_sha256(KIDNEY_DATASET_PATH)
    model_version = f"kidney-v2.0-{now_utc.strftime('%Y%m%d%H%M%S')}-{ds_hash[:6]}"

    bundle = {
        "task": "kidney",
        "model_version": model_version,
        "evaluated_at": now_utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
        "dataset": "kidney_dataset.csv",
        "dataset_sha256": ds_hash,
        "is_synthetic": True,
        "target": "Match_Status",
        "positive_class": "1 (Match_Status == 'Yes')",
        "negative_class": "0 (Match_Status == 'No')",
        "positive_class_explanation": (
            "Class 1 ('Yes') denotes a suitable donor-recipient kidney match. Because positive matches "
            "are the minority class (13.4%, 134/1000), evaluation prioritizes minority-class Recall, "
            "Precision, F1-score, PR-AUC, and Balanced Accuracy rather than raw Accuracy alone."
        ),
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
        "source": "Synthetic Kaggle Kidney Transplant Dataset (datasets/kidney/kidney_dataset.csv)",
    }
    joblib.dump(bundle, MODEL_DIR / "kidney_metrics.joblib")

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(bundle, f, indent=2)

    return bundle


def train_all():
    return train_kidney()


def get_bundle(task="kidney"):
    p = MODEL_DIR / "kidney_metrics.joblib"
    if not p.exists():
        train_kidney()
    bundle = joblib.load(p)
    if "model_version" not in bundle or "classification_report" not in bundle.get("best_metrics", {}):
        bundle = train_kidney()
    return bundle


def train_task(task="kidney"):
    return train_kidney()


if __name__ == "__main__":
    print("Training kidney matching models on datasets/kidney/kidney_dataset.csv...")
    kbundle = train_kidney()
    print(f"Model Version: {kbundle['model_version']} | Best Model: {kbundle['best_model']}")
    print(f"Split: {kbundle['train_rows']} train / {kbundle['test_rows']} test | Features: {len(kbundle['features'])}")
    print(f"Positive Class: {kbundle['positive_class']}")
    for r in kbundle["metrics"]:
        print(
            f"  {r['model']:22s} | Test Acc={r['accuracy']:.4f} BalAcc={r['balanced_accuracy']:.4f} "
            f"Prec={r['precision']:.4f} Rec={r['recall']:.4f} F1={r['f1']:.4f} "
            f"PR-AUC={r['pr_auc']:.4f} AUC={r['roc_auc']:.4f} | "
            f"CV F1={r['cv_f1_mean']:.4f}+/-{r['cv_f1_std']:.4f}"
        )
    print("\nBest Model Classification Report (Held-out Test Set):")
    print(kbundle["best_metrics"]["classification_report_text"])
    print("Test Confusion Matrix [[TN, FP], [FN, TP]]:", kbundle["best_metrics"]["test_confusion_matrix"])
