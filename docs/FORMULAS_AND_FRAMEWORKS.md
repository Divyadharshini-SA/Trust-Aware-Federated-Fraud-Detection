# Trust-Aware Federated Fraud Detection (Trust-FL)
## Mathematical Formulas, Algorithms, Techniques, and Frameworks Reference Manual

> **Document Scope:** This comprehensive reference manual details every mathematical formula, algorithm, data preprocessing technique, optimization method, evaluation metric, and software framework used in the **Trust-Aware Federated Fraud Detection System**.

---

## 1. Mathematical Formulas

### 1.1 Combined Trust Score Formula

The **Trust Score** ($T_i^{(t)}$) for bank client $i$ at federated communication round $t$ evaluates the trustworthiness and reliability of client weight updates. It is computed as a weighted linear combination of three core components:

$$T_i^{(t)} = w_{\text{acc}} \cdot A_i^{(t)} + w_{\text{cons}} \cdot C_i^{(t)} + w_{\text{rel}} \cdot R_i^{(t)}$$

**Default Weight Hyperparameters:**
* $w_{\text{acc}} = 0.4$ (40% weight on local accuracy)
* $w_{\text{cons}} = 0.3$ (30% weight on parameter update consistency)
* $w_{\text{rel}} = 0.3$ (30% weight on historical round participation reliability)

**Bounded Range:**
$$T_i^{(t)} \in [0.0, 1.0]$$

```python
# Code Reference: backend/app/services/trust_score.py
trust_score = 0.4 * accuracy + 0.3 * consistency + 0.3 * reliability
trust_score = float(np.clip(trust_score, 0.0, 1.0))
```

---

### 1.2 Accuracy Component ($A_i^{(t)}$)

The **Accuracy Component** represents bank $i$'s local model classification accuracy evaluated on its validation dataset during round $t$:

$$A_i^{(t)} = \frac{TP_i^{(t)} + TN_i^{(t)}}{TP_i^{(t)} + TN_i^{(t)} + FP_i^{(t)} + FN_i^{(t)}}$$

Where:
* $TP_i^{(t)}$: True Positives (correctly identified fraud)
* $TN_i^{(t)}$: True Negatives (correctly identified non-fraud)
* $FP_i^{(t)}$: False Positives (legitimate transactions flagged as fraud)
* $FN_i^{(t)}$: False Negatives (fraudulent transactions missed)

---

### 1.3 Consistency Component ($C_i^{(t)}$)

The **Consistency Component** measures the directional alignment between a client's current local weight update vector and its previous local weight update vector using **Cosine Similarity**. This detects erratic weight trajectory perturbations or adversarial model poisoning updates.

#### Step 1: Compute Local Weight Update Vector
The local weight update vector $u_i^{(t)}$ for bank $i$ at round $t$ is the element-wise difference between the client's trained weights $W_{\text{client}, i}^{(t)}$ and the global model weights from the start of round $t$, $W_{\text{global}}^{(t-1)}$:

$$u_i^{(t)} = \text{flatten}\left(W_{\text{client}, i}^{(t)}\right) - \text{flatten}\left(W_{\text{global}}^{(t-1)}\right)$$

#### Step 2: Compute Cosine Similarity
$$C_i^{(t)} = \max\left(0.0, \frac{u_i^{(t)} \cdot u_i^{(t-1)}}{\|u_i^{(t)}\|_2 \cdot \|u_i^{(t-1)}\|_2}\right)$$

Where:
* $u_i^{(t)} \cdot u_i^{(t-1)}$ is the dot product of successive update vectors.
* $\|u_i^{(t)}\|_2 = \sqrt{\sum_{k} (u_{i,k}^{(t)})^2}$ is the Euclidean $L_2$-norm.
* The result is clipped at $0.0$ to prevent negative contribution from opposing gradient directions.
* For the initial round ($t = 1$), $C_i^{(1)} = 1.0$.

```python
# Code Reference: backend/app/services/trust_score.py
current_update = curr_flat - glob_flat
cosine_sim = np.dot(current_update, prev_update) / (np.linalg.norm(current_update) * np.linalg.norm(prev_update))
return float(max(0.0, cosine_sim))
```

---

### 1.4 Reliability Component ($R_i^{(t)}$)

The **Reliability Component** tracks the historical participation stability and uptime of bank client $i$ across communication rounds using an **Exponential Moving Average (EMA)**:

$$R_i^{(t)} = \alpha_{\text{rel}} \cdot R_i^{(t-1)} + (1 - \alpha_{\text{rel}}) \cdot S_i^{(t)}$$

Where:
* $\alpha_{\text{rel}} = 0.9$ (Decay factor giving 90% weight to historical reliability).
* $S_i^{(t)} \in \{0.0, 1.0\}$ is the round success status indicator:
  $$S_i^{(t)} = \begin{cases} 1.0, & \text{if client } i \text{ completed local training and submitted weights successfully} \\ 0.0, & \text{if client } i \text{ disconnected, timed out, or failed} \end{cases}$$
* Initial condition: $R_i^{(1)} = 1.0$.

```python
# Code Reference: backend/app/services/trust_score.py
reliability = 0.9 * prev_reliability + 0.1 * success_val
return float(np.clip(reliability, 0.0, 1.0))
```

---

### 1.5 Quarantine Mechanism ($\tilde{T}_i^{(t)}$)

To prevent compromised, malicious, or highly noisy clients from corrupting the global model parameters, a **Quarantine Threshold** $\tau = 0.3$ is enforced. Any client with a Trust Score below $0.3$ is zero-weighted (quarantined).

$$\tilde{T}_i^{(t)} = \begin{cases} T_i^{(t)}, & \text{if } T_i^{(t)} \ge \tau \quad (\tau = 0.3) \\ 0.0, & \text{if } T_i^{(t)} < \tau \quad (\text{Client Quarantined}) \end{cases}$$

```python
# Code Reference: backend/app/services/aggregation.py
effective_trust = [t if t >= 0.3 else 0.0 for t in trust_scores]
```

---

### 1.6 Trust-Aware Federated Averaging (Trust-FL) Aggregation

In **Trust-FL**, parameter aggregation weights $\alpha_i^{(t)}$ are normalized proportional to each client's **Effective Trust Score** $\tilde{T}_i^{(t)}$, rather than sample counts:

#### Normalized Trust Weights:
$$\alpha_i^{(t)} = \begin{cases} \frac{\tilde{T}_i^{(t)}}{\sum_{j=1}^{K} \tilde{T}_j^{(t)}}, & \text{if } \sum_{j=1}^{K} \tilde{T}_j^{(t)} > 0 \\ \frac{1}{K}, & \text{if all clients are quarantined} \end{cases}$$

#### Global Parameter Update Rule:
$$W_{\text{global}}^{(t)} = \sum_{i=1}^{K} \alpha_i^{(t)} \cdot W_{\text{client}, i}^{(t)}$$

Where $K$ is the total number of bank clients participating in round $t$.

```python
# Code Reference: backend/app/services/aggregation.py
sum_trust = sum(effective_trust)
trust_weights = [t / sum_trust for t in effective_trust]
for client_w, weight in zip(weights_list, trust_weights):
    for idx, layer in enumerate(client_w):
        aggregated_weights[idx] += layer.astype(np.float32) * weight
```

---

### 1.7 Standard Federated Averaging (FedAvg) Baseline

For standard **FedAvg** (used as a baseline comparison), parameter aggregation weights $\beta_i^{(t)}$ are proportional to the number of local training samples $n_i$ at each bank:

$$\beta_i^{(t)} = \frac{n_i}{\sum_{j=1}^{K} n_j}$$

$$W_{\text{global}}^{(t)} = \sum_{i=1}^{K} \beta_i^{(t)} \cdot W_{\text{client}, i}^{(t)}$$

---

### 1.8 SMOTE Oversampling Formula

To handle severe credit card fraud class imbalance, **SMOTE (Synthetic Minority Over-sampling Technique)** creates synthetic minority (fraud) instances along the line segments joining minority class nearest neighbors.

For a minority class transaction vector $x_i$, a neighbor $x_{zi}$ is selected from its $k$-nearest neighbors ($k = \min(5, N_{\text{minority}} - 1)$):

$$x_{\text{new}} = x_i + \lambda \cdot (x_{zi} - x_i)$$

Where:
* $\lambda \sim U(0, 1)$ is a random scalar drawn uniformly from $[0, 1]$.
* $x_{\text{new}}$ is the synthetic fraud transaction added to balance the dataset to 50% fraud / 50% non-fraud.

---

### 1.9 Feature Scaling (StandardScaler)

Continuous numerical features are standardized to zero mean and unit variance:

$$z = \frac{x - \mu}{\sigma}$$

Where:
* $\mu = \frac{1}{N} \sum_{m=1}^{N} x_m$ is the feature mean.
* $\sigma = \sqrt{\frac{1}{N} \sum_{m=1}^{N} (x_m - \mu)^2}$ is the standard deviation.

---

### 1.10 Machine Learning Evaluation Metrics

Let $TP$, $TN$, $FP$, and $FN$ represent True Positives, True Negatives, False Positives, and False Negatives, respectively:

| Metric | Formula | Description |
|:---|:---|:---|
| **Accuracy** | $\text{Accuracy} = \frac{TP + TN}{TP + TN + FP + FN}$ | Overall proportion of correct predictions. |
| **Precision** | $\text{Precision} = \frac{TP}{TP + FP}$ | Proportion of true fraud cases among all flagged transactions. |
| **Recall (TPR)** | $\text{Recall} = \frac{TP}{TP + FN}$ | Proportion of actual fraud cases caught by the model. |
| **F1-Score** | $\text{F1} = 2 \cdot \frac{\text{Precision} \cdot \text{Recall}}{\text{Precision} + \text{Recall}} = \frac{2 TP}{2 TP + FP + FN}$ | Harmonic mean of Precision and Recall. |
| **False Positive Rate** | $\text{FPR} = \frac{FP}{FP + TN}$ | Proportion of legitimate transactions incorrectly flagged. |
| **ROC-AUC** | $\text{AUC} = \int_{0}^{1} \text{TPR}(\text{FPR}) \, d(\text{FPR})$ | Area under the Receiver Operating Characteristic curve. |

---

### 1.11 Deep Learning Neural Network Loss Function & Optimizer

#### Model Architecture (FraudMLP)
The neural network model is a 3-layer Multi-Layer Perceptron (MLP):
$$\text{Architecture: } \text{Input}(37) \xrightarrow{\text{Linear}} 64 \xrightarrow{\text{ReLU, BatchNorm, Dropout(0.3)}} 32 \xrightarrow{\text{ReLU, BatchNorm, Dropout(0.2)}} 1 \xrightarrow{\text{Sigmoid}}$$

#### Binary Cross-Entropy Loss (BCELoss)
$$\mathcal{L}(y, \hat{y}) = -\frac{1}{N} \sum_{m=1}^{N} \left[ y_m \log(\hat{y}_m) + (1 - y_m) \log(1 - \hat{y}_m) \right]$$

Where $y_m \in \{0, 1\}$ is the ground truth fraud label and $\hat{y}_m \in [0, 1]$ is the predicted probability.

#### Adam Optimizer with Weight Decay ($L_2$ Regularization)
$$\theta_t = \theta_{t-1} - \eta \cdot \left( \frac{\hat{m}_t}{\sqrt{\hat{v}_t} + \epsilon} + \lambda \theta_{t-1} \right)$$

Where $\eta = 0.001$ (learning rate), $\lambda = 10^{-4}$ (weight decay), $\beta_1 = 0.9$, $\beta_2 = 0.999$, $\epsilon = 10^{-8}$.

---

### 1.12 XGBoost Objective Function & Tree Regularization

The centralized **XGBoost** model optimizes the objective function at tree step $t$:

$$\mathcal{L}^{(t)} = \sum_{m=1}^{N} l\left(y_m, \hat{y}_m^{(t-1)} + f_t(x_m)\right) + \Omega(f_t)$$

Where the regularization term $\Omega(f_t)$ controls tree complexity:

$$\Omega(f_t) = \gamma T + \frac{1}{2} \lambda \sum_{j=1}^{T} w_j^2$$

Where $T$ is the number of terminal leaves and $w_j$ are leaf weights.

---

## 2. Core Algorithms Used

```mermaid
flowchart TD
    A[Data Ingestion & Preprocessing] --> B[Non-IID Bank Sharding]
    B --> C[SMOTE Class Balancing per Bank]
    C --> D[Local PyTorch MLP Training]
    D --> E[Trust Score Calculation: Acc, Cons, Rel]
    E --> F{Trust < 0.3?}
    F -- Yes --> G[Quarantine Client: Weight = 0.0]
    F -- No --> H[Normalized Trust-FL Parameter Aggregation]
    G --> I[Global Model Weight Update]
    H --> I
    I --> J{Final Round Reached?}
    J -- No --> D
    J -- Yes --> K[Global Evaluation & Metrics Dashboard]
```

### 2.1 Trust-FL Server Aggregation Loop
1. **Initialize Global Parameters:** Broadcast initial weights $W_{\text{global}}^{(0)}$ to all active bank clients.
2. **Local Client Computation:** Each bank client trains locally on its SMOTE-balanced dataset for 1 epoch using Adam optimizer.
3. **Local Metric Evaluation:** Client computes local validation accuracy $A_i^{(t)}$ and sends updated parameters $W_{\text{client}, i}^{(t)}$ to server.
4. **Trust Score Calculation:**
   * Compute parameter update vector $u_i^{(t)} = W_{\text{client}, i}^{(t)} - W_{\text{global}}^{(t-1)}$.
   * Compute consistency score $C_i^{(t)}$ using cosine similarity with $u_i^{(t-1)}$.
   * Fetch participation status $S_i^{(t)}$ and compute reliability $R_i^{(t)}$.
   * Compute combined trust score $T_i^{(t)} = 0.4 A_i^{(t)} + 0.3 C_i^{(t)} + 0.3 R_i^{(t)}$.
5. **Quarantine Check:** If $T_i^{(t)} < 0.3$, set effective trust $\tilde{T}_i^{(t)} = 0.0$ and log quarantine warning.
6. **Trust-Weighted Aggregation:** Compute normalized weights $\alpha_i^{(t)} = \frac{\tilde{T}_i^{(t)}}{\sum_j \tilde{T}_j^{(t)}}$ and update global weights $W_{\text{global}}^{(t)} = \sum_{i} \alpha_i^{(t)} W_{\text{client}, i}^{(t)}$.
7. **Repeat:** Continue for $N$ communication rounds.

---

## 3. Technology Stack & Frameworks

| Layer | Framework / Library | Version | Purpose |
|:---|:---|:---|:---|
| **Federated Learning** | `Flower (flwr)` | `1.5.0` | Client-server communication, gRPC transport, custom strategy (`TrustWeightedFedAvg`) |
| **Deep Learning** | `PyTorch (torch)` | `2.0+` | Neural network construction (`FraudMLP`), loss functions (`BCELoss`), optimization (`Adam`) |
| **Machine Learning Baselines** | `scikit-learn` | `1.2+` | Metrics evaluation (`accuracy`, `f1`, `auc_roc`), `StandardScaler`, `LabelEncoder`, `GridSearchCV` |
| **Gradient Boosting** | `XGBoost` | `1.7+` | Centralized gradient boosted tree baseline classifier |
| **Imbalanced Learning** | `imbalanced-learn` | `0.10+` | Per-bank SMOTE oversampling (`SMOTE`) |
| **Data Manipulation** | `pandas`, `numpy` | `1.5+`, `1.24+` | Tabular data processing, numerical vector math, matrix operations |
| **Backend Web Server** | `FastAPI` | `0.100+` | RESTful API backend, WebSocket live updates, static plot serving |
| **ASGI Web Server** | `Uvicorn` | `0.22+` | High-performance asynchronous web server interface |
| **Database & ORM** | `SQLAlchemy`, `SQLite` | `2.0+` | Persistent state storage (`Bank`, `TrustScoreHistory`, `TrainingLog`, `RoundMetric`) |
| **Frontend Framework** | `React` | `18.2` | Single-page interactive user interface, component architecture |
| **Frontend Build Tool** | `Vite` | `4.4` | Lightning-fast frontend development server and bundler |
| **Styling System** | `Tailwind CSS` | `3.3` | Utility-first responsive dark-mode styling framework |
| **Charting & Visualization** | `Recharts`, `Chart.js` | `2.7+`, `4.3+` | Live interactive trust progression charts, metric comparison graphs |
| **UI Component Icons** | `Lucide React` | `0.260+` | Modern vector icon set |
| **HTTP Client** | `Axios` | `1.4+` | Asynchronous REST API request client for frontend-backend integration |

---

## 4. Hyperparameter Summary Table

| Parameter Name | Symbol / Notation | Value | Scope |
|:---|:---|:---|:---|
| **Accuracy Weight** | $w_{\text{acc}}$ | `0.4` | Trust Score calculation |
| **Consistency Weight** | $w_{\text{cons}}$ | `0.3` | Trust Score calculation |
| **Reliability Weight** | $w_{\text{rel}}$ | `0.3` | Trust Score calculation |
| **Reliability EMA Decay** | $\alpha_{\text{rel}}$ | `0.9` | Historical reliability weighting |
| **Quarantine Threshold** | $\tau$ | `0.3` | Zero-weight isolation trigger |
| **Default FL Communication Rounds** | $R$ | `10` | Federated training loop |
| **Number of Bank Clients** | $K$ | `5` | Federated network shards |
| **Local Training Epochs** | $E$ | `1` | Per-round local SGD training |
| **Local Learning Rate** | $\eta$ | `0.001` / `0.002` | Adam optimizer parameter |
| **Weight Decay ($L_2$)** | $\lambda_{\text{wd}}$ | `0.0001` | Local model regularization |
| **SMOTE $k$-Nearest Neighbors** | $k$ | $\min(5, N_{\text{fraud}}-1)$ | Synthetic oversampling |
| **Train / Test Split Ratio** | — | `80% / 20%` | Stratified data split |
