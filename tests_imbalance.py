"""Unit tests for leakage-safe class imbalance pipeline and evaluation."""
import unittest
from sklearn.ensemble import RandomForestClassifier
from app.ml.preprocessing import load_kidney_dataset, clean_and_validate_features
from app.ml.training_pipeline import create_imbalance_pipeline, evaluate_imbalance_cv


class ImbalancePipelineTests(unittest.TestCase):
    def setUp(self):
        df = load_kidney_dataset()
        self.X, self.y, _ = clean_and_validate_features(df, deduplicate=True)
        self.rf = RandomForestClassifier(n_estimators=30, max_depth=5, random_state=42)

    def test_pipeline_construction(self):
        """Tests that pipelines with class_weight and SMOTE are constructed correctly."""
        pipe_cw = create_imbalance_pipeline(self.rf, imbalance_strategy="class_weight")
        self.assertEqual(len(pipe_cw.steps), 2)  # preprocessor, model
        self.assertEqual(pipe_cw.named_steps["model"].class_weight, "balanced")

        pipe_smote = create_imbalance_pipeline(self.rf, imbalance_strategy="smote")
        self.assertEqual(len(pipe_smote.steps), 3)  # preprocessor, resampler, model
        self.assertEqual(pipe_smote.named_steps["resampler"].__class__.__name__, "SMOTE")

    def test_leak_free_cv_evaluation(self):
        """Tests 3-fold CV evaluation across strategies."""
        # Run on a quick 3-fold subset to verify execution
        X_sub = self.X.iloc[:300]
        y_sub = self.y.iloc[:300]

        res = evaluate_imbalance_cv(X_sub, y_sub, self.rf, imbalance_strategy="class_weight", n_splits=3)
        self.assertIn("recall_mean", res)
        self.assertIn("precision_mean", res)
        self.assertIn("f1_mean", res)
        self.assertIn("confusion_matrix_sum", res)
        cm = res["confusion_matrix_sum"]
        self.assertEqual(cm["TN"] + cm["FP"] + cm["FN"] + cm["TP"], len(X_sub))


if __name__ == "__main__":
    unittest.main()
