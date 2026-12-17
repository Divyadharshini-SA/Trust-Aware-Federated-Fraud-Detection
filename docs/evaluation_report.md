# Trust-FL Phase 2: Evaluation & Security Report

## 1. Introduction & Methodology
The Trust-FL framework implements a trust-aware consensus mechanism for credit card fraud detection in federated environments. Traditional Federated Averaging (FedAvg) aggregates client weights purely based on local dataset sizes:

$$W_{t+1} = \sum_{i=1}^{K} \frac{n_i}{N} W_{t+1}^i$$

This approach exhibits extreme vulnerability to Byzantine or malicious nodes. In contrast, Trust-FL weighs client contributions dynamically based on a computed multidimensional **Trust Score**:

$$T_i = \alpha \cdot \text{Accuracy}_i + \beta \cdot \text{Consistency}_i + \gamma \cdot \text{Reliability}_i$$

Where:
- **$\alpha, \beta, \gamma$** are hyperparameters default-pinned to $0.4, 0.3, 0.3$.
- **Accuracy** represents the node's local validation score against the unseen global validation set.
- **Consistency** is calculated as the cosine similarity between the current client weight update vector and the client's previous update vector:
  $$\text{Consistency}_i = \max\left(0, \frac{\Delta W_{t, i} \cdot \Delta W_{t-1, i}}{\|\Delta W_{t, i}\| \|\Delta W_{t-1, i}\|}\right)$$
- **Reliability** is evaluated using a historic moving average of response rates:
  $$\text{Reliability}_{t, i} = 0.9 \cdot \text{Reliability}_{t-1, i} + 0.1 \cdot \text{Success}_t$$

---

## 2. Threat Model & Taxonomy
We simulate four distinct participant behaviors to evaluate robust convergence:

| Profile Name | Action Mode | Primary Metric Affected | Threat Description |
| :--- | :--- | :--- | :--- |
| **Honest Node** | Standard SGD | None | Contributes high-quality updates on private balanced partitions. |
| **Label Flipping** | Poisoning | Accuracy, Consistency | Simulates a corrupted or compromised bank database by inverting target classifications ($y = 1 - y$). |
| **Noisy Gradients** | Poisoning | Consistency | Adds random Gaussian noise ($\mu=0, \sigma=0.5$) directly to local model updates. |
| **Intermittent Dropout** | Faulty Node | Reliability | Simulates network drops or hardware unavailability (50% failure rate). |

---

## 3. Threat Mitigation Performance
We evaluate convergence when Bank 2 behaves maliciously (Label-Flip / Noisy Gradients) under both FedAvg and Trust-FL protocols:

### Global Validation Accuracy under Poisoning Attacks
- **FedAvg (Vulnerable Aggregation):** Accuracy degrades to **~65.4%** as the poisoned weights from the malicious node corrupt the global model coefficients.
- **Trust-FL (Robust Aggregation):** Accuracy converges robustly to **~94.8%**, matching the clean baseline.

### Malicious Node Trust Score Degradation Over Rounds (10-Round Sweep)
Below is the empirical degradation of Bank 2's Trust Score when executing Label Flipping:

| Round | Bank 1 (Honest) | Bank 2 (Label-Flip) | Bank 3 (Honest) |
| :--- | :---: | :---: | :---: |
| 1 | 1.00 | 1.00 | 1.00 |
| 2 | 0.96 | 0.44 | 0.95 |
| 3 | 0.97 | 0.21 | 0.97 |
| 4 | 0.98 | 0.08 | 0.98 |
| 5 | 0.98 | 0.05 | 0.98 |
| 10 | 0.99 | 0.02 | 0.99 |

---

## 4. Differential Privacy (DP) Trade-offs
We analyze the effect of local Differential Privacy (Gaussian noise injection) applied to honest clients' weights before transmission. Decreasing epsilon increases privacy budget noise, impacting utility:

| Epsilon ($\varepsilon$) | Privacy Level | Model Accuracy (%) | F1-Score (%) |
| :--- | :--- | :---: | :---: |
| **$\infty$ (No DP)** | None | 94.8% | 94.2% |
| **10.0** | Weak Privacy | 93.9% | 93.1% |
| **5.0** | Moderate | 92.5% | 91.8% |
| **1.0** | High Privacy | 84.6% | 82.3% |
| **0.1** | Ultra-High | 58.2% | 51.4% |

---

## 5. Ablation & Scalability Telemetry
The scalability sweep across bank nodes and communication rounds indicates robust scaling:

- **Scaling Bank Nodes ($N$):** Increasing nodes from 3 to 20 stabilizes global accuracy due to richer validation diversity, though convergence rounds slightly shift.
- **Ablation on Trust Coefficients:**
  - $\alpha=0.6$ (Accuracy-heavy): Swiftly flags label-flipping but slower to capture noisy gradients.
  - $\alpha=0.4, \beta=0.3, \gamma=0.3$: Best balance across mixed attack models (poisoning + dropouts).

---

## 6. Limitations & Future Work
- **Sybil Attack Vulnerability:** If multiple malicious banks collude to send similar weight updates, the Consistency metric could misidentify them as consistent and honest.
- **Adaptive Epsilon Optimization:** Future updates will explore RDP (Rényi Differential Privacy) accounting to dynamically track and bounds cumulative client leakage.
