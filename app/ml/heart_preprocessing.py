"""Heart Donor-Recipient Matching Preprocessing & Feature Engineering Pipeline.

Strictly separated from the kidney ML pipeline. Uses pre-match donor, recipient,
and pair compatibility fields from `datasets/heart/heart_transplant_matching.csv`
(target: `transplant_outcome`).

Design & Leakage Prevention Principles:
1. Drops identifier `patient_id` and raw HLA allele strings (`donor_hla_type`,
   `recipient_hla_type`, whose locus match count is cleanly captured by `hla_mismatch`
   and `hla_match_count` without memorizing patient-specific allele combinations).
2. Normalizes empty/NaN `donor_cardiac_arrest_history` explicitly to `"None"`
   (representing absence of reported cardiac arrest history, rather than fabricating
   imputation into `"Brief, resolved"`).
3. Computes deterministic row-level heart-specific clinical features (age gap,
   BSA ratio, ABO compatibility flag, PHM optimal-window flag, gender concordance,
   matched HLA count) without cross-row statistics.
4. Fits SimpleImputer, StandardScaler, and OneHotEncoder exclusively on training
   data (and inside each stratified CV fold).
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import joblib
import math
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

BASE_DIR = Path(__file__).resolve().parents[2]
HEART_DATASET_PATH = BASE_DIR / "datasets" / "heart" / "heart_transplant_matching.csv"
MODEL_DIR = Path(__file__).resolve().parent / "models"
MODEL_DIR.mkdir(parents=True, exist_ok=True)
HEART_PREPROCESSOR_PATH = MODEL_DIR / "heart_preprocessor.joblib"

TARGET_COLUMN = "transplant_outcome"
IDENTIFIER_COLUMNS = ["patient_id"]
RAW_ALLELE_STRING_COLUMNS = ["donor_hla_type", "recipient_hla_type"]

RAW_NUMERICAL_FEATURES = [
    "donor_age",
    "recipient_age",
    "donor_height",
    "recipient_height",
    "donor_weight",
    "recipient_weight",
    "donor_bsa",
    "recipient_bsa",
    "donor_predicted_heart_mass",
    "recipient_predicted_heart_mass",
    "donor_recipient_phm_ratio",
    "donor_lvef",
    "hla_mismatch",
    "recipient_pvr",
    "ischemic_time",
]

RAW_CATEGORICAL_FEATURES = [
    "donor_gender",
    "recipient_gender",
    "donor_blood_group",
    "recipient_blood_group",
    "donor_rv_function",
    "recipient_dsa_status",
    "crossmatch_result",
    "recipient_urgency",
    "donor_infection_status",
    "donor_coronary_status",
    "donor_cardiac_arrest_history",
]

RAW_FEATURE_COLUMNS = RAW_NUMERICAL_FEATURES + RAW_CATEGORICAL_FEATURES

ENGINEERED_NUMERICAL_FEATURES = [
    "age_gap",
    "bsa_ratio",
    "abo_compatible",
    "phm_in_optimal_range",
    "gender_match",
    "hla_match_count",
]

ALL_MODEL_NUMERICAL_FEATURES = RAW_NUMERICAL_FEATURES + ENGINEERED_NUMERICAL_FEATURES
ALL_MODEL_CATEGORICAL_FEATURES = list(RAW_CATEGORICAL_FEATURES)

VALID_BLOOD_GROUPS_FULL = {"O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"}
VALID_GENDERS = ["Female", "Male"]
VALID_RV_FUNCTIONS = ["Normal", "Mild dysfunction", "Moderate dysfunction", "Severe dysfunction"]
VALID_DSA_STATUSES = ["Negative", "Low-level positive", "High-level positive"]
VALID_CROSSMATCH_RESULTS = ["Negative", "Positive"]
VALID_URGENCIES = ["Status 1", "Status 2", "Status 3", "Status 4", "Status 5", "Status 6"]
VALID_INFECTION_STATUSES = ["No active infection", "Treatable infection", "Active high-risk infection"]
VALID_CORONARY_STATUSES = ["No known significant disease", "Mild non-obstructive disease", "Significant coronary disease"]
VALID_ARREST_HISTORIES = ["None", "Brief, resolved", "Prolonged or recurrent"]


def is_heart_abo_compatible(donor_blood: str, recipient_blood: str) -> bool:
    """Mandatory ABO blood compatibility check for heart transplantation (Rh +/- not restrictive)."""
    d = str(donor_blood or "").strip().upper()
    r = str(recipient_blood or "").strip().upper()
    if not d or not r:
        return False
    d_abo = d.rstrip("+-")
    r_abo = r.rstrip("+-")
    allowed = {
        "O": {"O", "A", "B", "AB"},
        "A": {"A", "AB"},
        "B": {"B", "AB"},
        "AB": {"AB"},
    }.get(d_abo, set())
    return r_abo in allowed


def compute_mosteller_bsa(height_cm: Optional[float], weight_kg: Optional[float]) -> Optional[float]:
    """Computes Mosteller Body Surface Area (m^2) when both height (cm) and weight (kg) are known."""
    if height_cm is None or weight_kg is None:
        return None
    try:
        h = float(height_cm)
        w = float(weight_kg)
        if h <= 0 or w <= 0:
            return None
        return round(math.sqrt((h * w) / 3600.0), 2)
    except (TypeError, ValueError):
        return None


def estimate_predicted_heart_mass(
    gender: Optional[str],
    height_cm: Optional[float],
    weight_kg: Optional[float],
    age: Optional[float] = None,
) -> Optional[float]:
    """Estimates Predicted Heart Mass (grams) when explicit PHM is not entered.

    Uses height (cm), weight (kg), age (years), and sex calibrated to Kransdorf/MESA
    allometric scaling when height and weight are supplied. Returns None if required
    measurements are missing so callers never silently invent unmeasured body metrics.
    """
    if height_cm is None or weight_kg is None:
        return None
    try:
        h_m = float(height_cm) / 100.0
        w_kg = float(weight_kg)
        if h_m <= 0 or w_kg <= 0:
            return None
        a = float(age) if age is not None else 40.0
        a = max(18.0, min(85.0, a))
        g = str(gender or "").strip().lower()
        # Standard Kransdorf / MESA LV + RV total PHM mass approximation
        if g == "female":
            lv = 6.82 * (h_m ** 0.54) * (w_kg ** 0.61) * 1.15
            rv = 10.59 * (a ** -0.32) * (h_m ** 1.135) * (w_kg ** 0.315)
        else:
            lv = 8.17 * (h_m ** 0.54) * (w_kg ** 0.61) * 1.15
            rv = 11.25 * (a ** -0.32) * (h_m ** 1.135) * (w_kg ** 0.315)
        return round(lv + rv, 1)
    except (TypeError, ValueError):
        return None


def compute_hla_mismatch_from_alleles(donor_hla: Optional[str], recipient_hla: Optional[str]) -> Optional[int]:
    """Computes 0-6 HLA antigen mismatch across A, B, and DRB1 loci from allele strings."""
    if not donor_hla or not recipient_hla:
        return None
    da = [x.strip() for x in str(donor_hla).split(";") if x.strip()]
    ra = [x.strip() for x in str(recipient_hla).split(";") if x.strip()]
    if not da or not ra:
        return None
    mismatch = 0
    for locus in ("A*", "B*", "DRB1*"):
        dl = [x for x in da if x.startswith(locus)]
        rl = [x for x in ra if x.startswith(locus)]
        matched = len(set(dl) & set(rl))
        mismatch += max(0, 2 - matched)
    return int(max(0, min(6, mismatch)))


def _extract_attr(obj: Any, keys: List[str], default: Any = None) -> Any:
    hp = getattr(obj, "heart_profile", None) if not isinstance(obj, dict) else None
    sources = [obj] + ([hp] if hp is not None else [])
    for src in sources:
        for key in keys:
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


def load_heart_dataset(path: Optional[Union[str, Path]] = None) -> pd.DataFrame:
    csv_path = Path(path) if path else HEART_DATASET_PATH
    if not csv_path.exists():
        raise FileNotFoundError(f"Heart dataset not found at {csv_path}")
    return pd.read_csv(csv_path, keep_default_na=True)


def clean_heart_dataset(
    df: pd.DataFrame, deduplicate: bool = True
) -> Tuple[pd.DataFrame, pd.Series, Dict[str, Any]]:
    """Cleans heart dataset rows, preserves None arrest category, and drops identifiers/leakage."""
    raw = df.copy()
    rows_initial = len(raw)

    # Exact duplicate removal across all columns
    exact_dups = int(raw.duplicated().sum())
    if deduplicate and exact_dups > 0:
        raw = raw.drop_duplicates().reset_index(drop=True)

    # Normalise target
    if TARGET_COLUMN not in raw.columns:
        raise ValueError(f"Target column '{TARGET_COLUMN}' not found in heart dataset.")
    y = raw[TARGET_COLUMN].astype(str).str.strip().str.lower().map({"yes": 1, "no": 0, "1": 1, "0": 0})
    valid_mask = y.isin([0, 1])
    raw = raw.loc[valid_mask].reset_index(drop=True)
    y = y.loc[valid_mask].astype(int).reset_index(drop=True)

    # Explicit clinical normalization: NaN/blank donor_cardiac_arrest_history => "None"
    if "donor_cardiac_arrest_history" in raw.columns:
        raw["donor_cardiac_arrest_history"] = (
            raw["donor_cardiac_arrest_history"]
            .fillna("None")
            .astype(str)
            .str.strip()
            .replace({"": "None", "nan": "None", "NaN": "None"})
        )

    # Ensure expected feature columns exist and strip string whitespace
    feature_df = pd.DataFrame(index=raw.index)
    for col in RAW_NUMERICAL_FEATURES:
        feature_df[col] = pd.to_numeric(raw[col], errors="coerce") if col in raw.columns else np.nan
    for col in RAW_CATEGORICAL_FEATURES:
        if col in raw.columns:
            ser = raw[col].astype(str).str.strip()
            ser = ser.replace({"": np.nan, "nan": np.nan, "None": "None" if col == "donor_cardiac_arrest_history" else np.nan})
            feature_df[col] = ser
        else:
            feature_df[col] = "None" if col == "donor_cardiac_arrest_history" else np.nan

    # Remove feature-level exact duplicates while keeping distinct outcomes safe
    feature_dups = 0
    if deduplicate:
        feature_dups = int(feature_df.duplicated().sum())
        if feature_dups > 0:
            keep = ~feature_df.duplicated(keep="first")
            feature_df = feature_df.loc[keep].reset_index(drop=True)
            y = y.loc[keep].reset_index(drop=True)

    stats = {
        "rows_initial": rows_initial,
        "exact_duplicates_removed": exact_dups,
        "feature_duplicates_removed": feature_dups,
        "rows_after_dedup": int(len(feature_df)),
        "missing_cardiac_arrest_normalized_to_none": int((feature_df["donor_cardiac_arrest_history"] == "None").sum()),
        "positive_count": int((y == 1).sum()),
        "negative_count": int((y == 0).sum()),
        "positive_rate": round(float(y.mean()), 4),
    }
    return feature_df, y, stats


class HeartFeatureEngineer(BaseEstimator, TransformerMixin):
    """Stateless transformer adding deterministic heart-specific clinical pair features."""

    def fit(self, X: pd.DataFrame, y: Optional[Any] = None):
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        df = pd.DataFrame(X).copy()

        for col in RAW_NUMERICAL_FEATURES:
            if col not in df.columns:
                df[col] = np.nan
            df[col] = pd.to_numeric(df[col], errors="coerce")

        for col in RAW_CATEGORICAL_FEATURES:
            if col not in df.columns:
                df[col] = "None" if col == "donor_cardiac_arrest_history" else np.nan
            if col == "donor_cardiac_arrest_history":
                df[col] = (
                    df[col]
                    .fillna("None")
                    .astype(str)
                    .str.strip()
                    .replace({"": "None", "nan": "None", "NaN": "None"})
                )
            else:
                df[col] = df[col].where(pd.notna(df[col]), np.nan)

        # Deterministic engineered features (purely row-local, zero cross-row state)
        df["age_gap"] = (df["donor_age"] - df["recipient_age"]).abs()
        df["bsa_ratio"] = np.where(
            df["recipient_bsa"].notna() & (df["recipient_bsa"] > 0.2) & df["donor_bsa"].notna(),
            df["donor_bsa"] / df["recipient_bsa"],
            np.nan,
        )
        df["abo_compatible"] = [
            1.0 if is_heart_abo_compatible(d, r) else 0.0
            for d, r in zip(df["donor_blood_group"], df["recipient_blood_group"])
        ]
        df["phm_in_optimal_range"] = np.where(
            df["donor_recipient_phm_ratio"].notna(),
            ((df["donor_recipient_phm_ratio"] >= 0.86) & (df["donor_recipient_phm_ratio"] <= 1.30)).astype(float),
            0.0,
        )
        df["gender_match"] = [
            1.0 if (pd.notna(dg) and pd.notna(rg) and str(dg).strip().lower() == str(rg).strip().lower()) else 0.0
            for dg, rg in zip(df["donor_gender"], df["recipient_gender"])
        ]
        df["hla_match_count"] = np.where(
            df["hla_mismatch"].notna(),
            np.clip(6.0 - df["hla_mismatch"], 0.0, 6.0),
            np.nan,
        )

        return df[ALL_MODEL_NUMERICAL_FEATURES + ALL_MODEL_CATEGORICAL_FEATURES]


class HeartPreprocessor(BaseEstimator, TransformerMixin):
    """Leakage-free preprocessor wrapping HeartFeatureEngineer + ColumnTransformer."""

    def __init__(self):
        self.feature_engineer = HeartFeatureEngineer()
        self.column_transformer = self._build_transformer()
        self.feature_names_out_: List[str] = []

    @staticmethod
    def _build_transformer() -> ColumnTransformer:
        num_pipe = Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ])
        cat_pipe = Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ])
        return ColumnTransformer(
            transformers=[
                ("num", num_pipe, ALL_MODEL_NUMERICAL_FEATURES),
                ("cat", cat_pipe, ALL_MODEL_CATEGORICAL_FEATURES),
            ],
            remainder="drop",
            verbose_feature_names_out=False,
        )

    def fit(self, X: pd.DataFrame, y: Optional[Any] = None):
        engineered = self.feature_engineer.fit_transform(X, y)
        self.column_transformer.fit(engineered, y)
        self.feature_names_out_ = list(self.column_transformer.get_feature_names_out())
        return self

    def transform(self, X: pd.DataFrame) -> np.ndarray:
        engineered = self.feature_engineer.transform(X)
        return self.column_transformer.transform(engineered)

    def get_feature_names_out(self, input_features: Optional[Any] = None) -> List[str]:
        return list(self.feature_names_out_)

    @staticmethod
    def pair_to_features(
        donor: Any,
        recipient: Any,
        ischemic_time_hours: Optional[float] = None,
        crossmatch_override: Optional[str] = None,
    ) -> pd.DataFrame:
        """Converts separate Heart Donor & Recipient objects/dicts into raw dataset columns."""
        d_age = _extract_attr(donor, ["age", "donor_age"])
        r_age = _extract_attr(recipient, ["age", "recipient_age"])
        d_gender = _extract_attr(donor, ["gender", "donor_gender"])
        r_gender = _extract_attr(recipient, ["gender", "recipient_gender"])
        d_bg = _extract_attr(donor, ["blood_group", "donor_blood_group"])
        r_bg = _extract_attr(recipient, ["blood_group", "recipient_blood_group"])
        d_h = _extract_attr(donor, ["height_cm", "donor_height", "height"])
        r_h = _extract_attr(recipient, ["height_cm", "recipient_height", "height"])
        d_w = _extract_attr(donor, ["weight", "donor_weight"])
        r_w = _extract_attr(recipient, ["weight", "recipient_weight"])

        d_bsa = _extract_attr(donor, ["bsa", "donor_bsa"])
        if d_bsa is None:
            d_bsa = compute_mosteller_bsa(d_h, d_w)
        r_bsa = _extract_attr(recipient, ["bsa", "recipient_bsa"])
        if r_bsa is None:
            r_bsa = compute_mosteller_bsa(r_h, r_w)

        d_phm = _extract_attr(donor, ["predicted_heart_mass", "donor_predicted_heart_mass"])
        if d_phm is None:
            d_phm = estimate_predicted_heart_mass(d_gender, d_h, d_w, d_age)
        r_phm = _extract_attr(recipient, ["predicted_heart_mass", "recipient_predicted_heart_mass"])
        if r_phm is None:
            r_phm = estimate_predicted_heart_mass(r_gender, r_h, r_w, r_age)

        phm_ratio = _extract_attr(donor, ["donor_recipient_phm_ratio"]) or _extract_attr(recipient, ["donor_recipient_phm_ratio"])
        if phm_ratio is None and d_phm is not None and r_phm is not None and float(r_phm) > 0:
            phm_ratio = round(float(d_phm) / float(r_phm), 3)

        d_hla_str = _extract_attr(donor, ["hla_type", "donor_hla_type"])
        r_hla_str = _extract_attr(recipient, ["hla_type", "recipient_hla_type"])
        hla_mm = _extract_attr(donor, ["hla_mismatch"])
        if hla_mm is None:
            hla_mm = _extract_attr(recipient, ["hla_mismatch"])
        if hla_mm is None:
            hla_mm = compute_hla_mismatch_from_alleles(d_hla_str, r_hla_str)

        cm = crossmatch_override or _extract_attr(recipient, ["crossmatch_result"]) or _extract_attr(donor, ["crossmatch_result"])
        if cm and str(cm).strip().lower() not in {"negative", "positive"}:
            cm = None  # Pending/unknown falls back to training imputer inside pipeline rather than invented

        isch = ischemic_time_hours
        if isch is None:
            isch = _extract_attr(donor, ["ischemic_time"]) or _extract_attr(recipient, ["ischemic_time"])

        row = {
            "donor_age": float(d_age) if d_age is not None else np.nan,
            "recipient_age": float(r_age) if r_age is not None else np.nan,
            "donor_gender": str(d_gender).strip() if d_gender else np.nan,
            "recipient_gender": str(r_gender).strip() if r_gender else np.nan,
            "donor_blood_group": str(d_bg).strip().upper() if d_bg else np.nan,
            "recipient_blood_group": str(r_bg).strip().upper() if r_bg else np.nan,
            "donor_height": float(d_h) if d_h is not None else np.nan,
            "recipient_height": float(r_h) if r_h is not None else np.nan,
            "donor_weight": float(d_w) if d_w is not None else np.nan,
            "recipient_weight": float(r_w) if r_w is not None else np.nan,
            "donor_bsa": float(d_bsa) if d_bsa is not None else np.nan,
            "recipient_bsa": float(r_bsa) if r_bsa is not None else np.nan,
            "donor_predicted_heart_mass": float(d_phm) if d_phm is not None else np.nan,
            "recipient_predicted_heart_mass": float(r_phm) if r_phm is not None else np.nan,
            "donor_recipient_phm_ratio": float(phm_ratio) if phm_ratio is not None else np.nan,
            "donor_lvef": float(_extract_attr(donor, ["lvef", "donor_lvef"])) if _extract_attr(donor, ["lvef", "donor_lvef"]) is not None else np.nan,
            "donor_rv_function": _extract_attr(donor, ["rv_function", "donor_rv_function"], np.nan),
            "hla_mismatch": float(hla_mm) if hla_mm is not None else np.nan,
            "recipient_dsa_status": _extract_attr(recipient, ["dsa_status", "recipient_dsa_status"], np.nan),
            "crossmatch_result": cm if cm else np.nan,
            "recipient_pvr": float(_extract_attr(recipient, ["pvr", "recipient_pvr"])) if _extract_attr(recipient, ["pvr", "recipient_pvr"]) is not None else np.nan,
            "recipient_urgency": _extract_attr(recipient, ["heart_urgency", "recipient_urgency", "urgency"], np.nan),
            "donor_infection_status": _extract_attr(donor, ["infection_status", "donor_infection_status"], np.nan),
            "donor_coronary_status": _extract_attr(donor, ["coronary_status", "donor_coronary_status"], np.nan),
            "donor_cardiac_arrest_history": _extract_attr(donor, ["cardiac_arrest_history", "donor_cardiac_arrest_history"], "None"),
            "ischemic_time": float(isch) if isch is not None else np.nan,
        }
        return pd.DataFrame([row])

    def save(self, path: Optional[Union[str, Path]] = None) -> Path:
        out_path = Path(path) if path else HEART_PREPROCESSOR_PATH
        out_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, out_path)
        return out_path

    @classmethod
    def load(cls, path: Optional[Union[str, Path]] = None) -> "HeartPreprocessor":
        in_path = Path(path) if path else HEART_PREPROCESSOR_PATH
        return joblib.load(in_path)


def prepare_heart_splits(
    path: Optional[Union[str, Path]] = None,
    test_size: float = 0.2,
    random_state: int = 42,
    deduplicate: bool = True,
) -> Dict[str, Any]:
    """Loads, cleans, and creates a stratified leak-free train/test split for heart matching."""
    raw_df = load_heart_dataset(path)
    X, y, stats = clean_heart_dataset(raw_df, deduplicate=deduplicate)
    X_train_raw, X_test_raw, y_train, y_test = train_test_split(
        X, y, test_size=test_size, stratify=y, random_state=random_state
    )
    prep = HeartPreprocessor()
    X_train_transformed = prep.fit_transform(X_train_raw, y_train)
    X_test_transformed = prep.transform(X_test_raw)
    return {
        "X_train_raw": X_train_raw.reset_index(drop=True),
        "X_test_raw": X_test_raw.reset_index(drop=True),
        "y_train": y_train.reset_index(drop=True),
        "y_test": y_test.reset_index(drop=True),
        "X_train_transformed": X_train_transformed,
        "X_test_transformed": X_test_transformed,
        "preprocessor": prep,
        "feature_names": prep.get_feature_names_out(),
        "stats": stats,
    }
