"""
Standalone LDP experiment to get exact final-round metrics per epsilon value.
Outputs results/tables/ldp_comparison.csv with actual measured values.
"""
import sys, os, warnings, csv
warnings.filterwarnings('ignore')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score
from collections import OrderedDict

from backend.app.core.config import DATA_DIR

RESULTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")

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
    ds = TensorDataset(torch.tensor(X.astype(np.float32)), torch.tensor(y.astype(np.float32).reshape(-1,1)))
    return DataLoader(ds, batch_size=batch_size, shuffle=shuffle)

def train_local(model, loader, epochs=1, lr=0.001, dp_enabled=False, dp_epsilon=1.0):
    model.train()
    opt = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-4)
    crit = nn.BCELoss()
    for _ in range(epochs):
        for Xb, yb in loader:
            opt.zero_grad()
            crit(model(Xb), yb).backward()
            opt.step()
    if dp_enabled:
        with torch.no_grad():
            for param in model.parameters():
                param.clamp_(-1.0, 1.0)
                sigma = 0.05 * (1.0 / dp_epsilon)
                param.add_(torch.normal(0, sigma, size=param.size()))

def evaluate(model, loader):
    model.eval()
    preds, probs, targets = [], [], []
    with torch.no_grad():
        for Xb, yb in loader:
            out = model(Xb)
            out = torch.nan_to_num(out, nan=0.5)
            out = torch.clamp(out, 1e-7, 1-1e-7)
            p = out.numpy().flatten()
            probs.extend(p)
            preds.extend((p >= 0.5).astype(int))
            targets.extend(yb.numpy().flatten())
    preds, probs, targets = np.array(preds), np.array(probs), np.array(targets)
    acc = accuracy_score(targets, preds)
    prec = precision_score(targets, preds, zero_division=0)
    rec = recall_score(targets, preds, zero_division=0)
    f1 = f1_score(targets, preds, zero_division=0)
    try: auc = roc_auc_score(targets, probs)
    except: auc = 0.5
    return acc, prec, rec, f1, auc

# Load data
print("Loading data...")
dfs = [pd.read_csv(DATA_DIR / f"bank_{i}_balanced.csv") for i in range(1,6)]
combined = pd.concat(dfs, ignore_index=True)
X_all = combined.drop(columns=['TransactionID','isFraud']).values.astype(np.float32)
y_all = combined['isFraud'].values.astype(np.float32)
X_tr, X_te, y_tr, y_te = train_test_split(X_all, y_all, test_size=0.2, random_state=42, stratify=y_all)
global_test_loader = make_loader(X_te, y_te)

bank_loaders, bank_sizes = {}, {}
for i in range(1, 6):
    df_b = pd.read_csv(DATA_DIR / f"bank_{i}_balanced.csv")
    X = df_b.drop(columns=['TransactionID','isFraud']).values.astype(np.float32)
    y = df_b['isFraud'].values.astype(np.float32)
    Xt, _, yt, _ = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    bank_loaders[i] = make_loader(Xt, yt, batch_size=32, shuffle=True)
    bank_sizes[i] = len(Xt)

def run_dp(dp_epsilon, num_rounds=10):
    label = "inf" if dp_epsilon is None else str(dp_epsilon)
    print(f"  Running epsilon={label}")
    global_model = FraudMLP(X_all.shape[1])
    for rnd in range(1, num_rounds+1):
        global_w = [v.cpu().numpy().astype(np.float32) for v in global_model.state_dict().values()]
        client_weights, client_trusts = [], []
        for bank_id in range(1, 6):
            local_model = FraudMLP(X_all.shape[1])
            sd = OrderedDict({k: torch.tensor(v.copy()).to(o.dtype)
                              for k,v,o in zip(local_model.state_dict().keys(), global_w,
                                               local_model.state_dict().values())})
            local_model.load_state_dict(sd)
            is_dp = dp_epsilon is not None
            train_local(local_model, bank_loaders[bank_id], epochs=1, lr=0.001,
                        dp_enabled=is_dp, dp_epsilon=dp_epsilon if is_dp else 1.0)
            local_w = [v.cpu().numpy().astype(np.float32) for v in local_model.state_dict().values()]
            client_weights.append(local_w)
            client_trusts.append(1.0)  # honest clients, simplified
        total = sum(bank_sizes.values())
        weights = [bank_sizes[i]/total for i in range(1,6)]
        agg = [np.zeros_like(w, dtype=np.float32) for w in client_weights[0]]
        for cw, wi in zip(client_weights, weights):
            for idx, layer in enumerate(cw):
                agg[idx] += layer * wi
        sd = OrderedDict({k: torch.tensor(v.copy()).to(o.dtype)
                          for k,v,o in zip(global_model.state_dict().keys(), agg,
                                           global_model.state_dict().values())})
        global_model.load_state_dict(sd)
    acc, prec, rec, f1, auc = evaluate(global_model, global_test_loader)
    return {"Epsilon": label, "Accuracy": acc, "Precision": prec, "Recall": rec, "F1": f1, "ROC-AUC": auc}

print("Running LDP experiments...")
epsilons = [None, 10, 5, 1, 0.1]
rows = []
for eps in epsilons:
    row = run_dp(eps)
    rows.append(row)
    print(f"    eps={row['Epsilon']:>5}: Acc={row['Accuracy']:.6f}, F1={row['F1']:.6f}, AUC={row['ROC-AUC']:.6f}")

out_path = os.path.join(RESULTS_DIR, "tables", "ldp_comparison.csv")
with open(out_path, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)

print(f"\n[OK] LDP results saved to {out_path}")
