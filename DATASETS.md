# LifeLink AI — Disease Dataset Inventory (Phase 0)

Researched and download-verified 2026-12-02. Every "TRAINABLE" dataset below was
actually downloaded in this session (row counts and shapes checked with pandas).
No Kaggle login was used and none is needed for the TRAINABLE set. If a dataset
is only behind a Kaggle login it is marked BLOCKED-NEEDS-KAGGLE-LOGIN.

## How to read this file

- **TRAINABLE** — a real tabular dataset exists, is directly downloadable, and its
  features can be entered by a user (numbers from a lab report, or yes/no symptom
  answers). Train a LogisticRegression on it (heart-project pattern) and export
  coefficients to `backend/app/ml_models/<disease_id>.json`.
- **KEEP-RULE-BASED** — the existing questionnaire screener in
  `backend/app/screeners.py` stays. The reason is given per disease. Never present
  a rule-based result as ML.
- **BLOCKED-NEEDS-KAGGLE-LOGIN** — a dataset exists on Kaggle but there is no
  no-login mirror. Do not train on it; do not ask the user for Kaggle credentials
  unprompted (the user may supply the file later).

## Verified download URLs (use these in `ml/train_models.py`)

| Short name | Verified URL | Checked shape |
|---|---|---|
| pima-diabetes | https://raw.githubusercontent.com/jbrownlee/Datasets/master/pima-indians-diabetes.data.csv | 768 rows × 9 cols |
| framingham-hypertension | https://huggingface.co/datasets/YDXX/Risk-assessment-datasets/resolve/main/csvfile/hypertension_risk_dataset.csv | 4240 rows × 13 cols |
| heart (local) | `~/workspace/heart-disease/data/Heart_Disease_Prediction.csv` (already in repo) | 270 rows × 14 cols |
| kidney-ckd | https://huggingface.co/datasets/YDXX/Risk-assessment-datasets/resolve/main/csvfile/kidney_disease.csv | 400 rows × 25 cols |
| liver-ilpd | https://archive.ics.uci.edu/ml/machine-learning-databases/00225/Indian%20Liver%20Patient%20Dataset%20(ILPD).csv | 583 rows × 11 cols |
| thyroid-allhypo | https://archive.ics.uci.edu/ml/machine-learning-databases/thyroid-disease/allhypo.data | 2800 rows × 30 cols |
| lung-survey | https://huggingface.co/datasets/virtual10/survey_lung_cancer/resolve/main/survey%20lung%20cancer.csv | 4455 rows × 16 cols (only 276 unique — dedupe!) |
| symptoms | https://raw.githubusercontent.com/itachi9604/healthcare-chatbot/master/Data/Training.csv | 4920 rows × 133 cols (only 304 unique — dedupe!) |

Note: the old `archive.ics.uci.edu/ml/machine-learning-databases/...` paths for
Pima and CKD now 404 (UCI moved to the new site) — use the mirrors above.
The itachi9604 symptom mirror is on the **master** branch, not main.

## Per-disease verdicts (the 25 screeners)

### 1. diabetes_risk — TRAINABLE
- Dataset: Pima Indians Diabetes (UCI). 768 rows, 8 features
  (Pregnancies, Glucose, BloodPressure, SkinThickness, Insulin, BMI,
  DiabetesPedigreeFunction, Age), target Outcome (0: 500 / 1: 268).
- Source: https://raw.githubusercontent.com/jbrownlee/Datasets/master/pima-indians-diabetes.data.csv
- License: public domain (UCI).
- Training notes: zeros in Glucose (5), BloodPressure (35), BMI (11) — and
  SkinThickness/Insulin — are missing values, not real zeros. Median-impute
  them; store the medians in the model JSON so prediction reproduces it.

### 2. hypertension_risk — TRAINABLE
- Dataset: Framingham Heart Study teaching dataset (via HF mirror
  YDXX/Risk-assessment-datasets). 4240 rows, target Risk (prevalent
  hypertension; 0: 2923 / 1: 1317), no missing values.
- Source: https://huggingface.co/datasets/YDXX/Risk-assessment-datasets/resolve/main/csvfile/hypertension_risk_dataset.csv
- License: public teaching dataset (Framingham).
- Training notes (important): **exclude sysBP and diaBP from the features.**
  They are the clinical definition of hypertension (≥140/90), so a model
  using them would just relearn the threshold. Train on age, sex, smoking,
  cigarettes/day, BP meds, diabetes, total cholesterol, BMI, heart rate,
  glucose only. (The simulated 174,982-row Kaggle hypertension dataset was
  rejected — it is synthetic data, not real patients.)

### 3. heart_disease_risk — TRAINABLE (reuse verified model)
- Dataset: UCI StatLog Heart Disease (270 rows × 14 cols, CC0). Already
  local at `~/workspace/heart-disease/data/Heart_Disease_Prediction.csv`.
  The user's own notebook-exact model is exported at
  `~/workspace/heart-disease/vercel/model.json` — train 0.875, test 0.8333,
  CV5 0.8481. Reuse those coefficients; verify the known example input
  reproduces Absence with P(Presence) = 0.23825 before wiring in.
- Feature metadata (plain labels/units) must be added for the form — see
  `~/workspace/heart-disease/vercel/api/index.py` and `web/` for the input
  definitions used there.

### 4. anemia_risk — KEEP-RULE-BASED
- No accessible labelled dataset. The reachable CBC file (Mendeley
  dy9mfjchm7, 364 rows, via
  https://raw.githubusercontent.com/ChiefBibek/Smart-Medical-Report-Interpreter-Early-Risk-Alert-System/main/data/cache/anemia_cbc.csv)
  has **no diagnosis label** — only CBC values. Any label would be derived
  from a haemoglobin cutoff, which makes an ML model circular (it would just
  relearn the HGB threshold).
- The labelled Kaggle anemia dataset (biswaranjanrao/anemia-dataset,
  1421 rows, Gender/Hemoglobin/MCH/MCHC/MCV/Result, MIT) is behind a Kaggle
  login → BLOCKED-NEEDS-KAGGLE-LOGIN. The pjbk/anemia GitHub repo ships only
  a pre-trained pickle, no CSV — do not use it.

### 5. asthma_copd — KEEP-RULE-BASED
- No canonical user-enterable tabular dataset found (published work uses
  spirometry/lung-function measurements, not a symptom questionnaire).

### 6. kidney_disease_risk — TRAINABLE
- Dataset: Chronic Kidney Disease, UCI 336 / Kaggle mirror (HF YDXX).
  400 rows × 25 cols, target `class` (0: 250 / 1: 150). Features are lab
  values (blood pressure, albumin, sugar, blood urea, serum creatinine,
  sodium, potassium, haemoglobin, PCV, WBC/RBC counts, hypertension,
  diabetes, appetite, pedal edema, anemia).
- Source: https://huggingface.co/datasets/YDXX/Risk-assessment-datasets/resolve/main/csvfile/kidney_disease.csv
- License: UCI/Kaggle public dataset.
- Training notes: missing values are stored as `?` strings and some columns
  are categorical (normal/abnormal, present/notpresent, yes/no). Handle both
  in training AND record the exact encoding + imputation values in the model
  JSON so pure-stdlib prediction reproduces them.

### 7. liver_disease_risk — TRAINABLE
- Dataset: Indian Liver Patient Dataset (ILPD), UCI. 583 rows × 11 cols.
  Features: age, sex, total/direct bilirubin, alkaline phosphatase, ALT,
  AST, total proteins, albumin, albumin/globulin ratio. Target 1 = liver
  disease (416) / 2 = no disease (167). All values are from a liver
  function blood test — a user can copy them from a lab report.
- Source: https://archive.ics.uci.edu/ml/machine-learning-databases/00225/Indian%20Liver%20Patient%20Dataset%20(ILPD).csv
- License: public domain (UCI).

### 8. thyroid_risk — TRAINABLE (with care)
- Dataset: UCI Thyroid Disease, `allhypo` file. 2800 rows × 30 cols.
  Target is 4-class: negative / compensated hypothyroid / primary
  hypothyroid / secondary hypothyroid (negative is ~92% — heavy imbalance).
- Source: https://archive.ics.uci.edu/ml/machine-learning-databases/thyroid-disease/allhypo.data
- License: public (UCI, Garvan Institute).
- Training notes: the label column is stored as `class.|record_id` — split
  on `|` to get the class. Many `?` missing values in the lab columns
  (TSH, T3, TT4, T4U, FTI). Use a small user-enterable feature subset
  (age, sex, TSH, T3, TT4, T4U, FTI + a few binary flags such as on
  thyroxine / pregnant), multinomial LogisticRegression, median imputation.
  If the trained model is degenerate (e.g. it only ever predicts
  "negative"), fall back to KEEP-RULE-BASED for thyroid and say so.

### 9. depression_phq2 — KEEP-RULE-BASED
- PHQ-2 is a validated 2-question clinical instrument. Training an ML model
  on its own two questions is meaningless; the questionnaire IS the screen.

### 10. anxiety_gad2 — KEEP-RULE-BASED
- Same as PHQ-2: GAD-2 is a validated 2-question instrument.

### 11. tb_symptoms — KEEP-RULE-BASED
- No canonical user-enterable tabular dataset (published TB datasets are
  chest X-ray imaging).

### 12. hepatitis_risk — KEEP-RULE-BASED
- The UCI Hepatitis dataset (155 rows) was downloaded and checked — but its
  target is **die vs live (mortality)**, not hepatitis diagnosis, and n=155
  is too small. Do not train on it.

### 13. dengue_risk — KEEP-RULE-BASED
- No canonical user-enterable tabular dataset found.

### 14. malaria_risk — KEEP-RULE-BASED
- No canonical user-enterable tabular dataset found (published work uses
  blood-smear imaging).

### 15. vitamin_d_deficiency — KEEP-RULE-BASED
- No canonical user-enterable tabular dataset found.

### 16. diabetic_retinopathy_risk — KEEP-RULE-BASED
- The UCI Messidor/Diabetic Retinopathy Debrecen dataset (1151 rows) exists
  but its 20 features are image-quality measurements from retinal photos —
  a user cannot enter them. Not user-enterable.

### 17. lung_cancer_risk — TRAINABLE (with care)
- Dataset: Survey Lung Cancer, Kaggle (nancyalaswad90/lung-cancer).
  309 original rows, 15 features (gender, age, smoking, yellow fingers,
  anxiety, peer pressure, chronic disease, fatigue, allergy, wheezing,
  alcohol, coughing, shortness of breath, swallowing difficulty, chest
  pain) + target LUNG_CANCER.
- Source (HF mirror): https://huggingface.co/datasets/virtual10/survey_lung_cancer/resolve/main/survey%20lung%20cancer.csv
- License: CC-BY-NC-SA-4.0.
- Training notes: the mirror file has 4455 rows but only **276 unique**
  rows — it is the 309-row survey repeated. **Dedupe first**, then split.
  Target is 90% YES / 10% NO after dedupe — report test accuracy AND
  balanced accuracy. Strip trailing spaces from column names
  (`FATIGUE `, `ALLERGY `). Encode yes/no and M/F as 1/0 and record it.

### 18. parkinsons_risk — KEEP-RULE-BASED
- The UCI Parkinson's dataset (195 rows) exists but its 22 features are
  voice measurements (jitter, shimmer, pitch) — a user cannot enter them.

### 19. alzheimers_memory_risk — BLOCKED-NEEDS-KAGGLE-LOGIN
- Dataset exists: Kaggle "Alzheimer's Disease Dataset"
  (rabieelkharoua/alzheimers-disease-dataset), 2149 patients, 35 variables,
  CC BY 4.0, synthetic. No Hugging Face mirror was found (HF API search
  returned nothing) and no GitHub CSV mirror was found. Do not train until
  the user supplies the file.

### 20. breast_cancer_risk — KEEP-RULE-BASED
- The Wisconsin Breast Cancer dataset exists in sklearn
  (`load_breast_cancer`, 569 rows × 30 features) but its features are
  cytology measurements from a digitised fine-needle aspirate (mean radius,
  texture, perimeter, …) — a user cannot enter them from a normal report.
  Not user-enterable.

### 21. blood_cancer_risk — KEEP-RULE-BASED
- No canonical user-enterable tabular dataset found.

### 22. oral_cancer_risk — KEEP-RULE-BASED
- No canonical user-enterable tabular dataset found.

### 23. brain_tumour_risk — KEEP-RULE-BASED
- No canonical user-enterable tabular dataset found (published work uses
  MRI imaging).

### 24. covid_severity_risk — KEEP-RULE-BASED
- No severity dataset is accessible. The Kaggle "COVID-19 Symptoms and
  Presence" dataset (hemanthhari, 5434 rows) predicts **presence**, not
  severity — wrong target — and is behind a Kaggle login anyway. The
  dearcharlyn/covid_predictor GitHub repo does not contain the CSV.

### 25. pregnancy_complications_risk — KEEP-RULE-BASED
- No canonical user-enterable tabular dataset found.

## Symptom → disease model (Disease Symptoms tab) — TRAINABLE
- Dataset: Kaggle "Disease Symptom Prediction" (itachi9604 /
  disease-symptom-description-dataset), mirrored on GitHub.
  Training.csv: 4920 rows, 132 binary symptom columns + `prognosis`
  (41 diseases).
- Source: https://raw.githubusercontent.com/itachi9604/healthcare-chatbot/master/Data/Training.csv
  (master branch — main 404s).
- Training notes: only **304 of the 4920 rows are unique** — the data is
  heavily duplicated/synthetic. **Dedupe first**, then train and evaluate
  on the deduplicated rows. Report the deduplicated test accuracy honestly
  and note the duplication in the model JSON and in the UI. Model choice:
  multinomial LogisticRegression or MultinomialNB — justify the pick with
  the measured deduplicated test accuracy. Export the 132 cleaned symptom
  names (strip whitespace, fix the `spotting_ urination` typo) with the
  model so the frontend checklist and the backend use the same list.

## Summary counts
- TRAINABLE disease models: 7 — diabetes, hypertension, heart, kidney,
  liver, thyroid, lung cancer. Plus 1 symptom model = 8 ML artifacts.
- KEEP-RULE-BASED: 17 screeners (anemia, asthma/COPD, PHQ-2, GAD-2, TB,
  hepatitis, dengue, malaria, vitamin D, retinopathy, Parkinson's, breast
  cancer, blood cancer, oral cancer, brain tumour, COVID severity,
  pregnancy complications).
- BLOCKED-NEEDS-KAGGLE-LOGIN: 1 — Alzheimer's (file needed from the user).
