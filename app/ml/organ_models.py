<<<<<<< HEAD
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

=======
"""Organ-specific academic ML training for LifeLink-AI.

All generated datasets in this module are SYNTHETIC/ACADEMIC demonstration data.
They are not clinical datasets and are not clinically validated.
"""
from pathlib import Path
import json, time
import numpy as np
import pandas as pd
import joblib
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_validate
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, confusion_matrix
try:
    from xgboost import XGBClassifier
except Exception:
    XGBClassifier=None
try:
    from lightgbm import LGBMClassifier
except Exception:
    LGBMClassifier=None

BASE=Path(__file__).resolve().parents[2]
DATASET_DIR=BASE/'datasets'
MODEL_DIR=Path(__file__).resolve().parent/'models'; MODEL_DIR.mkdir(exist_ok=True)
ORGANS=['kidney','liver','heart','lung']
TARGET='match_status'
CATEGORICAL=['donor_blood','recipient_blood','urgency']
NUMERIC=['donor_age','recipient_age','hla_match','antibody_risk','medical_risk','organ_health','waiting_days','cold_ischemia_hours','comorbidity_index','age_gap']
FEATURES=NUMERIC+CATEGORICAL


def _blood_pair_score(d,r):
    # Academic simplification only; intentionally not a clinical allocation rule.
    if d==r: return 1.0
    if d=='O': return 0.75
    if r=='AB': return 0.72
    return 0.25


def generate_dataset(organ, n=5000, seed=17):
    rng=np.random.default_rng(seed + ORGANS.index(organ)*101)
    donor_age=rng.integers(18,70,n); recipient_age=rng.integers(18,78,n)
    blood=np.array(['O','A','B','AB']); db=rng.choice(blood,n,p=[.45,.27,.23,.05]); rb=rng.choice(blood,n,p=[.40,.30,.25,.05])
    hla=rng.uniform(25,100,n); antibody=rng.uniform(0,100,n); medical=rng.uniform(0,100,n); health=rng.uniform(45,100,n)
    wait=rng.integers(1,1000,n); urgency=rng.choice(['Routine','Normal','Urgent','Critical'],n,p=[.12,.38,.34,.16])
    life={'kidney':24,'liver':12,'heart':6,'lung':6}[organ]
    cold=np.clip(rng.normal(life*.45,life*.18,n),0.5,life*1.8)
    comorb=np.clip(rng.poisson(2.0,n),0,8); age_gap=np.abs(donor_age-recipient_age)
    abo=np.array([_blood_pair_score(a,b) for a,b in zip(db,rb)])
    urgency_num=pd.Series(urgency).map({'Routine':1,'Normal':2,'Urgent':3,'Critical':4}).to_numpy()
    # Synthetic latent compatibility signal. No target-derived/post-outcome features are used.
    latent=(1.55*abo + .018*hla - .010*antibody - .009*medical + .006*health -.018*age_gap + .00055*wait + .12*urgency_num - .035*cold - .07*comorb + rng.normal(0,.55,n))
    threshold={'kidney':1.95,'liver':1.90,'heart':1.98,'lung':2.00}[organ]
    y=(latent>threshold).astype(int)
    # Add controlled missingness to exercise the preprocessing pipeline.
    miss=rng.random((n,len(FEATURES)))<0.006
    data={
      'donor_age':donor_age,'recipient_age':recipient_age,'hla_match':hla,'antibody_risk':antibody,
      'medical_risk':medical,'organ_health':health,'waiting_days':wait,'cold_ischemia_hours':cold,
      'comorbidity_index':comorb,'age_gap':age_gap,'donor_blood':db,'recipient_blood':rb,'urgency':urgency,
      TARGET:y
    }
    df=pd.DataFrame(data)
    for j,c in enumerate(FEATURES): df.loc[miss[:,j],c]=np.nan
    df['pair_id']=np.arange(1,n+1)
    return df


def ensure_datasets(n=5000):
    for i,organ in enumerate(ORGANS):
        d=DATASET_DIR/organ; d.mkdir(parents=True,exist_ok=True); path=d/f'{organ}_matching_synthetic_academic.csv'
        if not path.exists() or len(pd.read_csv(path))<n:
            generate_dataset(organ,n=n,seed=17).to_csv(path,index=False)


def load_task(task):
    task=task.lower();
    if task not in ORGANS: raise ValueError(f'Unsupported organ task: {task}')
    ensure_datasets(); path=DATASET_DIR/task/f'{task}_matching_synthetic_academic.csv'
    return pd.read_csv(path), f'Synthetic/Academic {task.title()} matching dataset (generated by LifeLink-AI)'


def load_heart(): return load_task('heart')

def _models():
    models={
      'Random Forest':RandomForestClassifier(n_estimators=180,max_depth=9,min_samples_leaf=3,class_weight='balanced',random_state=17,n_jobs=-1),
      'Gradient Boosting':GradientBoostingClassifier(n_estimators=120,max_depth=3,learning_rate=.04,min_samples_leaf=6,random_state=17)
    }
    if XGBClassifier:
        models['XGBoost']=XGBClassifier(n_estimators=160,max_depth=4,learning_rate=.04,min_child_weight=4,subsample=.85,colsample_bytree=.85,reg_lambda=2,eval_metric='logloss',random_state=17,n_jobs=1)
    if LGBMClassifier:
        models['LightGBM']=LGBMClassifier(n_estimators=160,num_leaves=23,max_depth=5,learning_rate=.04,min_child_samples=25,reg_lambda=2,verbose=-1,random_state=17,n_jobs=1)
    return models


def _preprocessor():
    return ColumnTransformer([
      ('num',Pipeline([('imp',SimpleImputer(strategy='median')),('sc',StandardScaler())]),NUMERIC),
      ('cat',Pipeline([('imp',SimpleImputer(strategy='most_frequent')),('oh',OneHotEncoder(handle_unknown='ignore'))]),CATEGORICAL)
    ])


def _prepare(df):
    X=df[FEATURES].copy(); y=pd.to_numeric(df[TARGET],errors='coerce').fillna(0).astype(int)
    return X,y


def _evaluate(task, df, source):
    X,y=_prepare(df)
    Xtr,Xte,ytr,yte=train_test_split(X,y,test_size=.20,random_state=17,stratify=y)
    cv=StratifiedKFold(n_splits=5,shuffle=True,random_state=17)
    rows=[]; fitted={}
    for name,model in _models().items():
        pipe=Pipeline([('prep',_preprocessor()),('model',model)])
        started=time.perf_counter(); pipe.fit(Xtr,ytr)
        proba=pipe.predict_proba(Xte)[:,1]; pred=(proba>=.5).astype(int)
        cvout=cross_validate(pipe,Xtr,ytr,cv=cv,scoring=['accuracy','precision','recall','f1','roc_auc'],n_jobs=1)
        auc=roc_auc_score(yte,proba) if len(np.unique(yte))==2 else 0.0
        row={'model':name,'accuracy':round(accuracy_score(yte,pred),4),'precision':round(precision_score(yte,pred,zero_division=0),4),'recall':round(recall_score(yte,pred,zero_division=0),4),'f1':round(f1_score(yte,pred,zero_division=0),4),'roc_auc':round(auc,4),'cv_accuracy':round(cvout['test_accuracy'].mean(),4),'cv_f1':round(cvout['test_f1'].mean(),4),'cv_roc_auc':round(cvout['test_roc_auc'].mean(),4),'cv_f1_std':round(cvout['test_f1'].std(),4),'training_seconds':round(time.perf_counter()-started,2),'confusion_matrix':confusion_matrix(yte,pred).tolist()}
        rows.append(row); fitted[name]=pipe
    best=max(rows,key=lambda r:(r['f1'],r['roc_auc'],r['accuracy']))
    joblib.dump(fitted[best['model']],MODEL_DIR/f'{task}_best.joblib')
    bundle={'schema_version':2,'task':task,'dataset':source,'source':source,'target':TARGET,'best_model':best['model'],'metrics':rows,'features':FEATURES,'categorical_features':CATEGORICAL,'numeric_features':NUMERIC,'rows':len(df),'class_balance':{str(k):int(v) for k,v in y.value_counts().sort_index().items()},'evaluation':'80/20 stratified holdout plus 5-fold stratified cross-validation; target leakage excluded; preprocessing fitted inside each pipeline; synthetic/academic data only','trained_at':pd.Timestamp.utcnow().isoformat()}
    joblib.dump(bundle,MODEL_DIR/f'{task}_metrics.joblib')
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
    return bundle


def train_all():
<<<<<<< HEAD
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
=======
    ensure_datasets()
    bundles=[]
    for task in ORGANS:
        df,source=load_task(task); bundles.append(_evaluate(task,df,source))
    return {b['task']:b for b in bundles}


def get_bundle(task='heart'):
    task=task.lower()
    p=MODEL_DIR/f'{task}_metrics.joblib'
    if not p.exists(): return train_task(task)
    bundle=joblib.load(p)
    if bundle.get('schema_version') != 2 or bundle.get('target') != TARGET or bundle.get('rows',0) < 5000:
        return train_task(task)
    return bundle


def train_task(task):
    task=task.lower()
    if task not in ORGANS: task='kidney'
    return _evaluate(task,*load_task(task))
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
