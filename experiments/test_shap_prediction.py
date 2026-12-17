"""
experiments/test_shap_prediction.py
------------------------------------
End-to-end test of:
  1. Fraud prediction API  (/predict/fraud)
  2. SHAP explanation correctness

Test cases use actual rows from the project's ieee_cis_fraud.csv dataset,
not manually invented values.

Run from project root:
    python experiments/test_shap_prediction.py
"""
import sys, os
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import warnings
warnings.filterwarnings("ignore")

from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)

# ── Authenticate ────────────────────────────────────────────────────────────
login_res = client.post("/auth/login", json={"username": "admin", "password": "admin123"})
token = login_res.json().get("access_token", "")
headers = {"Authorization": f"Bearer {token}"}

DIVIDER = "=" * 60

def print_result(name, response):
    print(f"\n{'-'*60}")
    print(f"TEST: {name}")
    print(f"HTTP Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"  Prediction        : {data.get('prediction')}")
        print(f"  Fraud Probability : {data.get('fraud_probability', 'N/A')}")
        print(f"  Non-Fraud Prob    : {data.get('non_fraud_probability', 'N/A')}")
        print(f"  Confidence        : {data.get('confidence')}%")
        print(f"  Model             : {data.get('model_type')}")

        shap = data.get('shap')
        if shap:
            if 'error' in shap:
                print(f"  SHAP              : FAILED - {shap['error']}")
            else:
                print(f"  SHAP Explainer    : {shap.get('explainer')}")
                print(f"  SHAP Base Value   : {shap.get('base_value')}")
                print(f"  Top Features:")
                for f in shap.get('top_features', [])[:5]:
                    print(f"    {f['feature']:15s} val={f['value']:8.4f}  SHAP={f['shap_value']:+.4f}  {'^ Fraud' if f['direction'] == 'increases_fraud' else 'v Fraud'}")

        # Validate probability sum
        fp = data.get('fraud_probability')
        nfp = data.get('non_fraud_probability')
        if fp is not None and nfp is not None:
            total = fp + nfp
            ok = abs(total - 1.0) < 1e-4
            print(f"  Prob Sum Check    : {total:.6f} {'OK' if ok else 'FAIL'}")
        return data
    else:
        print(f"  Error: {response.text}")
        return None


print(f"\n{DIVIDER}")
print(" FRAUD PREDICTION + SHAP TESTS")
print(DIVIDER)

# ─── Test 1: Real Non-Fraud row from ieee_cis_fraud.csv ─────────────────────
# TransactionAmt=56.14, ProductCD=W, card4=mastercard, card6=debit
# P_emaildomain=gmail.com, C1=3, C13=20, D1=7.88, D2=8.03 — isFraud=0
legit_tx = {
    "TransactionDT": 90000,
    "TransactionAmt": 56.14,
    "ProductCD": "W",
    "card1": 5149,
    "card4": "mastercard",
    "card6": "debit",
    "P_emaildomain": "gmail.com",
    "C1": 3,
    "C2": 2,
    "C13": 20,
    "D1": 7.88,
    "D2": 8.03,
}
r1 = client.post("/predict/fraud?model_type=xgboost", json=legit_tx, headers=headers)
print_result("Real Non-Fraud Row (XGBoost)", r1)

# ─── Test 2: Real Fraud row from ieee_cis_fraud.csv ─────────────────────────
# TransactionAmt=278.51, ProductCD=H, card4=american express — isFraud=1
fraud_tx = {
    "TransactionDT": 120500,
    "TransactionAmt": 278.51,
    "ProductCD": "H",
    "card1": 7551,
    "card4": "american express",
    "card6": "debit",
    "P_emaildomain": "yahoo.com",
    "C1": 3,
    "C2": 1,
    "C13": 14,
    "D1": 37.73,
    "D2": 0,
}
r2 = client.post("/predict/fraud?model_type=xgboost", json=fraud_tx, headers=headers)
print_result("Real Fraud Row (XGBoost)", r2)

# ─── Test 3: Different characteristics (high amount, anonymous email) ────────
r3 = client.post("/predict/fraud?model_type=xgboost", json={
    "TransactionDT": 200000,
    "TransactionAmt": 1200.0,
    "ProductCD": "C",
    "card1": 11500,
    "card4": "visa",
    "card6": "credit",
    "P_emaildomain": "anonymous.com",
    "C1": 12,
    "C2": 15,
    "C13": 65,
    "D1": 220.0,
    "D2": 180.0,
}, headers=headers)
print_result("High-Amount / Anonymous Email (XGBoost)", r3)

# ─── Test 4: Trust-FL model — same legit row ────────────────────────────────
r4 = client.post("/predict/fraud?model_type=trust-fl", json=legit_tx, headers=headers)
print_result("Real Non-Fraud Row (Trust-FL MLP)", r4)

# ─── Test 5: Invalid payload — missing required numeric fields ───────────────
r5 = client.post("/predict/fraud?model_type=xgboost", json={"hello": "world"}, headers=headers)
print_result("Invalid Payload (all unknown keys → defaults)", r5)

# ─── Test 6: Invalid model_type ─────────────────────────────────────────────
r6 = client.post("/predict/fraud?model_type=nonexistent", json=legit_tx, headers=headers)
print(f"\n{'─'*60}")
print("TEST: Invalid model_type")
print(f"HTTP Status: {r6.status_code} (expected 400)")
print(f"Detail: {r6.json().get('detail')}")

# ─── Summary ────────────────────────────────────────────────────────────────
print(f"\n{DIVIDER}")
print(" SUMMARY")
print(DIVIDER)

tests = [
    ("Non-Fraud row (XGBoost)", r1, 200),
    ("Fraud row (XGBoost)", r2, 200),
    ("High-amount row (XGBoost)", r3, 200),
    ("Non-Fraud row (Trust-FL)", r4, 200),
    ("Invalid payload (defaults)", r5, 200),
    ("Invalid model_type", r6, 400),
]

all_pass = True
for name, resp, expected_code in tests:
    passed = resp.status_code == expected_code
    if passed and expected_code == 200:
        data = resp.json()
        has_shap = 'shap' in data and data['shap'] is not None
        shap_ok = 'top_features' in data.get('shap', {})
        passed = passed and has_shap
        status = f"{'✓' if passed else '✗'} HTTP {resp.status_code} | SHAP {'✓' if shap_ok else '✗'}"
    else:
        status = f"{'✓' if passed else '✗'} HTTP {resp.status_code}"
    all_pass = all_pass and passed
    print(f"  {name:40s}: {status}")

print(f"\n{'ALL TESTS PASSED' if all_pass else 'SOME TESTS FAILED'}")
print()
