import sys
import os
import warnings
import json
import time
import csv
import matplotlib.pyplot as plt
import seaborn as sns
from collections import OrderedDict
import copy

warnings.filterwarnings('ignore')

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, confusion_matrix, roc_curve

from backend.app.core.database import init_db, SessionLocal
from backend.app.core.config import DATA_DIR
from backend.app.services.data_loader import DataLoaderService
from backend.app.services.smote_handler import SmoteHandlerService
from backend.app.services.fraud_detector import FraudDetectorService
from backend.app.services.trust_score import TrustScoreService
from backend.app.models.trust import TrainingLog, TrustScoreHistory, RoundMetric
from backend.app.models.bank import Bank

RESULTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
os.makedirs(os.path.join(RESULTS_DIR, "figures", "confusion_matrices"), exist_ok=True)
os.makedirs(os.path.join(RESULTS_DIR, "tables"), exist_ok=True)
os.makedirs(os.path.join(RESULTS_DIR, "metrics"), exist_ok=True)

print("===============================================================")
print(" TRUST-FL: FINAL PROJECT EXPERIMENTS & EVALUATION")
print("===============================================================")

init_db()

# --- Helpers ---
class FraudMLP(nn.Module):
    def __init__(self, input_dim):
        super().__init__()
        self.network = nn.Sequential(
            nn.Linear(input_dim, 64), nn.ReLU(),
            nn.BatchNorm1d(64), nn.Dropout(0.3),
            nn.Linear(64, 32), nn.ReLU(),
            nn.BatchNorm1d(32), nn.Dropout(0.2),
            nn.Linear(32, 1), nn.Sigmoid()
        )
    def forward(self, x):
        return self.network(x)

def make_loader(X, y, batch_size=64, shuffle=False):
    ds = TensorDataset(torch.tensor(X.astype(np.float32)), torch.tensor(y.astype(np.float32).reshape(-1, 1)))
    return DataLoader(ds, batch_size=batch_size, shuffle=shuffle)

def train_local(model, loader, epochs=1, lr=0.001, device="cpu", dp_enabled=False, dp_epsilon=1.0):
    model.train()
    opt = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-4)
    crit = nn.BCELoss()
    for _ in range(epochs):
        for Xb, yb in loader:
            Xb, yb = Xb.to(device), yb.to(device)
            opt.zero_grad()
            crit(model(Xb), yb).backward()
            opt.step()
            
    # Apply DP noise directly to parameters for simulation if requested
    if dp_enabled:
        with torch.no_grad():
            for param in model.parameters():
                param.clamp_(-1.0, 1.0)
                sigma = 0.05 * (1.0 / dp_epsilon)
                noise = torch.normal(0, sigma, size=param.size()).to(device)
                param.add_(noise)

def evaluate(model, loader, device="cpu"):
    model.eval()
    crit = nn.BCELoss()
    total_loss, preds, probs, targets = 0.0, [], [], []
    with torch.no_grad():
        for Xb, yb in loader:
            Xb, yb = Xb.to(device), yb.to(device)
            out = model(Xb)
            # Prevent nan/inf and clamp for BCELoss numerical stability under extreme noisy gradient attacks
            out = torch.nan_to_num(out, nan=0.5)
            out = torch.clamp(out, min=1e-7, max=1.0 - 1e-7)
            total_loss += crit(out, yb).item() * Xb.size(0)
            p = out.cpu().numpy()
            probs.extend(p.flatten())
            preds.extend((p >= 0.5).astype(int).flatten())
            targets.extend(yb.cpu().numpy().flatten())
    n = len(loader.dataset)
    preds, probs, targets = np.array(preds), np.array(probs), np.array(targets)
    if len(targets) == 0: return 0, 0, 0, 0, 0, 0, None, None, None
    acc  = accuracy_score(targets, preds)
    prec = precision_score(targets, preds, zero_division=0)
    rec  = recall_score(targets, preds, zero_division=0)
    f1   = f1_score(targets, preds, zero_division=0)
    try: auc = roc_auc_score(targets, probs)
    except: auc = 0.5
    return total_loss / n, acc, prec, rec, f1, auc, targets, preds, probs

# --- Data Preparation ---
print("[STEP 1] Data Gen & Prep")
loader_svc = DataLoaderService()
if not os.path.exists(DATA_DIR / "ieee_cis_fraud.csv"):
    df_raw = loader_svc.generate_synthetic_data(n_samples=10000)
df = loader_svc.load_and_preprocess()
loader_svc.split_non_iid_banks(df, num_banks=5)
for i in range(1, 6):
    SmoteHandlerService.balance_bank_data(i)

dfs = [pd.read_csv(DATA_DIR / f"bank_{i}_balanced.csv") for i in range(1, 6)]
combined = pd.concat(dfs, ignore_index=True)
X_all = combined.drop(columns=['TransactionID', 'isFraud']).values.astype(np.float32)
y_all = combined['isFraud'].values.astype(np.float32)

X_tr, X_te, y_tr, y_te = train_test_split(X_all, y_all, test_size=0.2, random_state=42, stratify=y_all)
global_test_loader = make_loader(X_te, y_te, batch_size=64, shuffle=False)

def get_bank_loaders(behavior_profile="honest", malicious_bank=2):
    loaders, sizes = {}, {}
    for i in range(1, 6):
        df_b = pd.read_csv(DATA_DIR / f"bank_{i}_balanced.csv")
        X = df_b.drop(columns=['TransactionID', 'isFraud']).values.astype(np.float32)
        y = df_b['isFraud'].values.astype(np.float32)
        if i == malicious_bank and behavior_profile == "label-flip":
            y = 1.0 - y
        Xt, _, yt, _ = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
        loaders[i] = make_loader(Xt, yt, batch_size=32, shuffle=True)
        sizes[i] = len(Xt)
    return loaders, sizes

# --- Centralized Baselines ---
print("\n[STEP 2] Centralized Baselines")
centralized_results = []
roc_data = {}
confusion_matrices = {}

# Logistic Regression
t0 = time.time()
lr_model = LogisticRegression(max_iter=1000, random_state=42)
lr_model.fit(X_tr, y_tr)
lr_preds = lr_model.predict(X_te)
lr_probs = lr_model.predict_proba(X_te)[:, 1]
t_lr = time.time() - t0
lr_acc, lr_prec, lr_rec, lr_f1 = accuracy_score(y_te, lr_preds), precision_score(y_te, lr_preds), recall_score(y_te, lr_preds), f1_score(y_te, lr_preds)
lr_auc = roc_auc_score(y_te, lr_probs)
centralized_results.append({'Model': 'Logistic Regression', 'Accuracy': lr_acc, 'Precision': lr_prec, 'Recall': lr_rec, 'F1': lr_f1, 'ROC-AUC': lr_auc, 'Training Time': t_lr})
roc_data['Logistic Regression'] = roc_curve(y_te, lr_probs)

# Random Forest
t0 = time.time()
rf_model = RandomForestClassifier(n_estimators=100, random_state=42)
rf_model.fit(X_tr, y_tr)
rf_preds = rf_model.predict(X_te)
rf_probs = rf_model.predict_proba(X_te)[:, 1]
t_rf = time.time() - t0
rf_acc, rf_prec, rf_rec, rf_f1 = accuracy_score(y_te, rf_preds), precision_score(y_te, rf_preds), recall_score(y_te, rf_preds), f1_score(y_te, rf_preds)
rf_auc = roc_auc_score(y_te, rf_probs)
centralized_results.append({'Model': 'Random Forest', 'Accuracy': rf_acc, 'Precision': rf_prec, 'Recall': rf_rec, 'F1': rf_f1, 'ROC-AUC': rf_auc, 'Training Time': t_rf})
roc_data['Random Forest'] = roc_curve(y_te, rf_probs)

# XGBoost
t0 = time.time()
xgb_m = FraudDetectorService.train_centralized_xgboost()
t_xgb = time.time() - t0
centralized_results.append({'Model': 'XGBoost', 'Accuracy': xgb_m['accuracy'], 'Precision': xgb_m['precision'], 'Recall': xgb_m['recall'], 'F1': xgb_m['f1'], 'ROC-AUC': xgb_m['auc_roc'], 'Training Time': t_xgb})
import joblib
xgb_clf = joblib.load(DATA_DIR / "xgboost_centralized.joblib")
xgb_probs = xgb_clf.predict_proba(X_te)[:, 1]
xgb_preds = xgb_clf.predict(X_te)
roc_data['XGBoost'] = roc_curve(y_te, xgb_probs)
confusion_matrices['XGBoost'] = confusion_matrix(y_te, xgb_preds)

# MLP
t0 = time.time()
mlp_model = FraudMLP(X_all.shape[1])
train_loader = make_loader(X_tr, y_tr, batch_size=64, shuffle=True)
train_local(mlp_model, train_loader, epochs=5, lr=0.002)
_, mlp_acc, mlp_prec, mlp_rec, mlp_f1, mlp_auc, mlp_targets, mlp_preds, mlp_probs = evaluate(mlp_model, global_test_loader)
t_mlp = time.time() - t0
centralized_results.append({'Model': 'MLP', 'Accuracy': mlp_acc, 'Precision': mlp_prec, 'Recall': mlp_rec, 'F1': mlp_f1, 'ROC-AUC': mlp_auc, 'Training Time': t_mlp})
roc_data['MLP'] = roc_curve(mlp_targets, mlp_probs)

# --- FL Simulation Function ---
def run_fl_simulation(method, num_rounds=10, profile="honest", malicious_bank=2, dp_epsilon=None):
    print(f"\n[Running FL] Method: {method}, Profile: {profile}, DP: {dp_epsilon}")
    TrustScoreService.clear_cache()
    bank_loaders, bank_sizes = get_bank_loaders(behavior_profile=profile, malicious_bank=malicious_bank)
    global_model = FraudMLP(X_all.shape[1])
    db = SessionLocal()
    
    round_metrics = []
    trust_history = {i: [] for i in range(1,6)}
    weight_history = {i: [] for i in range(1,6)}
    
    t0 = time.time()
    
    for rnd in range(1, num_rounds + 1):
        global_w = [v.cpu().numpy().astype(np.float32) for v in global_model.state_dict().values()]
        client_weights, client_sizes_list, client_trust, client_accs = [], [], [], []
        
        for bank_id in range(1, 6):
            if profile == "intermittent-dropout" and bank_id == malicious_bank and np.random.rand() < 0.5:
                # Dropout
                rel = TrustScoreService.calculate_reliability(db, bank_id, rnd, success=False)
                prev_record = db.query(TrustScoreHistory).filter(TrustScoreHistory.bank_id == bank_id, TrustScoreHistory.round == rnd - 1).first()
                acc = prev_record.accuracy if prev_record else 0.0
                cons = prev_record.consistency if prev_record else 1.0
                trust = TrustScoreService.update_bank_trust(db, bank_id, rnd, acc, cons, rel)
                trust_history[bank_id].append(trust)
                weight_history[bank_id].append(0.0)
                continue
                
            local_model = FraudMLP(X_all.shape[1])
            sd = OrderedDict({k: torch.tensor(v.copy()).to(orig.dtype) for k, v, orig in zip(local_model.state_dict().keys(), global_w, local_model.state_dict().values())})
            local_model.load_state_dict(sd, strict=True)
            
            is_dp = (dp_epsilon is not None)
            train_local(local_model, bank_loaders[bank_id], epochs=1, lr=0.001, dp_enabled=is_dp, dp_epsilon=dp_epsilon if is_dp else 1.0)
            
            _, local_acc, _, _, _, _, _, _, _ = evaluate(local_model, bank_loaders[bank_id])
            local_w = [v.cpu().numpy().astype(np.float32) for v in local_model.state_dict().values()]
            
            if profile == "noisy-gradient" and bank_id == malicious_bank:
                local_w = [w + np.random.normal(0, 0.5, w.shape).astype(np.float32) for w in local_w]
            
            cons = TrustScoreService.calculate_consistency(bank_id, local_w, global_w)
            rel  = TrustScoreService.calculate_reliability(db, bank_id, rnd, success=True)
            trust = TrustScoreService.update_bank_trust(db, bank_id, rnd, local_acc, cons, rel)
            
            client_weights.append(local_w)
            client_sizes_list.append(bank_sizes[bank_id])
            client_trust.append(trust)
            client_accs.append(local_acc)
            trust_history[bank_id].append(trust)

        if method == "Trust-FL":
            effective_trust = [t if t >= 0.3 else 0.0 for t in client_trust]
            sum_trust = sum(effective_trust)
            w = [t / sum_trust for t in effective_trust] if sum_trust > 0 else [0.0]*len(effective_trust)
            
            # log weight history
            idx = 0
            for bank_id in range(1, 6):
                if len(weight_history[bank_id]) < rnd:
                    weight_history[bank_id].append(w[idx])
                    idx += 1
        else:
            total = sum(client_sizes_list)
            w = [n / total for n in client_sizes_list] if total > 0 else []
            idx = 0
            for bank_id in range(1, 6):
                if len(weight_history[bank_id]) < rnd:
                    weight_history[bank_id].append(w[idx])
                    idx += 1
            
        agg_w = [np.zeros(lw.shape, dtype=np.float32) for lw in client_weights[0]] if len(client_weights) > 0 else global_w
        if sum(w) > 0:
            for cw, wi in zip(client_weights, w):
                for idx_layer, layer in enumerate(cw):
                    agg_w[idx_layer] += layer * wi
            
        sd = OrderedDict({k: torch.tensor(v.copy()).to(orig.dtype) for k, v, orig in zip(global_model.state_dict().keys(), agg_w, global_model.state_dict().values())})
        global_model.load_state_dict(sd, strict=True)
        
        loss, acc, prec, rec, f1, auc, targets, preds, probs = evaluate(global_model, global_test_loader)
        round_metrics.append({'Round': rnd, 'Accuracy': acc, 'Precision': prec, 'Recall': rec, 'F1': f1, 'Loss': loss, 'AUC': auc})
        
        if rnd == num_rounds:
            final_targets, final_preds, final_probs = targets, preds, probs
            
    db.close()
    t_tot = time.time() - t0
    
    return {
        'metrics': round_metrics,
        'trust_history': trust_history,
        'weight_history': weight_history,
        'final_targets': final_targets,
        'final_preds': final_preds,
        'final_probs': final_probs,
        'time': t_tot
    }

print("\n[STEP 3] Standard FL & Trust-FL (Honest)")
fedavg_res = run_fl_simulation("FedAvg", num_rounds=10, profile="honest")
trustfl_res = run_fl_simulation("Trust-FL", num_rounds=10, profile="honest")

centralized_results.append({'Model': 'FedAvg', 'Accuracy': fedavg_res['metrics'][-1]['Accuracy'], 'Precision': fedavg_res['metrics'][-1]['Precision'], 'Recall': fedavg_res['metrics'][-1]['Recall'], 'F1': fedavg_res['metrics'][-1]['F1'], 'ROC-AUC': fedavg_res['metrics'][-1]['AUC'], 'Training Time': fedavg_res['time']})
centralized_results.append({'Model': 'Trust-FL', 'Accuracy': trustfl_res['metrics'][-1]['Accuracy'], 'Precision': trustfl_res['metrics'][-1]['Precision'], 'Recall': trustfl_res['metrics'][-1]['Recall'], 'F1': trustfl_res['metrics'][-1]['F1'], 'ROC-AUC': trustfl_res['metrics'][-1]['AUC'], 'Training Time': trustfl_res['time']})

roc_data['FedAvg'] = roc_curve(fedavg_res['final_targets'], fedavg_res['final_probs'])
roc_data['Trust-FL'] = roc_curve(trustfl_res['final_targets'], trustfl_res['final_probs'])

confusion_matrices['FedAvg'] = confusion_matrix(fedavg_res['final_targets'], fedavg_res['final_preds'])
confusion_matrices['Trust-FL'] = confusion_matrix(trustfl_res['final_targets'], trustfl_res['final_preds'])

print("\n[STEP 4] Attack Experiments")
attack_results = []
attacks = ['label-flip', 'noisy-gradient', 'intermittent-dropout']

for atk in attacks:
    atk_fedavg = run_fl_simulation("FedAvg", num_rounds=10, profile=atk, malicious_bank=2)
    atk_trustfl = run_fl_simulation("Trust-FL", num_rounds=10, profile=atk, malicious_bank=2)
    
    # Determine quarantine round for Trust-FL
    q_round = "Never"
    for r, w in enumerate(atk_trustfl['weight_history'][2]):
        if w == 0.0:
            q_round = r + 1
            break
            
    attack_results.append({
        'Attack': atk.title().replace('-', ' '),
        'FedAvg Accuracy': atk_fedavg['metrics'][-1]['Accuracy'],
        'Trust-FL Accuracy': atk_trustfl['metrics'][-1]['Accuracy'],
        'FedAvg F1': atk_fedavg['metrics'][-1]['F1'],
        'Trust-FL F1': atk_trustfl['metrics'][-1]['F1'],
        'Quarantine': f"Round {q_round}" if q_round != "Never" else "No Quarantine"
    })

# Store specifically label flip trust/weight history for graphs
lf_trust_hist = run_fl_simulation("Trust-FL", num_rounds=10, profile="label-flip", malicious_bank=2)

print("\n[STEP 5] DP Experiments")
dp_epsilons = [None, 10, 5, 1, 0.1] # None = infinity
dp_accs, dp_f1s = [], []
for eps in dp_epsilons:
    res = run_fl_simulation("Trust-FL", num_rounds=10, profile="honest", dp_epsilon=eps)
    dp_accs.append(res['metrics'][-1]['Accuracy'])
    dp_f1s.append(res['metrics'][-1]['F1'])

# --- Save CSVs ---
print("\n[STEP 6] Saving Data")
with open(os.path.join(RESULTS_DIR, "tables", "model_comparison.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=centralized_results[0].keys())
    w.writeheader()
    w.writerows(centralized_results)
    
with open(os.path.join(RESULTS_DIR, "tables", "attack_comparison.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=attack_results[0].keys())
    w.writeheader()
    w.writerows(attack_results)

# --- Graphs ---
print("\n[STEP 7] Generating Graphs")
plt.style.use('seaborn-v0_8-darkgrid')

# 1. Model Accuracy & F1
models = [r['Model'] for r in centralized_results]
accs = [r['Accuracy'] for r in centralized_results]
f1s = [r['F1'] for r in centralized_results]

fig, ax = plt.subplots(figsize=(10, 5))
x = np.arange(len(models))
w = 0.35
ax.bar(x - w/2, accs, w, label='Accuracy', color='royalblue')
ax.bar(x + w/2, f1s, w, label='F1 Score', color='darkorange')
ax.set_xticks(x)
ax.set_xticklabels(models, rotation=45)
ax.legend()
plt.tight_layout()
plt.savefig(os.path.join(RESULTS_DIR, "figures", "model_comparison.png"), dpi=300)
plt.close()

# 2. ROC Curves
plt.figure(figsize=(8,6))
for m, (fpr, tpr, thresholds) in roc_data.items():
    # Retrieve AUC from centralized_results if available
    auc_val = 0.5
    for r in centralized_results:
        if r['Model'] == m:
            auc_val = r['ROC-AUC']
            break
    plt.plot(fpr, tpr, lw=2, label=f"{m} (AUC = {auc_val:.4f})")
plt.plot([0,1],[0,1], color='gray', linestyle='--')
plt.xlabel("False Positive Rate")
plt.ylabel("True Positive Rate")
plt.title("ROC Curves")
plt.legend(loc="lower right")
plt.tight_layout()
plt.savefig(os.path.join(RESULTS_DIR, "figures", "roc_curves.png"), dpi=300)
plt.close()

# 3. Round-by-round FedAvg vs Trust-FL
rounds = range(1, 11)
fa_acc = [m['Accuracy'] for m in fedavg_res['metrics']]
tf_acc = [m['Accuracy'] for m in trustfl_res['metrics']]
fa_f1 = [m['F1'] for m in fedavg_res['metrics']]
tf_f1 = [m['F1'] for m in trustfl_res['metrics']]

plt.figure(figsize=(10,4))
plt.subplot(1,2,1)
plt.plot(rounds, fa_acc, label='FedAvg', marker='o')
plt.plot(rounds, tf_acc, label='Trust-FL', marker='s')
plt.title('Accuracy vs Round')
plt.legend()
plt.subplot(1,2,2)
plt.plot(rounds, fa_f1, label='FedAvg', marker='o')
plt.plot(rounds, tf_f1, label='Trust-FL', marker='s')
plt.title('F1 vs Round')
plt.legend()
plt.tight_layout()
plt.savefig(os.path.join(RESULTS_DIR, "figures", "fedavg_vs_trustfl_rounds.png"), dpi=300)
plt.close()

# 4. Quarantine / Trust Score graph for Label Flipping
plt.figure(figsize=(8,5))
for bank_id, t_hist in lf_trust_hist['trust_history'].items():
    lbl = f"Bank {bank_id}" + (" (Malicious)" if bank_id == 2 else "")
    plt.plot(rounds, t_hist, label=lbl, marker='o', lw=2)
plt.axhline(y=0.3, color='r', linestyle='--', label='Quarantine Threshold')
plt.title("Trust Score Degradation (Label Flipping on Bank 2)")
plt.xlabel("Round")
plt.ylabel("Trust Score")
plt.legend()
plt.tight_layout()
plt.savefig(os.path.join(RESULTS_DIR, "figures", "malicious_trust_degradation.png"), dpi=300)
plt.close()

# 5. Aggregation Weight graph for Label Flipping
plt.figure(figsize=(8,5))
for bank_id, w_hist in lf_trust_hist['weight_history'].items():
    lbl = f"Bank {bank_id}" + (" (Malicious)" if bank_id == 2 else "")
    plt.plot(rounds, w_hist, label=lbl, marker='s', lw=2)
plt.title("Aggregation Weight vs Round (Label Flipping on Bank 2)")
plt.xlabel("Round")
plt.ylabel("Aggregation Weight")
plt.legend()
plt.tight_layout()
plt.savefig(os.path.join(RESULTS_DIR, "figures", "aggregation_weights.png"), dpi=300)
plt.close()

# 6. DP Privacy vs Utility
eps_labels = ["inf", "10", "5", "1", "0.1"]
plt.figure(figsize=(6,4))
plt.plot(eps_labels, dp_accs, marker='o', label='Accuracy')
plt.plot(eps_labels, dp_f1s, marker='s', label='F1')
plt.gca().invert_xaxis()
plt.title("Utility vs Privacy (Epsilon)")
plt.xlabel("Epsilon (Smaller = More Private)")
plt.ylabel("Metric Score")
plt.legend()
plt.tight_layout()
plt.savefig(os.path.join(RESULTS_DIR, "figures", "privacy_vs_utility.png"), dpi=300)
plt.close()

# 7. Confusion Matrices
for m, cm in confusion_matrices.items():
    plt.figure(figsize=(5,4))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues')
    plt.title(f"Confusion Matrix: {m}")
    plt.ylabel('True')
    plt.xlabel('Predicted')
    plt.tight_layout()
    plt.savefig(os.path.join(RESULTS_DIR, "figures", "confusion_matrices", f"{m.lower().replace(' ', '_')}.png"), dpi=300)
    plt.close()

print("\n[OK] Evaluation complete. Results saved in results/")
