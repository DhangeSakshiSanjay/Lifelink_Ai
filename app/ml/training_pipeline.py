"""Leakage-Safe Training Pipeline & Class Imbalance Handling for LifeLink-AI.

This module implements a rigorous, leak-free training pipeline structure
specifically designed to handle class imbalance in the kidney matching dataset.

Core Rules Enforced:
1. Strict Boundary: Resampling (SMOTE / RandomOverSampler) and Preprocessing transformations
   are executed EXCLUSIVELY inside the training pipeline/folds.
2. Validation & Test Integrity: Test data and validation folds are NEVER resampled.
3. Multi-Metric Healthcare Evaluation: Evaluates Recall (Sensitivity), Precision (PPV),
   F1-score, Balanced Accuracy, ROC-AUC, PR-AUC, and Confusion Matrix.
4. Model Agnostic: Compatible with cost-sensitive class weighting (class_weight='balanced')
   and resamplers via imbalanced-learn pipelines.
"""

from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, clone
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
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
import sys
from pathlib import Path

# Support running directly as script (python app/ml/training_pipeline.py)
if __name__ == "__main__" and __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from app.ml.preprocessing import KidneyPreprocessor
else:
    try:
        from .preprocessing import KidneyPreprocessor
    except ImportError:
        from app.ml.preprocessing import KidneyPreprocessor

try:
    from imblearn.over_sampling import SMOTE, RandomOverSampler
    from imblearn.under_sampling import RandomUnderSampler
    from imblearn.pipeline import Pipeline as ImbPipeline
except ImportError:
    SMOTE = None
    RandomOverSampler = None
    RandomUnderSampler = None
    from sklearn.pipeline import Pipeline as ImbPipeline


def create_imbalance_pipeline(
    estimator: BaseEstimator,
    imbalance_strategy: str = "class_weight",
    random_state: int = 42,
) -> ImbPipeline:
    """Constructs a leakage-safe pipeline coupling preprocessing, resampling, and estimator.
    
    Supported Strategies:
    - 'class_weight': Cost-sensitive weighting (class_weight='balanced') inside estimator.
      Zero synthetic data generated; preserves natural feature geometry.
    - 'smote': SMOTE oversampling applied strictly to training folds after preprocessing.
    - 'random_over': Random oversampling applied strictly to training folds.
    - 'random_under': Random undersampling of majority class in training folds.
    - 'none': Unweighted baseline without resampling.
    """
    preprocessor = KidneyPreprocessor()
    steps = [("preprocessor", preprocessor)]

    # Clone estimator to avoid mutating caller's object
    model = clone(estimator)

    strategy = imbalance_strategy.lower().strip()

    if strategy == "class_weight":
        if hasattr(model, "class_weight"):
            model.set_params(class_weight="balanced")
        # No resampling step added; weighting is purely algorithmic cost-penalty
    elif strategy == "smote":
        steps.append(("resampler", SMOTE(random_state=random_state)))
    elif strategy == "random_over":
        steps.append(("resampler", RandomOverSampler(random_state=random_state)))
    elif strategy == "random_under":
        steps.append(("resampler", RandomUnderSampler(random_state=random_state)))
    elif strategy == "none":
        pass
    else:
        raise ValueError(f"Unsupported imbalance strategy: {imbalance_strategy}")

    steps.append(("model", model))
    return ImbPipeline(steps)


def evaluate_imbalance_cv(
    X: pd.DataFrame,
    y: pd.Series,
    estimator: BaseEstimator,
    imbalance_strategy: str = "class_weight",
    n_splits: int = 5,
    random_state: int = 42,
) -> Dict[str, Any]:
    """Runs leakage-free Stratified K-Fold CV to evaluate an imbalance strategy.
    
    Every fold:
    1. Splits into train and validation sets.
    2. Fits the full pipeline (preprocessor -> resampler -> model) ONLY on fold train.
    3. Transforms validation fold using fitted preprocessor (zero resampling on validation).
    4. Computes healthcare-critical performance metrics and confusion matrices.
    """
    skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=random_state)

    recalls, precisions, f1s, bal_accs, roc_aucs, pr_aucs = [], [], [], [], [], []
    total_cm = np.zeros((2, 2), dtype=int)

    for train_idx, val_idx in skf.split(X, y):
        X_tr, X_val = X.iloc[train_idx], X.iloc[val_idx]
        y_tr, y_val = y.iloc[train_idx], y.iloc[val_idx]

        pipe = create_imbalance_pipeline(
            estimator=estimator,
            imbalance_strategy=imbalance_strategy,
            random_state=random_state,
        )

        # Fit strictly on fold training data
        pipe.fit(X_tr, y_tr)

        # Predict on untouched validation data
        preds = pipe.predict(X_val)
        probs = pipe.predict_proba(X_val)[:, 1] if hasattr(pipe, "predict_proba") else preds

        recalls.append(recall_score(y_val, preds))
        precisions.append(precision_score(y_val, preds, zero_division=0))
        f1s.append(f1_score(y_val, preds))
        bal_accs.append(balanced_accuracy_score(y_val, preds))
        roc_aucs.append(roc_auc_score(y_val, probs))
        pr_aucs.append(average_precision_score(y_val, probs))
        total_cm += confusion_matrix(y_val, preds, labels=[0, 1])

    tn, fp, fn, tp = total_cm.ravel()

    return {
        "strategy": imbalance_strategy,
        "n_splits": n_splits,
        "recall_mean": float(np.mean(recalls)),
        "recall_std": float(np.std(recalls)),
        "precision_mean": float(np.mean(precisions)),
        "precision_std": float(np.std(precisions)),
        "f1_mean": float(np.mean(f1s)),
        "f1_std": float(np.std(f1s)),
        "balanced_accuracy_mean": float(np.mean(bal_accs)),
        "balanced_accuracy_std": float(np.std(bal_accs)),
        "roc_auc_mean": float(np.mean(roc_aucs)),
        "roc_auc_std": float(np.std(roc_aucs)),
        "pr_auc_mean": float(np.mean(pr_aucs)),
        "pr_auc_std": float(np.std(pr_aucs)),
        "confusion_matrix_sum": {
            "TN": int(tn),
            "FP": int(fp),
            "FN": int(fn),
            "TP": int(tp),
        },
    }


if __name__ == "__main__":
    from app.ml.preprocessing import load_kidney_dataset, clean_and_validate_features
    print("Evaluating Kidney Imbalance Pipeline...")
    df = load_kidney_dataset()
    X, y, stats = clean_and_validate_features(df)
    rf = RandomForestClassifier(n_estimators=50, max_depth=8, random_state=42)
    results = evaluate_imbalance_cv(X, y, estimator=rf, imbalance_strategy="class_weight", n_splits=3)
    print("Strategy:", results["strategy"])
    print(f"Recall: {results['recall_mean']:.4f} +/- {results['recall_std']:.4f}")
    print(f"Precision: {results['precision_mean']:.4f} +/- {results['precision_std']:.4f}")
    print(f"F1-Score: {results['f1_mean']:.4f} +/- {results['f1_std']:.4f}")
    print(f"ROC-AUC: {results['roc_auc_mean']:.4f} +/- {results['roc_auc_std']:.4f}")
    print("Pipeline evaluation completed successfully.")


