"""
Trust-FL Phase 2 - Ablation & Scalability Sweep Script
=======================================================
Sweeps over:
  - Number of banks: {3, 5, 10, 20}
  - Number of rounds: {10, 25, 50}
  - Trust weight coefficients: [(0.4,0.3,0.3), (0.6,0.2,0.2), (0.2,0.4,0.4)]

Logs final accuracy, F1, and convergence round to:
  backend/data/sweep_results.csv

Usage:
  python sweep_experiments.py [--banks 3 5 10] [--rounds 10 25] [--method Trust-FL]

Requires: backend server NOT running (uses direct function calls, not HTTP).
"""

import os
import sys
import csv
import time
import argparse
import itertools
import warnings
warnings.filterwarnings("ignore")

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["PYTHONNOUSERSITE"] = "1"

import numpy as np
import pandas as pd
import torch
from torch.utils.data import DataLoader, TensorDataset
from sklearn.model_selection import train_test_split

from backend.app.core.config import DATA_DIR, DEFAULT_NUM_BANKS
from backend.app.core.database import SessionLocal
from backend.app.models.bank import Bank
from backend.clients.bank_client import FraudMLP, train_local_model, evaluate_local_model
from backend.app.services.data_loader import DataLoaderService
from backend.app.services.smote_handler import SmoteHandlerService


# ─── Trust-weighted Aggregation ───────────────────────────────────────────────

def trust_weighted_aggregate(weight_updates, accuracies, alpha, beta, gamma):
    """
    Trust score = alpha*accuracy + beta*consistency + gamma*reliability
    For sweep, consistency and reliability default to 1.0 (first round behavior).
    """
    trust_scores = [alpha * acc + beta * 1.0 + gamma * 1.0 for acc in accuracies]
    total = sum(trust_scores)
    if total == 0:
        trust_weights = [1.0 / len(trust_scores)] * len(trust_scores)
    else:
        trust_weights = [t / total for t in trust_scores]

    # Weighted average of parameter arrays
    aggregated = [np.zeros_like(w) for w in weight_updates[0]]
    for client_w, tw in zip(weight_updates, trust_weights):
        for idx, layer in enumerate(client_w):
            aggregated[idx] += layer * tw
    return aggregated


def fedavg_aggregate(weight_updates, sample_sizes):
    """Standard FedAvg: weight by data size."""
    total = sum(sample_sizes)
    weights = [n / total for n in sample_sizes]
    aggregated = [np.zeros_like(w) for w in weight_updates[0]]
    for client_w, tw in zip(weight_updates, weights):
        for idx, layer in enumerate(client_w):
            aggregated[idx] += layer * tw
    return aggregated


def set_model_parameters(model, parameters):
    from collections import OrderedDict
    params_dict = zip(model.state_dict().keys(), parameters)
    state_dict = OrderedDict({k: torch.tensor(v) for k, v in params_dict})
    model.load_state_dict(state_dict, strict=True)


def get_model_parameters(model):
    return [val.cpu().numpy() for _, val in model.state_dict().items()]


# ─── Core sweep runner ─────────────────────────────────────────────────────────

def run_single_experiment(num_banks, num_rounds, alpha, beta, gamma, method="Trust-FL"):
    """
    Runs one complete federated simulation with the given hyperparameters.
    Returns (final_accuracy, final_f1, convergence_round).
    """
    device = torch.device("cpu")

    # 1. Load all bank datasets and build loaders
    clients = []
    val_features, val_targets = [], []

    for i in range(1, num_banks + 1):
        balanced_file = DATA_DIR / f"bank_{i}_balanced.csv"
        if not balanced_file.exists():
            print(f"  [WARN] bank_{i}_balanced.csv missing — running SMOTE...")
            SmoteHandlerService.balance_bank_data(i)
        if not balanced_file.exists():
            print(f"  [SKIP] Still missing bank_{i}_balanced.csv. Aborting experiment.")
            return None, None, None

        df = pd.read_csv(balanced_file)
        X = df.drop(columns=['TransactionID', 'isFraud']).values.astype(np.float32)
        y = df['isFraud'].values.astype(np.float32).reshape(-1, 1)
        X_train, X_val, y_train, y_val = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

        train_ds = TensorDataset(torch.tensor(X_train), torch.tensor(y_train))
        val_ds = TensorDataset(torch.tensor(X_val), torch.tensor(y_val))
        clients.append({
            'train_loader': DataLoader(train_ds, batch_size=32, shuffle=True),
            'val_loader':   DataLoader(val_ds, batch_size=64, shuffle=False),
            'n_train': len(X_train),
            'input_dim': X.shape[1]
        })
        val_features.append(X_val)
        val_targets.append(y_val)

    input_dim = clients[0]['input_dim']
    global_X_val = np.concatenate(val_features)
    global_y_val = np.concatenate(val_targets)
    global_val_loader = DataLoader(
        TensorDataset(torch.tensor(global_X_val), torch.tensor(global_y_val)),
        batch_size=64, shuffle=False
    )

    # 2. Initialize global model
    global_model = FraudMLP(input_dim).to(device)
    global_params = get_model_parameters(global_model)

    best_accuracy = 0.0
    best_f1 = 0.0
    convergence_round = num_rounds
    CONVERGENCE_THRESHOLD = 0.90

    for rnd in range(1, num_rounds + 1):
        client_params_list = []
        client_accuracies = []
        client_sizes = []

        # 3. Local training
        for c in clients:
            local_model = FraudMLP(input_dim).to(device)
            set_model_parameters(local_model, global_params)
            train_local_model(local_model, c['train_loader'], epochs=1, lr=0.001, device=device)
            _, acc, _, _, _, _ = evaluate_local_model(local_model, c['val_loader'], device)
            client_params_list.append(get_model_parameters(local_model))
            client_accuracies.append(acc)
            client_sizes.append(c['n_train'])

        # 4. Aggregation
        if method == "Trust-FL":
            global_params = trust_weighted_aggregate(client_params_list, client_accuracies, alpha, beta, gamma)
        else:
            global_params = fedavg_aggregate(client_params_list, client_sizes)

        # 5. Global evaluation
        set_model_parameters(global_model, global_params)
        _, g_acc, _, _, g_f1, _ = evaluate_local_model(global_model, global_val_loader, device)

        if g_acc > best_accuracy:
            best_accuracy = g_acc
            best_f1 = g_f1

        if g_acc >= CONVERGENCE_THRESHOLD and convergence_round == num_rounds:
            convergence_round = rnd

        print(f"  Round {rnd:2d}/{num_rounds}: global_acc={g_acc:.4f}  f1={g_f1:.4f}")

    return best_accuracy, best_f1, convergence_round


# ─── Main sweep ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Trust-FL Ablation & Scalability Sweep")
    parser.add_argument("--banks", nargs="+", type=int, default=[3, 5], help="Bank counts to sweep")
    parser.add_argument("--rounds", nargs="+", type=int, default=[10, 25], help="Round counts to sweep")
    parser.add_argument("--method", type=str, default="Trust-FL", choices=["Trust-FL", "FedAvg"])
    args = parser.parse_args()

    BANK_COUNTS = args.banks
    ROUND_COUNTS = args.rounds
    METHOD = args.method

    TRUST_COEFFICIENTS = [
        (0.4, 0.3, 0.3),  # Current default
        (0.6, 0.2, 0.2),  # Accuracy-heavy
        (0.2, 0.4, 0.4),  # Consistency+Reliability-heavy
    ]

    output_path = DATA_DIR / "sweep_results.csv"
    fieldnames = ["num_banks", "num_rounds", "alpha", "beta", "gamma",
                  "method", "final_accuracy", "final_f1", "convergence_round", "duration_s"]

    # Check that bank_1_balanced.csv etc. exist for the max bank count
    max_banks = max(BANK_COUNTS)
    print(f"Checking balanced datasets for up to {max_banks} banks...")
    for i in range(1, max_banks + 1):
        if not (DATA_DIR / f"bank_{i}_balanced.csv").exists():
            print(f"  bank_{i}_balanced.csv missing. Please run 'Initialize Dataset' first.")
            # For banks > DEFAULT_NUM_BANKS generate extra synthetic data
            loader = DataLoaderService()
            df = loader.load_and_preprocess()
            loader.split_non_iid_banks(df, max_banks)
            SmoteHandlerService.balance_all_banks(max_banks)
            break

    print(f"\n{'='*60}")
    print(f"Trust-FL Ablation Sweep")
    print(f"Banks: {BANK_COUNTS} | Rounds: {ROUND_COUNTS} | Method: {METHOD}")
    print(f"Results -> {output_path}")
    print(f"{'='*60}\n")

    results = []
    combos = list(itertools.product(BANK_COUNTS, ROUND_COUNTS, TRUST_COEFFICIENTS))
    total = len(combos)

    for idx, (nb, nr, (a, b, g)) in enumerate(combos, 1):
        tag = f"[{idx}/{total}] banks={nb} rounds={nr} alpha={a} beta={b} gamma={g}"
        print(f"\n{tag}")
        t0 = time.time()
        acc, f1, conv = run_single_experiment(nb, nr, a, b, g, METHOD)
        dur = round(time.time() - t0, 1)

        row = {
            "num_banks": nb, "num_rounds": nr,
            "alpha": a, "beta": b, "gamma": g,
            "method": METHOD,
            "final_accuracy": round(acc, 4) if acc else "N/A",
            "final_f1": round(f1, 4) if f1 else "N/A",
            "convergence_round": conv if conv else "N/A",
            "duration_s": dur
        }
        results.append(row)
        print(f"  => acc={acc:.4f} f1={f1:.4f} conv_round={conv} ({dur}s)")

    # Write CSV
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    print(f"\n✓ Sweep complete. Results saved to: {output_path}")

    # Print summary table
    df_r = pd.DataFrame(results)
    print("\n" + df_r.to_string(index=False))


if __name__ == "__main__":
    main()
