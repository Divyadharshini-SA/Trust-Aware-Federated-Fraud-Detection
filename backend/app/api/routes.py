import os
import joblib
import torch
import numpy as np
import pandas as pd
from typing import Dict, Any, Optional, List
import shap
from fastapi import APIRouter, UploadFile, Depends, HTTPException, Form, BackgroundTasks, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from backend.app.core.database import get_db, SessionLocal
from backend.app.core.config import DATA_DIR, UPLOAD_DIR, DEFAULT_NUM_BANKS
from backend.app.models.bank import Bank
from backend.app.models.trust import TrustScoreHistory, RoundMetric, TrainingLog
from backend.app.services.data_loader import DataLoaderService
from backend.app.services.fraud_detector import FraudDetectorService
from backend.app.services.federated_learner import FederatedLearnerService
from backend.app.core.auth import get_current_user, authenticate_user, create_token
from backend.clients.bank_client import FraudMLP

router = APIRouter()

# 0. User Authentication Login
@router.post("/auth/login")
def login(credentials: Dict[str, str]):
    username = credentials.get("username")
    password = credentials.get("password")
    if not username or not password:
        raise HTTPException(status_code=400, detail="Missing username or password.")
    authenticated = authenticate_user(username, password)
    if not authenticated:
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    token = create_token(authenticated)
    return {"token": token, "username": authenticated}


# 1. Dataset Loading & Preprocessing
@router.post("/upload/dataset")
async def upload_dataset(
    file: Optional[UploadFile] = None, 
    num_banks: int = Form(DEFAULT_NUM_BANKS),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """
    Uploads a custom credit card dataset or triggers the synthetic IEEE-CIS dataset generator
    if no file is provided. Normalizes, splits non-IID into bank CSVs, and fits baselines.
    """
    loader = DataLoaderService()
    file_path = None

    try:
        # Clear existing logs
        db.query(TrainingLog).delete()
        db.query(RoundMetric).delete()
        db.query(TrustScoreHistory).delete()
        db.commit()

        if file:
            # Save uploaded CSV file
            file_path = UPLOAD_DIR / file.filename
            with open(file_path, "wb") as f:
                content = await file.read()
                f.write(content)
            
            log = TrainingLog(level="INFO", message=f"Dataset uploaded: {file.filename}")
            db.add(log)
            db.commit()
        else:
            log = TrainingLog(level="INFO", message="No dataset uploaded. Launching synthetic IEEE-CIS generator...")
            db.add(log)
            db.commit()

        # Load and preprocess
        df = loader.load_and_preprocess(file_path)
        
        # Split non-IID bank datasets
        loader.split_non_iid_banks(df, num_banks)

        # Log completion
        log_comp = TrainingLog(level="INFO", message="Dataset preprocessing and multi-bank split completed.")
        db.add(log_comp)
        db.commit()

        # Run centralized baselines right away
        log_baselines = TrainingLog(level="INFO", message="Training centralized baseline models (XGBoost and PyTorch MLP)...")
        db.add(log_baselines)
        db.commit()

        xgb_metrics = FraudDetectorService.train_centralized_xgboost()
        mlp_metrics = FederatedLearnerService.train_centralized_mlp()

        log_baselines_done = TrainingLog(
            level="INFO", 
            message=f"Baselines ready! Centralized XGBoost Acc={xgb_metrics['accuracy']:.4f}, Centralized MLP Acc={mlp_metrics['accuracy']:.4f}"
        )
        db.add(log_baselines_done)
        db.commit()

        return {
            "status": "success",
            "message": "Dataset processed and split successfully. Centralized baseline models trained.",
            "baselines": {
                "xgboost": xgb_metrics,
                "mlp": mlp_metrics
            }
        }
    except Exception as e:
        log_err = TrainingLog(level="ERROR", message=f"Dataset load failed: {str(e)}")
        db.add(log_err)
        db.commit()
        raise HTTPException(status_code=500, detail=str(e))


# 1b. Load Real Kaggle IEEE-CIS Dataset
@router.post("/dataset/load-kaggle")
async def load_kaggle_dataset(
    transaction_file: UploadFile,
    identity_file: Optional[UploadFile] = None,
    num_banks: int = Form(DEFAULT_NUM_BANKS),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user)
):
    """
    Accepts real Kaggle IEEE-CIS Fraud Detection CSVs (train_transaction.csv and optionally
    train_identity.csv), merges them, preprocesses, and runs the full pipeline.
    """
    loader = DataLoaderService()
    try:
        # Clear existing metrics and logs for a fresh run
        db.query(TrainingLog).delete()
        db.query(RoundMetric).delete()
        db.query(TrustScoreHistory).delete()
        db.commit()

        # Save transaction file
        tx_path = UPLOAD_DIR / transaction_file.filename
        with open(tx_path, "wb") as f:
            f.write(await transaction_file.read())

        # Save identity file if provided
        id_path = None
        if identity_file:
            id_path = UPLOAD_DIR / identity_file.filename
            with open(id_path, "wb") as f:
                f.write(await identity_file.read())

        log = TrainingLog(level="INFO", message=f"Kaggle dataset uploaded: {transaction_file.filename}")
        db.add(log)
        db.commit()

        # Load and merge Kaggle CSVs
        loader.load_real_kaggle_dataset(str(tx_path), str(id_path) if id_path else None)

        # Standard preprocessing and partitioning pipeline
        df = loader.load_and_preprocess()
        loader.split_non_iid_banks(df, num_banks)

        # Train centralized baselines
        xgb_metrics = FraudDetectorService.train_centralized_xgboost()
        mlp_metrics = FederatedLearnerService.train_centralized_mlp()

        log_done = TrainingLog(
            level="INFO",
            message=f"Kaggle dataset processed. XGBoost Acc={xgb_metrics['accuracy']:.4f}, MLP Acc={mlp_metrics['accuracy']:.4f}"
        )
        db.add(log_done)
        db.commit()

        return {
            "status": "success",
            "message": "Real Kaggle dataset loaded, partitioned, and baselines trained.",
            "baselines": {"xgboost": xgb_metrics, "mlp": mlp_metrics}
        }
    except Exception as e:
        log_err = TrainingLog(level="ERROR", message=f"Kaggle dataset load failed: {str(e)}")
        db.add(log_err)
        db.commit()
        raise HTTPException(status_code=500, detail=str(e))


# 2. Get Banks List
@router.get("/banks/list")
def list_banks(db: Session = Depends(get_db)):
    banks = db.query(Bank).all()
    return [
        {
            "id": b.id,
            "name": b.name,
            "status": b.status,
            "transaction_count": b.transaction_count,
            "fraud_count": b.fraud_count,
            "local_accuracy": b.local_accuracy,
            "current_trust_score": b.current_trust_score,
            "behavior_profile": b.behavior_profile,
            "dp_enabled": b.dp_enabled,
            "dp_epsilon": b.dp_epsilon
        }
        for b in banks
    ]


# 2b. Configure Bank Node Settings
@router.post("/banks/configure")
def configure_banks(config: List[Dict[str, Any]], db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    for bank_cfg in config:
        bank_id = bank_cfg.get("id")
        profile = bank_cfg.get("behavior_profile")
        dp_enabled = bank_cfg.get("dp_enabled", False)
        dp_epsilon = bank_cfg.get("dp_epsilon", 1.0)

        if profile not in ["honest", "label-flip", "noisy-gradient", "intermittent-dropout"]:
            raise HTTPException(status_code=400, detail=f"Invalid behavior profile: {profile}")

        bank = db.query(Bank).filter(Bank.id == bank_id).first()
        if bank:
            bank.behavior_profile = profile
            bank.dp_enabled = dp_enabled
            bank.dp_epsilon = dp_epsilon
    db.commit()
    return {"status": "success", "message": "Bank node configurations updated successfully."}


# 3. Get Specific Bank Trust Score History
@router.get("/bank/{id}/trust-score")
def bank_trust_score(id: int, db: Session = Depends(get_db)):
    bank = db.query(Bank).filter(Bank.id == id).first()
    if not bank:
        raise HTTPException(status_code=404, detail="Bank not found")

    history = db.query(TrustScoreHistory)\
        .filter(TrustScoreHistory.bank_id == id)\
        .order_by(TrustScoreHistory.round.asc())\
        .all()

    return {
        "bank_id": bank.id,
        "name": bank.name,
        "current_trust_score": bank.current_trust_score,
        "history": [
            {
                "round": h.round,
                "accuracy": h.accuracy,
                "consistency": h.consistency,
                "reliability": h.reliability,
                "trust_score": h.trust_score,
                "timestamp": h.timestamp
            }
            for h in history
        ]
    }


# 3b. Get All Banks Trust Score History
@router.get("/banks/trust-history")
def all_banks_trust_history(db: Session = Depends(get_db)):
    banks = db.query(Bank).all()
    results = {}
    for bank in banks:
        history = db.query(TrustScoreHistory)\
            .filter(TrustScoreHistory.bank_id == bank.id)\
            .order_by(TrustScoreHistory.round.asc())\
            .all()
        results[bank.id] = {
            "name": bank.name,
            "behavior_profile": bank.behavior_profile,
            "history": [
                {
                    "round": h.round,
                    "trust_score": h.trust_score,
                    "accuracy": h.accuracy,
                    "consistency": h.consistency,
                    "reliability": h.reliability
                }
                for h in history
            ]
        }
    return results


# 4. Trigger Federated Learning Training
@router.post("/train/federated")
def train_federated(config: Dict[str, Any], db: Session = Depends(get_db), current_user: str = Depends(get_current_user)):
    rounds = config.get("rounds", 10)
    method = config.get("method", "Trust-FL")  # 'Trust-FL' or 'FedAvg'

    if method not in ["Trust-FL", "FedAvg"]:
        raise HTTPException(status_code=400, detail="Invalid aggregation method. Use 'Trust-FL' or 'FedAvg'.")

    # Verify that local bank datasets exist
    for i in range(1, DEFAULT_NUM_BANKS + 1):
        bank_file = DATA_DIR / f"bank_{i}_balanced.csv"
        if not bank_file.exists():
            raise HTTPException(status_code=400, detail=f"Bank {i} balanced dataset not found. Please upload/generate dataset first.")

    success = FederatedLearnerService.run_training_in_background(rounds, method)
    if not success:
        return {"status": "error", "message": "Training is already in progress."}

    return {"status": "success", "message": f"Federated simulation ({method}) started in background."}


# 5. Stop Federated Learning Training
@router.post("/train/stop")
def stop_federated(current_user: str = Depends(get_current_user)):
    stopped = FederatedLearnerService.stop_training()
    if not stopped:
        return {"status": "error", "message": "No active training session to stop."}
    return {"status": "success", "message": "Federated training session stopped."}


# 6. Global Model Accuracy history
@router.get("/model/global-accuracy")
def global_accuracy(db: Session = Depends(get_db)):
    metrics = db.query(RoundMetric).order_by(RoundMetric.round.asc()).all()
    return [
        {
            "round": m.round,
            "method": m.method,
            "accuracy": m.accuracy,
            "precision": m.precision,
            "recall": m.recall,
            "f1": m.f1,
            "auc_roc": m.auc_roc
        }
        for m in metrics
    ]


# 7. Get All Model Metrics (Centralized vs FedAvg vs Trust-FL)
@router.get("/metrics/all")
def get_all_metrics(db: Session = Depends(get_db)):
    # 1. Centralized XGBoost
    xgb_path = DATA_DIR / "metrics_centralized_xgboost.joblib"
    xgb_metrics = joblib.load(xgb_path) if xgb_path.exists() else None

    # 2. Centralized MLP
    mlp_path = DATA_DIR / "metrics_centralized_mlp.joblib"
    mlp_metrics = joblib.load(mlp_path) if mlp_path.exists() else None

    # 3. Federated FedAvg final round
    fedavg_metric = db.query(RoundMetric)\
        .filter(RoundMetric.method == "FedAvg")\
        .order_by(RoundMetric.round.desc())\
        .first()

    # 4. Federated Trust-FL final round
    trust_fl_metric = db.query(RoundMetric)\
        .filter(RoundMetric.method == "Trust-FL")\
        .order_by(RoundMetric.round.desc())\
        .first()

    return {
        "centralized_xgboost": xgb_metrics,
        "centralized_mlp": mlp_metrics,
        "fedavg": {
            "method": "FedAvg MLP",
            "accuracy": fedavg_metric.accuracy,
            "precision": fedavg_metric.precision,
            "recall": fedavg_metric.recall,
            "f1": fedavg_metric.f1,
            "auc_roc": fedavg_metric.auc_roc,
            "round": fedavg_metric.round
        } if fedavg_metric else None,
        "trust_fl": {
            "method": "Trust-FL MLP",
            "accuracy": trust_fl_metric.accuracy,
            "precision": trust_fl_metric.precision,
            "recall": trust_fl_metric.recall,
            "f1": trust_fl_metric.f1,
            "auc_roc": trust_fl_metric.auc_roc,
            "round": trust_fl_metric.round
        } if trust_fl_metric else None
    }


# 8. Training status and logs
@router.get("/training/status")
def training_status(db: Session = Depends(get_db)):
    status = FederatedLearnerService.get_status()
    logs = db.query(TrainingLog).order_by(TrainingLog.timestamp.desc()).limit(100).all()
    
    return {
        "status": status,
        "logs": [
            {
                "timestamp": l.timestamp.strftime("%Y-%m-%d %H:%M:%S") if l.timestamp else "",
                "level": l.level,
                "message": l.message
            }
            for l in logs
        ]
    }


# 9. Real-Time Fraud Predictor Endpoint
@router.post("/predict/fraud")
def predict_fraud(transaction: Dict[str, Any], model_type: str = "trust-fl"):
    """
    Accepts raw transaction fields, applies the exact same preprocessing used during training,
    runs the selected model, and returns prediction + SHAP feature attribution.

    model_type: 'xgboost' | 'mlp_centralized' | 'fedavg' | 'trust-fl'
    """
    if model_type not in ["xgboost", "mlp_centralized", "fedavg", "trust-fl"]:
        raise HTTPException(status_code=400, detail="Invalid model_type. Choose: xgboost, mlp_centralized, fedavg, trust-fl")

    # Resolve model file path
    if model_type == "xgboost":
        model_file = DATA_DIR / "xgboost_centralized.joblib"
    elif model_type == "mlp_centralized":
        model_file = DATA_DIR / "mlp_centralized.pth"
    else:  # fedavg or trust-fl
        model_file = DATA_DIR / f"global_mlp_{model_type}.pth"
        if not model_file.exists():
            # Fallback for underscore naming variant
            model_file = DATA_DIR / f"global_mlp_{model_type.replace('-', '_')}.pth"

    if not model_file.exists():
        raise HTTPException(
            status_code=400,
            detail=f"Model '{model_type}' not found at {model_file}. Train the model first via the dashboard."
        )

    # Load preprocessing artefacts
    scaler_file = DATA_DIR / "scaler.joblib"
    encoders_file = DATA_DIR / "encoders.joblib"
    card1_meta_file = DATA_DIR / "card1_meta.joblib"

    if not scaler_file.exists() or not encoders_file.exists():
        raise HTTPException(status_code=400, detail="Preprocessing artifacts not found. Upload or generate a dataset first.")

    scaler = joblib.load(scaler_file)
    encoders = joblib.load(encoders_file)
    card1_meta = joblib.load(card1_meta_file) if card1_meta_file.exists() else None

    # ------------------------------------------------------------------ #
    #  PREPROCESSING — identical to the training pipeline                 #
    # ------------------------------------------------------------------ #
    try:
        df = pd.DataFrame([transaction])

        v_cols = [f"V{i}" for i in range(1, 31)]
        expected_cols = ['TransactionDT', 'TransactionAmt', 'ProductCD', 'card1',
                         'card4', 'card6', 'P_emaildomain', 'C1', 'C2', 'C13', 'D1', 'D2'] + v_cols

        # Fill missing columns with 0
        for c in expected_cols:
            if c not in df.columns:
                df[c] = 0.0

        # Coerce numeric fields to float
        numeric_inputs = ['TransactionDT', 'TransactionAmt', 'card1', 'C1', 'C2', 'C13', 'D1', 'D2'] + v_cols
        for c in numeric_inputs:
            df[c] = pd.to_numeric(df[c], errors='coerce').fillna(0.0)

        # Encode categorical columns using the persisted LabelEncoders
        for col, le in encoders.items():
            if col in df.columns:
                val = str(df.loc[0, col])
                if val not in le.classes_:
                    df[col] = int(le.transform([le.classes_[0]])[0])
                else:
                    df[col] = int(le.transform([val])[0])

        # Scale 37 numeric features matching scaler's feature_names_in_
        features_to_scale = getattr(scaler, 'feature_names_in_', None)
        if features_to_scale is not None:
            df[features_to_scale] = scaler.transform(df[features_to_scale])
        else:
            scale_cols = ['TransactionDT', 'TransactionAmt', 'C1', 'C2', 'C13', 'D1', 'D2'] + v_cols
            df[scale_cols] = scaler.transform(df[scale_cols])

        # Scale card1
        if card1_meta:
            df['card1'] = (df['card1'] - card1_meta['mean']) / card1_meta['std']
        else:
            df['card1'] = (df['card1'] - 9500.0) / 4900.0

        # Keep features in exact order expected by trained models
        X_features = df[expected_cols].copy()

        # Safety cast
        for col in X_features.columns:
            X_features[col] = pd.to_numeric(X_features[col], errors='coerce').fillna(0.0)

        X_array = X_features.values.astype(np.float32)

        # ------------------------------------------------------------------ #
        #  INFERENCE                                                          #
        # ------------------------------------------------------------------ #
        if model_type == "xgboost":
            clf = joblib.load(model_file)
            prob = float(clf.predict_proba(X_features)[0, 1])
        else:
            input_dim = X_array.shape[1]
            mlp = FraudMLP(input_dim)
            mlp.load_state_dict(torch.load(model_file, map_location=torch.device("cpu")))
            mlp.eval()
            with torch.no_grad():
                prob = float(mlp(torch.tensor(X_array)).numpy().flatten()[0])

        is_fraud = int(prob >= 0.5)
        fraud_prob = float(np.clip(prob, 0.0, 1.0))
        non_fraud_prob = float(1.0 - fraud_prob)
        confidence = fraud_prob if is_fraud == 1 else non_fraud_prob

        # ------------------------------------------------------------------ #
        #  SHAP EXPLANATIONS                                                  #
        # ------------------------------------------------------------------ #
        shap_result = None
        try:
            N_SHAP_FEATURES = 10  # return top-N most impactful features

            if model_type == "xgboost":
                clf = joblib.load(model_file)
                explainer = shap.TreeExplainer(clf)
                shap_values = explainer.shap_values(X_features)
                sv = shap_values[0] if getattr(shap_values, 'ndim', 1) > 1 else shap_values
            else:
                background_path = DATA_DIR / "bank_1_balanced.csv"
                if background_path.exists():
                    bg_df = pd.read_csv(background_path)
                    bg_X = bg_df.drop(columns=['TransactionID', 'isFraud'], errors='ignore')
                    bg_X = bg_X[[c for c in expected_cols if c in bg_X.columns]]
                    bg_sample = shap.sample(bg_X.values.astype(np.float32), 50, random_state=42)
                else:
                    bg_sample = np.zeros((1, X_array.shape[1]), dtype=np.float32)

                def mlp_predict(x):
                    mlp.eval()
                    with torch.no_grad():
                        out = mlp(torch.tensor(x.astype(np.float32)))
                        out = torch.nan_to_num(out, nan=0.5)
                        out = torch.clamp(out, 1e-7, 1 - 1e-7)
                        return out.numpy().flatten()

                explainer = shap.KernelExplainer(mlp_predict, bg_sample)
                shap_values_obj = explainer.shap_values(X_array, nsamples=100)
                sv = shap_values_obj[0] if hasattr(shap_values_obj, '__len__') else shap_values_obj

            sv_arr = np.array(sv).flatten()
            top_indices = np.argsort(np.abs(sv_arr))[::-1][:N_SHAP_FEATURES]

            top_features = []
            for idx in top_indices:
                fname = expected_cols[idx]
                raw_val = float(X_array[0, idx])
                shap_val = float(sv_arr[idx])
                top_features.append({
                    "feature": fname,
                    "value": round(raw_val, 4),
                    "shap_value": round(shap_val, 4),
                    "direction": "increases_fraud" if shap_val > 0 else "decreases_fraud"
                })

            shap_result = {
                "explainer": "TreeExplainer" if model_type == "xgboost" else "KernelExplainer",
                "top_features": top_features,
                "base_value": float(explainer.expected_value)
                    if hasattr(explainer, 'expected_value') and not isinstance(explainer.expected_value, list)
                    else None
            }
        except Exception as shap_err:
            shap_result = {"error": f"SHAP computation failed: {str(shap_err)}"}

        return {
            "model_type": model_type,
            "prediction": "Fraud" if is_fraud == 1 else "Non-Fraud",
            "is_fraud": is_fraud,
            "fraud_probability": round(fraud_prob, 6),
            "non_fraud_probability": round(non_fraud_prob, 6),
            "probability": round(fraud_prob * 100, 2),
            "confidence": round(confidence * 100, 2),
            "shap": shap_result
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Inference failed: {str(e)}")


# 10. WebSocket Endpoint for progress monitoring
@router.websocket("/ws/training")
async def websocket_training(websocket: WebSocket):
    await websocket.accept()
    FederatedLearnerService.register_websocket(websocket)
    
    # Send initial status
    status = FederatedLearnerService.get_status()
    # Send current bank configurations
    db = SessionLocal()
    try:
        banks = db.query(Bank).all()
        banks_list = [
            {
                "id": b.id,
                "name": b.name,
                "status": b.status,
                "transaction_count": b.transaction_count,
                "fraud_count": b.fraud_count,
                "local_accuracy": b.local_accuracy,
                "current_trust_score": b.current_trust_score
            }
            for b in banks
        ]
        await websocket.send_json({
            "type": "connection_established",
            "status": status,
            "banks": banks_list
        })

        # Keep connection open
        while True:
            # We wait for messages (like ping) if any, but mostly we just push updates
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        FederatedLearnerService.unregister_websocket(websocket)
    except Exception:
        FederatedLearnerService.unregister_websocket(websocket)
    finally:
        db.close()
