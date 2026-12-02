# LifeLink-AI datasets

## Kidney donor-recipient matching (`datasets/kidney/kidney_dataset.csv`)
The active kidney matching ML pipeline trains and evaluates on `datasets/kidney/kidney_dataset.csv` (`1,000` rows × `25` columns, target `Match_Status` with `134` positive `Yes` and `866` negative `No` records).

> **Synthetic Data Notice:** `kidney_dataset.csv` is an academic/synthetic Kaggle dataset (not real hospital patient records). Model probabilities represent algorithmic compatibility scores, not clinical transplant success probabilities, and a doctor must make every final decision.

### Preprocessing & Encoding (`app/ml/preprocessing.py`)
1. **Leakage & Noise Removal:** Excludes identifiers (`Patient_ID`, `Donor_ID`, `Organ_Tracking_ID`, `Timestamp_Organ_Scanned`), constant bounds (`Organ_Required`, `Organ_Donated`, `Donor_Min_Age`, `Donor_Max_Age`, `Donor_Min_Weight`, `Donor_Max_Weight`), and post-match / outcome-adjacent fields (`Organ_Status`, `Predicted_Survival_Chance`).
2. **12 Raw Predictive Features:** `Patient_Age`, `Patient_Weight`, `Patient_BMI`, `Biological_Markers`, `Donor_Age`, `Donor_Weight`, `RealTime_Organ_HealthScore`, `Patient_BloodType`, `Donor_BloodType`, `Diagnosis_Result`, `Donor_Medical_Approval`, `Organ_Condition_Alert`.
3. **22 Preprocessed Model Features:** 7 standardized numerical features (`StandardScaler`) + 15 one-hot encoded categorical features (`OneHotEncoder`), fitted strictly inside training folds without threshold-shortcut features.
