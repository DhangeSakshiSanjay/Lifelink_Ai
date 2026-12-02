"""Kidney Donor-Recipient Matching Preprocessing & Encoding Pipeline (Option B).

Uses the 12 raw pre-match clinical & organ attributes from
`datasets/kidney/kidney_dataset.csv` without synthetic difference/threshold
shortcuts, preventing artificial 100% shortcut learning.

Design Principles:
1. Strict Data-Leakage Prevention:
   - Drops identifiers (Patient_ID, Donor_ID, Organ_Tracking_ID, Timestamp_Organ_Scanned),
     constant bounds (Organ_Required, Organ_Donated, Donor_Min/Max_Age/Weight),
     and post-match / outcome-adjacent fields (Organ_Status, Predicted_Survival_Chance).
   - Fits imputers, scalers, and encoders EXCLUSIVELY on training data (and inside
     each CV fold during cross-validation).
2. Clean Encoding & Scaling:
   - 7 raw numerical features -> Median SimpleImputer + StandardScaler
   - 5 raw categorical features -> Most-Frequent SimpleImputer + OneHotEncoder (15 columns)
   - Total: 22 leak-free preprocessed features.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

BASE_DIR = Path(__file__).resolve().parents[2]
KIDNEY_DATASET_PATH = BASE_DIR / "datasets" / "kidney" / "kidney_dataset.csv"
MODEL_DIR = Path(__file__).resolve().parent / "models"
MODEL_DIR.mkdir(parents=True, exist_ok=True)
PREPROCESSOR_PATH = MODEL_DIR / "kidney_preprocessor.joblib"

BLOOD_GROUPS = ["A", "AB", "B", "O"]
DIAGNOSIS_STAGES = ["CKD Stage 4", "CKD Stage 5", "ESRD"]
APPROVAL_VALUES = ["No", "Yes"]
CONDITION_ALERTS = ["Critical", "Normal"]

RAW_NUMERICAL_FEATURES = [
    "Patient_Age",
    "Patient_Weight",
    "Patient_BMI",
    "Biological_Markers",
    "Donor_Age",
    "Donor_Weight",
    "RealTime_Organ_HealthScore",
]
RAW_CATEGORICAL_FEATURES = [
    "Patient_BloodType",
    "Donor_BloodType",
    "Diagnosis_Result",
    "Donor_Medical_Approval",
    "Organ_Condition_Alert",
]
BASE_FEATURE_COLUMNS = RAW_NUMERICAL_FEATURES + RAW_CATEGORICAL_FEATURES

IDENTIFIER_COLUMNS = [
    "Patient_ID",
    "Donor_ID",
    "Organ_Tracking_ID",
    "Timestamp_Organ_Scanned",
]
EXCLUDED_COLUMNS = [
    "Organ_Required",
    "Organ_Donated",
    "Donor_Min_Age",
    "Donor_Max_Age",
    "Donor_Min_Weight",
    "Donor_Max_Weight",
    "Organ_Status",
    "Predicted_Survival_Chance",
]
TARGET_COLUMN = "Match_Status"
POSITIVE_CLASSES = ["Yes"]

ALL_NUMERICAL_FEATURES = list(RAW_NUMERICAL_FEATURES)
ALL_BINARY_FEATURES: List[str] = []
ALL_CATEGORICAL_FEATURES = list(RAW_CATEGORICAL_FEATURES)


def _normalize_blood(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().str.upper().str.rstrip("+-")


def _extract_first(obj: Any, keys: List[str], default: Any = None) -> Any:
    for key in keys:
        if isinstance(obj, dict):
            if key in obj and obj[key] is not None and not pd.isna(obj[key]):
                return obj[key]
        elif hasattr(obj, key):
            val = getattr(obj, key)
            if val is not None and not (isinstance(val, float) and np.isnan(val)):
                return val
    return default


class KidneyFeatureEngineer(BaseEstimator, TransformerMixin):
    """Stateless normalizer for the 12 raw kidney_dataset.csv clinical attributes."""

    def fit(self, X: pd.DataFrame, y: Optional[pd.Series] = None) -> "KidneyFeatureEngineer":
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        df = X.copy()
        for col in RAW_NUMERICAL_FEATURES:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        df["Patient_BloodType"] = _normalize_blood(df["Patient_BloodType"])
        df["Donor_BloodType"] = _normalize_blood(df["Donor_BloodType"])
        df["Diagnosis_Result"] = df["Diagnosis_Result"].astype(str).str.strip()
        df["Donor_Medical_Approval"] = (
            df["Donor_Medical_Approval"].astype(str).str.strip().str.title()
        )
        df["Organ_Condition_Alert"] = (
            df["Organ_Condition_Alert"].astype(str).str.strip().str.title()
        )
        return df


def load_kidney_dataset(filepath: Optional[Union[str, Path]] = None) -> pd.DataFrame:
    """Safely loads kidney_dataset.csv and validates required schema integrity."""
    path = Path(filepath) if filepath else KIDNEY_DATASET_PATH
    if not path.exists():
        raise FileNotFoundError(f"Kidney dataset not found at expected path: {path}")

    df = pd.read_csv(path)
    if df.empty:
        raise ValueError(f"Kidney dataset at {path} is empty.")

    expected_cols = set(IDENTIFIER_COLUMNS + BASE_FEATURE_COLUMNS + [TARGET_COLUMN])
    missing_cols = expected_cols - set(df.columns)
    if missing_cols:
        raise KeyError(f"Dataset is missing required columns: {missing_cols}")

    return df.copy()


def clean_and_validate_features(
    df: pd.DataFrame,
    deduplicate: bool = True,
) -> Tuple[pd.DataFrame, pd.Series, Dict[str, Any]]:
    """Inspects, cleans, validates ranges, and separates X and y from kidney_dataset.csv."""
    stats: Dict[str, Any] = {
        "rows_initial": len(df),
        "exact_duplicates": int(df.duplicated().sum()),
        "feature_duplicates_removed": 0,
        "missing_before": df.isnull().sum().to_dict(),
        "invalid_values_detected": {},
    }

    df_clean = df.copy()
    dedup_cols = BASE_FEATURE_COLUMNS + [TARGET_COLUMN]
    if deduplicate:
        dup_mask = df_clean.duplicated(subset=dedup_cols, keep="first")
        stats["feature_duplicates_removed"] = int(dup_mask.sum())
        df_clean = df_clean.loc[~dup_mask].reset_index(drop=True)

    stats["rows_after_dedup"] = len(df_clean)

    df_clean["Patient_BloodType"] = _normalize_blood(df_clean["Patient_BloodType"])
    df_clean["Donor_BloodType"] = _normalize_blood(df_clean["Donor_BloodType"])
    df_clean["Diagnosis_Result"] = df_clean["Diagnosis_Result"].astype(str).str.strip()
    df_clean["Donor_Medical_Approval"] = (
        df_clean["Donor_Medical_Approval"].astype(str).str.strip().str.title()
    )
    df_clean["Organ_Condition_Alert"] = (
        df_clean["Organ_Condition_Alert"].astype(str).str.strip().str.title()
    )
    df_clean[TARGET_COLUMN] = df_clean[TARGET_COLUMN].astype(str).str.strip().str.title()

    invalid_report: Dict[str, int] = {}
    if (~df_clean["Patient_Age"].between(18, 100)).any():
        invalid_report["patient_age_out_of_bounds"] = int((~df_clean["Patient_Age"].between(18, 100)).sum())
    if (~df_clean["Donor_Age"].between(18, 100)).any():
        invalid_report["donor_age_out_of_bounds"] = int((~df_clean["Donor_Age"].between(18, 100)).sum())
    if (~df_clean["RealTime_Organ_HealthScore"].between(0.0, 1.0)).any():
        invalid_report["organ_health_out_of_bounds"] = int((~df_clean["RealTime_Organ_HealthScore"].between(0.0, 1.0)).sum())
    if (~df_clean["Patient_BloodType"].isin(BLOOD_GROUPS)).any():
        invalid_report["patient_blood_unrecognized"] = int((~df_clean["Patient_BloodType"].isin(BLOOD_GROUPS)).sum())
    if (~df_clean["Donor_BloodType"].isin(BLOOD_GROUPS)).any():
        invalid_report["donor_blood_unrecognized"] = int((~df_clean["Donor_BloodType"].isin(BLOOD_GROUPS)).sum())
    if (~df_clean["Donor_Medical_Approval"].isin(APPROVAL_VALUES)).any():
        invalid_report["donor_approval_unrecognized"] = int((~df_clean["Donor_Medical_Approval"].isin(APPROVAL_VALUES)).sum())
    if (~df_clean["Organ_Condition_Alert"].isin(CONDITION_ALERTS)).any():
        invalid_report["organ_alert_unrecognized"] = int((~df_clean["Organ_Condition_Alert"].isin(CONDITION_ALERTS)).sum())

    stats["invalid_values_detected"] = invalid_report

    y = df_clean[TARGET_COLUMN].isin(POSITIVE_CLASSES).astype(int)
    y.name = "target"

    X = df_clean[BASE_FEATURE_COLUMNS].copy()
    stats["missing_after"] = X.isnull().sum().to_dict()
    stats["target_distribution"] = y.value_counts().to_dict()

    return X, y, stats


def build_column_transformer() -> ColumnTransformer:
    """Builds the Scikit-Learn ColumnTransformer for the 12 raw kidney_dataset.csv features."""
    numerical_pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])

    categorical_pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("ohe", OneHotEncoder(
            categories=[
                BLOOD_GROUPS,
                BLOOD_GROUPS,
                DIAGNOSIS_STAGES,
                APPROVAL_VALUES,
                CONDITION_ALERTS,
            ],
            handle_unknown="ignore",
            sparse_output=False,
        )),
    ])

    return ColumnTransformer(
        transformers=[
            ("num", numerical_pipeline, ALL_NUMERICAL_FEATURES),
            ("cat", categorical_pipeline, ALL_CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )


class KidneyPreprocessor(BaseEstimator, TransformerMixin):
    """Reusable, leak-free preprocessing transformer for kidney_dataset.csv."""

    def __init__(self):
        self.feature_engineer: KidneyFeatureEngineer = KidneyFeatureEngineer()
        self.transformer: ColumnTransformer = build_column_transformer()
        self.is_fitted: bool = False
        self.feature_names_: List[str] = []

    def fit(self, X: pd.DataFrame, y: Optional[pd.Series] = None) -> "KidneyPreprocessor":
        X_df = self._ensure_dataframe(X)
        X_norm = self.feature_engineer.transform(X_df)
        self.transformer.fit(X_norm)
        self.is_fitted = True
        self.feature_names_ = self._compute_feature_names()
        return self

    def transform(self, X: pd.DataFrame) -> np.ndarray:
        if not self.is_fitted:
            raise RuntimeError("KidneyPreprocessor must be fitted before transforming data.")
        X_df = self._ensure_dataframe(X)
        X_norm = self.feature_engineer.transform(X_df)
        return self.transformer.transform(X_norm)

    def fit_transform(self, X: pd.DataFrame, y: Optional[pd.Series] = None) -> np.ndarray:
        return self.fit(X, y).transform(X)

    def get_feature_names_out(self) -> List[str]:
        if not self.is_fitted:
            raise RuntimeError("Preprocessor is not fitted yet.")
        return list(self.feature_names_)

    def pair_to_features(self, donor: Any, recipient: Any) -> pd.DataFrame:
        """Converts live donor and recipient records/dicts into the exact 12-column schema."""
        d_age = float(_extract_first(donor, ["Donor_Age", "age"], 44.0))
        d_wt = float(_extract_first(donor, ["Donor_Weight", "weight"], 65.0))
        d_blood_raw = str(_extract_first(donor, ["Donor_BloodType", "blood_group"], "O")).strip().upper()
        d_blood = d_blood_raw.rstrip("+-") or "O"

        d_hla = float(_extract_first(donor, ["hla_match"], 85.0))
        d_ab = float(_extract_first(donor, ["antibodies"], 15.0))
        d_mh = float(_extract_first(donor, ["medical_history"], 15.0))
        d_harvest = float(_extract_first(donor, ["harvest_hours"], 4.0))
        d_status = str(_extract_first(donor, ["status"], "Available")).strip()

        raw_health = _extract_first(donor, ["RealTime_Organ_HealthScore", "organ_health_score"], None)
        if raw_health is not None:
            health_score = float(np.clip(float(raw_health), 0.0, 1.0))
        else:
            health_score = round(
                float(np.clip(0.55 + 0.40 * (d_hla / 100.0) - 0.015 * d_harvest - 0.002 * d_mh, 0.50, 0.99)),
                2,
            )

        raw_approval = _extract_first(donor, ["Donor_Medical_Approval", "medical_approval"], None)
        if raw_approval is not None:
            if isinstance(raw_approval, bool):
                approval = "Yes" if raw_approval else "No"
            else:
                approval = "Yes" if str(raw_approval).strip().lower() in {"yes", "true", "1", "approved"} else "No"
        else:
            approval = "No" if (d_status == "Unavailable" or d_mh > 70 or d_ab > 70) else "Yes"

        raw_alert = _extract_first(donor, ["Organ_Condition_Alert", "organ_condition_alert"], None)
        if raw_alert is not None:
            alert = "Critical" if str(raw_alert).strip().lower() == "critical" else "Normal"
        else:
            alert = "Critical" if (health_score < 0.65 or d_ab > 75 or d_mh > 75 or d_harvest >= 18) else "Normal"

        p_age = float(_extract_first(recipient, ["Patient_Age", "age"], 46.0))
        p_wt = float(_extract_first(recipient, ["Patient_Weight", "weight"], 65.0))
        raw_bmi = _extract_first(recipient, ["Patient_BMI", "bmi"], None)
        p_bmi = float(raw_bmi) if raw_bmi is not None else round(p_wt / (1.70 ** 2), 2)
        p_blood_raw = str(_extract_first(recipient, ["Patient_BloodType", "blood_group"], "O")).strip().upper()
        p_blood = p_blood_raw.rstrip("+-") or "O"

        p_ab = float(_extract_first(recipient, ["antibodies"], 20.0))
        raw_markers = _extract_first(recipient, ["Biological_Markers", "biological_markers"], None)
        p_markers = float(raw_markers) if raw_markers is not None else round(float(np.clip(1.0 + 0.08 * p_ab, 1.0, 10.0)), 2)

        raw_diag = _extract_first(recipient, ["Diagnosis_Result", "diagnosis_result"], None)
        if raw_diag is not None and str(raw_diag).strip() in DIAGNOSIS_STAGES:
            p_diag = str(raw_diag).strip()
        else:
            urgency = str(_extract_first(recipient, ["urgency"], "Normal")).strip().title()
            p_diag = "ESRD" if urgency == "Critical" else ("CKD Stage 5" if urgency == "Urgent" else "CKD Stage 4")

        row = {
            "Patient_Age": p_age,
            "Patient_Weight": p_wt,
            "Patient_BMI": p_bmi,
            "Biological_Markers": p_markers,
            "Donor_Age": d_age,
            "Donor_Weight": d_wt,
            "RealTime_Organ_HealthScore": health_score,
            "Patient_BloodType": p_blood,
            "Donor_BloodType": d_blood,
            "Diagnosis_Result": p_diag,
            "Donor_Medical_Approval": approval,
            "Organ_Condition_Alert": alert,
        }
        return pd.DataFrame([row])[BASE_FEATURE_COLUMNS]

    def transform_pair(self, donor: Any, recipient: Any) -> np.ndarray:
        df_pair = self.pair_to_features(donor, recipient)
        return self.transform(df_pair)

    def _ensure_dataframe(self, X: Any) -> pd.DataFrame:
        if isinstance(X, pd.DataFrame):
            df = X.copy()
        elif isinstance(X, dict):
            df = pd.DataFrame([X])
        elif isinstance(X, (list, np.ndarray)):
            df = pd.DataFrame(X, columns=BASE_FEATURE_COLUMNS)
        else:
            raise TypeError(f"Unsupported data type for preprocessing: {type(X)}")

        for col in BASE_FEATURE_COLUMNS:
            if col not in df.columns:
                df[col] = np.nan

        return df[BASE_FEATURE_COLUMNS]

    def _compute_feature_names(self) -> List[str]:
        names = list(ALL_NUMERICAL_FEATURES)
        cat_encoder = self.transformer.named_transformers_["cat"].named_steps["ohe"]
        names.extend(cat_encoder.get_feature_names_out(ALL_CATEGORICAL_FEATURES).tolist())
        return names

    def save(self, filepath: Optional[Union[str, Path]] = None) -> Path:
        target = Path(filepath) if filepath else PREPROCESSOR_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, target)
        return target

    @classmethod
    def load(cls, filepath: Optional[Union[str, Path]] = None) -> "KidneyPreprocessor":
        target = Path(filepath) if filepath else PREPROCESSOR_PATH
        if not target.exists():
            raise FileNotFoundError(f"No saved preprocessor found at: {target}")
        obj = joblib.load(target)
        if not isinstance(obj, cls):
            raise TypeError(f"Loaded object is of type {type(obj)}, expected {cls.__name__}")
        return obj


def prepare_kidney_splits(
    filepath: Optional[Union[str, Path]] = None,
    test_size: float = 0.2,
    random_state: int = 42,
    deduplicate: bool = True,
) -> Dict[str, Any]:
    """Leak-free stratified split and preprocessing for kidney_dataset.csv."""
    df_raw = load_kidney_dataset(filepath)
    X, y, clean_stats = clean_and_validate_features(df_raw, deduplicate=deduplicate)

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=random_state,
        stratify=y,
    )

    preprocessor = KidneyPreprocessor()
    X_train_transformed = preprocessor.fit_transform(X_train)
    X_test_transformed = preprocessor.transform(X_test)
    preprocessor.save(PREPROCESSOR_PATH)

    assert not np.isnan(X_train_transformed).any(), "NaN found in transformed training data"
    assert not np.isnan(X_test_transformed).any(), "NaN found in transformed test data"

    return {
        "X_train_raw": X_train,
        "X_test_raw": X_test,
        "X_train_transformed": X_train_transformed,
        "X_test_transformed": X_test_transformed,
        "y_train": y_train,
        "y_test": y_test,
        "preprocessor": preprocessor,
        "feature_names": preprocessor.get_feature_names_out(),
        "stats": clean_stats,
    }
