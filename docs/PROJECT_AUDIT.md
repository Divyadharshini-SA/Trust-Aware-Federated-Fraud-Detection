# PROJECT AUDIT

| Module | Status | Evidence |
| :--- | :--- | :--- |
| Dataset | Working | `run_pipeline.py` successfully generated `ieee_cis_fraud.csv`. |
| Preprocessing | Working | `run_pipeline.py` successfully preprocessed and handled null values. |
| SMOTE | Working | Output verified that class imbalances were corrected for all 5 banks to 50/50. |
| Centralized Models | Working | XGBoost and MLP trained successfully with 95%+ accuracy. |
| FedAvg | Working | 10 rounds ran successfully, reaching ~86% accuracy. |
| Trust-FL | Working | 10 rounds ran successfully, achieving similar accuracy with weighting. |
| Trust Score | Working | Scores computed with Consistency and Reliability metrics accurately. |
| Attacks | Working / Needs Verification | `label-flip` and `noisy-gradient` are implemented in `bank_client.py` but need an automated test script. |
| Quarantine | Issue | The rule `Trust < 0.3 -> isolate` is documented but missing in `aggregation.py`. Will implement. |
| LDP | Working | Differential privacy is implemented via L2 clipping and Gaussian noise in `bank_client.py`. |
| Fraud Prediction | Working | API endpoint `/predict/fraud` is implemented and working. |
| Backend APIs | Working | FastAPI starts and has valid routes for dataset, config, and training. |
| Frontend | Working | React app builds without errors and components consume API properly. |
