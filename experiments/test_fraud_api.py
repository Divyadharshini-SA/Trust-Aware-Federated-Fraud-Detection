import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient
from backend.main import app
import json

client = TestClient(app)

print("==================================================")
print(" FRAUD PREDICTION API TESTS (/predict/fraud)")
print("==================================================")

# 1. Normal Transaction (Low Risk)
# Small amount, no missing C/D features
normal_tx = {
    "TransactionDT": 86400,
    "TransactionAmt": 15.50,
    "ProductCD": "W",
    "card1": 10486,
    "card4": "visa",
    "card6": "debit",
    "P_emaildomain": "gmail.com",
    "C1": 1.0, "C2": 1.0, "C13": 1.0,
    "D1": 0.0, "D2": 0.0
}
# Add V features
for i in range(1, 31):
    normal_tx[f"V{i}"] = 1.0

# 2. High-Risk Transaction
# Very large amount, weird email, weird V features
high_risk_tx = {
    "TransactionDT": 186400,
    "TransactionAmt": 2500.00,
    "ProductCD": "C",
    "card1": 40486,
    "card4": "mastercard",
    "card6": "credit",
    "P_emaildomain": "anonymous.com",
    "C1": 15.0, "C2": 22.0, "C13": 45.0,
    "D1": 150.0, "D2": 150.0
}
for i in range(1, 31):
    high_risk_tx[f"V{i}"] = 100.0

# 3. Edge-case / Boundary Transaction
# Missing many features, exact 0s, weird categorical
edge_tx = {
    "TransactionDT": 0,
    "TransactionAmt": 0.0,
    "ProductCD": "UNKNOWN",
    "card1": 0,
    "card4": "UNKNOWN",
    "card6": "UNKNOWN"
}
# Missing C and D and V features (API should impute with 0.0)

# 4. Invalid transaction format
invalid_tx = {
    "hello": "world"
} # Will be handled by the imputation but lacks all expected cols

tests = [
    ("Normal Transaction", normal_tx),
    ("High-Risk Transaction", high_risk_tx),
    ("Edge-Case Transaction", edge_tx),
    ("Invalid Transaction", invalid_tx)
]

# Run tests on XGBoost centralized model
for name, tx in tests:
    print(f"\n--- Testing: {name} ---")
    try:
        response = client.post("/predict/fraud?model_type=xgboost", json=tx)
        if response.status_code == 200:
            res = response.json()
            print(f"Status: SUCCESS")
            print(f"Prediction: {res['prediction']}")
            print(f"Fraud Probability: {res['probability']:.2f}%")
            print(f"Confidence: {res['confidence']:.2f}%")
        else:
            print(f"Status: FAILED")
            print(f"Error Code: {response.status_code}")
            print(f"Response: {response.text}")
    except Exception as e:
        print(f"Exception: {str(e)}")

print("\n[OK] API testing complete.")
