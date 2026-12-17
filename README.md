# Trust-FL: Trust-Aware Federated Fraud Detection

**Trust-FL** is a privacy-preserving federated learning system for real-time credit card fraud detection across multi-institutional banking networks. It uses trust-weighted aggregation, a dynamic quarantine mechanism, local differential privacy, and adversarial attack simulation.

---

## Project Overview

| Component | Technology |
|:---|:---|
| Backend | Python 3.10, FastAPI, SQLAlchemy, SQLite |
| ML Framework | PyTorch, Scikit-learn, XGBoost, imbalanced-learn |
| Federated Learning | Custom in-process FL simulation (Flower architecture patterns) |
| Privacy | Local Differential Privacy (L2-clip + Gaussian noise) |
| Frontend | React 18, Vite, Tailwind CSS, Recharts, Lucide |
| Dataset | Synthetic IEEE-CIS Fraud Detection (10,000 transactions) |

---

## Quick Start

### Prerequisites

- Python 3.10+
- Node.js 18+

### 1. Install Python Dependencies

```powershell
cd d:\Trust-Aware-Federated-Fraud-Detection
pip install -r requirements.txt
pip install tabulate   # needed for report generation
```

### 2. Start the Backend

```powershell
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

API available at: **http://localhost:8000**  
Interactive docs: **http://localhost:8000/docs**

### 3. Start the Frontend

```powershell
cd frontend
npm install
npm run dev
```

Dashboard available at: **http://localhost:5173**

### 4. Default Login

| Field | Value |
|:---|:---|
| Username | `admin` |
| Password | `trustfl2024` |

---

## Reproducing All Experiments

Run from the project root (`d:\Trust-Aware-Federated-Fraud-Detection`):

```powershell
# Full experiment pipeline (all models, attacks, LDP)
python experiments\run_final_experiments.py

# Standalone LDP experiment (generates ldp_comparison.csv with exact values)
python experiments\run_ldp_experiment.py

# Generate the final evaluation report from CSV results
python experiments\generate_report.py

# Test fraud prediction API with 4 transaction types
python experiments\test_fraud_api.py
```

Expected outputs:
- `results/tables/model_comparison.csv`
- `results/tables/attack_comparison.csv`
- `results/tables/ldp_comparison.csv`
- `results/figures/*.png` (6 figures)
- `results/figures/confusion_matrices/*.png` (3 confusion matrices)
- `docs/final_evaluation_report.md`

---

## Interactive Dashboard Workflow

### Step 1: Generate Dataset
- Open **Settings** panel
- Click **Generate Synthetic Dataset** (or upload your own CSV)
- The system generates 10,000 transactions, splits across 5 banks, applies SMOTE, and trains centralized baselines automatically

### Step 2: Configure Bank Behaviors
- In **Settings**, set each bank's behavior profile:
  - `honest` — trains normally
  - `label-flip` — inverts fraud labels (adversarial)
  - `noisy-gradient` — injects Gaussian noise into updates (adversarial)
  - `intermittent-dropout` — skips 50% of rounds (faulty)
- Optionally enable Differential Privacy per bank with a custom epsilon (ε)

### Step 3: Run Federated Training
- Select **FedAvg** or **Trust-FL** aggregation strategy
- Set number of rounds (10 recommended)
- Click **Start Training**
- Monitor live progress in **Training Monitor**

### Step 4: Inspect Results
- **Trust Dashboard** — real-time trust scores per bank with quarantine status
- **Model Comparison** — accuracy/F1/AUC comparison across all 4 model types
- **Robustness Panel** — trust degradation curves and FedAvg vs Trust-FL accuracy under attack
- **Bank Status** — per-bank transaction counts, trust scores, and participation history

### Step 5: Test Fraud Prediction
- Navigate to **Fraud Predictor**
- Enter transaction fields (amount, product, card type, V-features)
- Select model: XGBoost, Trust-FL, FedAvg, or Centralized MLP
- Click **Predict** — the system returns fraud probability and confidence score

---

## Project Structure

```
Trust-Aware-Federated-Fraud-Detection/
├── backend/
│   ├── main.py                        # FastAPI application entrypoint
│   ├── app/
│   │   ├── api/routes.py              # All REST API routes (12 endpoints)
│   │   ├── core/
│   │   │   ├── config.py              # Paths, ports, allowed origins
│   │   │   ├── database.py            # SQLAlchemy + SQLite setup
│   │   │   └── auth.py                # JWT authentication
│   │   ├── models/
│   │   │   ├── bank.py                # Bank node SQLAlchemy model
│   │   │   └── trust.py               # TrustScoreHistory, RoundMetric, TrainingLog
│   │   └── services/
│   │       ├── aggregation.py         # TrustWeightedFedAvg (quarantine: Trust < 0.3 → weight=0)
│   │       ├── data_loader.py         # Dataset generation and non-IID split
│   │       ├── federated_learner.py   # FL training orchestration and background runner
│   │       ├── fraud_detector.py      # Centralized XGBoost training
│   │       ├── smote_handler.py       # Per-bank SMOTE class balancing
│   │       └── trust_score.py         # Trust = 0.4*Acc + 0.3*Cons + 0.3*Rel
│   ├── clients/
│   │   └── bank_client.py             # FraudMLP, attack profiles, DP noise injection
│   └── data/                          # Trained models (.pth, .joblib), bank CSVs
│       ├── bank_1_balanced.csv ... bank_5_balanced.csv
│       ├── xgboost_centralized.joblib
│       ├── scaler.joblib
│       └── encoders.joblib
├── frontend/
│   ├── src/
│   │   ├── App.jsx                    # Main app with panel routing
│   │   ├── components/
│   │   │   ├── TrustDashboard.jsx     # Live trust score charts
│   │   │   ├── TrainingMonitor.jsx    # Real-time training logs via WebSocket
│   │   │   ├── ModelComparison.jsx    # Benchmark comparison bar charts
│   │   │   ├── RobustnessPanel.jsx    # Attack visualisation
│   │   │   ├── FraudPredictor.jsx     # Real-time fraud prediction form
│   │   │   ├── BankStatus.jsx         # Per-bank status cards
│   │   │   └── SettingsPanel.jsx      # Dataset upload and bank configuration
│   │   └── services/api.js            # Axios API client
│   └── dist/                          # Production build output
├── experiments/
│   ├── run_final_experiments.py       # Full experiment pipeline (all models + attacks + LDP)
│   ├── run_ldp_experiment.py          # Standalone LDP experiment (produces ldp_comparison.csv)
│   ├── generate_report.py             # Generates final_evaluation_report.md from CSVs
│   └── test_fraud_api.py              # API tests (4 transaction types)
├── results/
│   ├── tables/
│   │   ├── model_comparison.csv       # Centralized vs FL model metrics (exact values)
│   │   ├── attack_comparison.csv      # Attack experiment results (exact values)
│   │   └── ldp_comparison.csv         # LDP epsilon experiment results (exact values)
│   └── figures/
│       ├── model_comparison.png
│       ├── roc_curves.png
│       ├── fedavg_vs_trustfl_rounds.png
│       ├── malicious_trust_degradation.png
│       ├── aggregation_weights.png
│       ├── privacy_vs_utility.png
│       └── confusion_matrices/
│           ├── xgboost.png
│           ├── fedavg.png
│           └── trust-fl.png
├── docs/
│   ├── final_evaluation_report.md     # Full experimental evaluation (19 sections)
│   └── PROJECT_AUDIT.md
├── FINAL_PROJECT_STATUS.md
├── FINAL_AUDIT_SUMMARY.md
└── README.md
```

---

## Key API Endpoints

| Method | Endpoint | Description |
|:---|:---|:---|
| POST | `/auth/login` | Authenticate and get JWT token |
| POST | `/upload/dataset` | Upload/generate dataset and train baselines |
| GET | `/banks/list` | List all bank nodes with current status |
| POST | `/banks/configure` | Set bank behavior profiles and DP settings |
| POST | `/train/federated` | Start FedAvg or Trust-FL training |
| POST | `/train/stop` | Stop active training |
| GET | `/model/global-accuracy` | Round-by-round accuracy history |
| GET | `/metrics/all` | Final metrics for all 4 model types |
| GET | `/banks/trust-history` | All banks' trust score history |
| GET | `/training/status` | Current training status and logs |
| POST | `/predict/fraud` | Real-time fraud prediction |
| WS | `/ws/training` | WebSocket for live training updates |

---

## Actual Experimental Results

All values sourced from experiment execution — not estimated.

### Centralized Models (`results/tables/model_comparison.csv`)

| Model | Accuracy | F1 | ROC-AUC |
|:---|---:|---:|---:|
| Logistic Regression | 65.5325% | 65.4337% | 70.1261% |
| Random Forest | 99.2987% | 99.2941% | 99.9872% |
| XGBoost | 95.1688% | 94.9291% | 98.8880% |
| MLP (Centralized) | 93.0130% | 93.0652% | 97.8118% |
| FedAvg | 87.6883% | 87.2718% | 94.2911% |
| Trust-FL | 86.5974% | 85.7301% | 94.7276% |

### Attack Experiments (`results/tables/attack_comparison.csv`)

| Attack | FedAvg Acc | Trust-FL Acc | Quarantine |
|:---|---:|---:|:---|
| Label Flip | 79.2727% | 77.8961% | No (10-round limit) |
| Noisy Gradient | 50.0000% | 68.7532% (+18.75pp) | No |
| Intermittent Dropout | 84.9091% | 85.1429% | Round 1 |

> Note: Trust-FL does not outperform FedAvg on label flipping in this 10-round run. It does show the strongest advantage (+18.75pp) on noisy gradient attacks.

### LDP Experiment (`results/tables/ldp_comparison.csv`)

| ε | Accuracy | F1 | ROC-AUC |
|:---|---:|---:|---:|
| ∞ (no DP) | 86.9610% | 86.2767% | 94.5882% |
| 10 | 86.4675% | 85.8462% | 93.8299% |
| 5 | 85.6623% | 85.0081% | 93.6533% |
| 1 | 77.9221% | 73.9424% | 90.1569% |
| 0.1 | 59.6883% | 63.4652% | 62.9776% |

---

## Requirements

Key Python dependencies (`requirements.txt`):

```
torch>=2.0
scikit-learn>=1.3
xgboost>=2.0
imbalanced-learn>=0.11
fastapi>=0.100
uvicorn>=0.23
sqlalchemy>=2.0
joblib>=1.3
pandas>=2.0
numpy>=1.24
matplotlib>=3.7
seaborn>=0.12
tabulate>=0.9         # Install separately: pip install tabulate
```

---

## Known Issues / Notes

1. The `on_event` startup hook in `backend/main.py` uses the deprecated FastAPI API — produces a harmless deprecation warning on startup but does not affect functionality.
2. Label-flip quarantine may not breach the 0.3 threshold within 10 rounds for all stochastic runs. This is a known limitation of short FL horizons; 50+ rounds reliably trigger quarantine.
3. The `tabulate` package is not included in most default Python environments. Install with `pip install tabulate` before running `generate_report.py`.

---

## License

Developed for academic submission as a final-year project. Not licensed for commercial use.
