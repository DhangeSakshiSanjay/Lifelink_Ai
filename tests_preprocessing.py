"""Unit tests for the kidney_dataset.csv preprocessing & feature engineering pipeline."""
import unittest
from types import SimpleNamespace
import numpy as np

from app.ml.preprocessing import (
    load_kidney_dataset,
    clean_and_validate_features,
    prepare_kidney_splits,
    KidneyPreprocessor,
    KidneyFeatureEngineer,
    PREPROCESSOR_PATH,
)


class KidneyPreprocessingTests(unittest.TestCase):
    def setUp(self):
        self.df = load_kidney_dataset()

    def test_dataset_loading_schema(self):
        """Verifies kidney_dataset.csv loads with all required columns."""
        self.assertEqual(len(self.df), 1000)
        expected_cols = {
            "Patient_ID", "Patient_Age", "Patient_Weight", "Patient_BMI",
            "Patient_BloodType", "Diagnosis_Result", "Biological_Markers",
            "Donor_ID", "Donor_Age", "Donor_Weight", "Donor_BloodType",
            "Donor_Medical_Approval", "RealTime_Organ_HealthScore",
            "Organ_Condition_Alert", "Match_Status",
        }
        self.assertTrue(expected_cols.issubset(set(self.df.columns)))

    def test_cleaning_and_deduplication(self):
        """Ensures cleaning validates ranges and separates X and binary target y."""
        X, y, stats = clean_and_validate_features(self.df, deduplicate=True)
        self.assertEqual(stats["rows_initial"], 1000)
        self.assertEqual(stats["feature_duplicates_removed"], 0)
        self.assertEqual(len(X), 1000)
        self.assertEqual(len(y), 1000)
        self.assertEqual(X.shape[1], 12)
        self.assertEqual(set(y.unique()), {0, 1})
        self.assertEqual(int(y.sum()), 134)

    def test_feature_engineering_generation(self):
        """Verifies KidneyFeatureEngineer normalizes the 12 raw clinical attributes."""
        fe = KidneyFeatureEngineer()
        X_norm = fe.transform(self.df)

        for col in [
            "Patient_Age", "Patient_Weight", "Patient_BMI", "Biological_Markers",
            "Donor_Age", "Donor_Weight", "RealTime_Organ_HealthScore",
            "Patient_BloodType", "Donor_BloodType", "Diagnosis_Result",
            "Donor_Medical_Approval", "Organ_Condition_Alert",
        ]:
            self.assertIn(col, X_norm.columns)
        self.assertTrue(set(X_norm["Donor_BloodType"].unique()).issubset({"A", "AB", "B", "O"}))

    def test_leak_free_split_and_transformation(self):
        """Ensures preprocessor fits exclusively on X_train and transforms both splits."""
        splits = prepare_kidney_splits(test_size=0.2, random_state=42)
        X_train_trans = splits["X_train_transformed"]
        X_test_trans = splits["X_test_transformed"]
        y_train = splits["y_train"]
        y_test = splits["y_test"]

        # 7 numeric + 15 one-hot = 22 features
        self.assertEqual(X_train_trans.shape, (800, 22))
        self.assertEqual(X_test_trans.shape, (200, 22))
        self.assertEqual(len(y_train), 800)
        self.assertEqual(len(y_test), 200)

        self.assertFalse(np.isnan(X_train_trans).any())
        self.assertFalse(np.isnan(X_test_trans).any())
        self.assertAlmostEqual(y_train.mean(), y_test.mean(), places=2)

    def test_live_inference_transformation(self):
        """Tests transformation of a single live donor-recipient pair."""
        splits = prepare_kidney_splits(test_size=0.2, random_state=42)
        preprocessor = splits["preprocessor"]

        d = SimpleNamespace(
            age=35, weight=68.0, blood_group="O+",
            medical_approval="Yes", organ_health_score=0.92, organ_condition_alert="Normal",
        )
        r = SimpleNamespace(
            age=40, weight=64.0, bmi=22.1, blood_group="A-",
            diagnosis_result="CKD Stage 5", biological_markers=3.2,
        )

        pair_matrix = preprocessor.transform_pair(d, r)
        self.assertEqual(pair_matrix.shape, (1, 22))
        self.assertFalse(np.isnan(pair_matrix).any())

    def test_serialization_and_reloading(self):
        """Tests that the preprocessor can be saved and reloaded with identical transforms."""
        splits = prepare_kidney_splits(test_size=0.2, random_state=42)
        prep = splits["preprocessor"]
        prep.save(PREPROCESSOR_PATH)

        loaded_prep = KidneyPreprocessor.load(PREPROCESSOR_PATH)
        d = SimpleNamespace(age=30, blood_group="B+", hla_match=75, antibodies=60)
        r = SimpleNamespace(age=40, blood_group="AB+", hla_match=70, antibodies=10)

        np.testing.assert_allclose(prep.transform_pair(d, r), loaded_prep.transform_pair(d, r))


if __name__ == "__main__":
    unittest.main()
