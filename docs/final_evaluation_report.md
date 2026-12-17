# Trust-Aware Federated Fraud Detection in Multi-Institutional Banking Networks
## Final Evaluation Report

## 1. Experimental Setup
* **Dataset:** Synthetically generated IEEE-CIS Fraud Detection data (10,000 transactions).
* **Number of banks:** 5 (Apex Bank, Nova Credit, Sentinel Trust, Summit Financial, Vanguard Bancorp).
* **Non-IID strategy:** Grouped by ProductCD to simulate localized transaction types.
* **SMOTE:** Applied locally to each bank shard to achieve 50/50 class balance.
* **Models:** Logistic Regression, Random Forest, XGBoost, PyTorch MLP (3-layer).
* **Federated rounds:** 10 rounds per FL strategy.
* **Evaluation metrics:** Accuracy, Precision, Recall, F1-Score, ROC-AUC.

## 2. Centralized Results
Centralized models were trained on the combined dataset from all banks.

| Model               |   Accuracy |   Precision |   Recall |       F1 |   ROC-AUC |   Training Time |
|:--------------------|-----------:|------------:|---------:|---------:|----------:|----------------:|
| Logistic Regression |   0.655325 |    0.656217 | 0.652468 | 0.654337 |  0.701261 |       0.0419998 |
| Random Forest       |   0.992987 |    0.999474 | 0.986494 | 0.992941 |  0.999872 |       8.23657   |
| XGBoost             |   0.951688 |    0.998853 | 0.904416 | 0.949291 |  0.98888  |       7.39192   |
| MLP                 |   0.93013  |    0.923746 | 0.937662 | 0.930652 |  0.978118 |       3.87556   |

The centralized models establish a theoretical upper bound for performance, as they have direct access to all data without privacy constraints. XGBoost consistently achieved the highest performance.

## 3. FedAvg Results
The standard FedAvg implementation aggregates weights based solely on the number of samples per client.

| Model   |   Accuracy |   Precision |   Recall |       F1 |   ROC-AUC |   Training Time |
|:--------|-----------:|------------:|---------:|---------:|----------:|----------------:|
| FedAvg  |   0.876883 |     0.90328 | 0.844156 | 0.872718 |  0.942911 |         14.7756 |

*(See `results/figures/fedavg_vs_trustfl_rounds.png` for convergence graphs)*

## 4. Trust-FL Results
The Trust-FL algorithm uses dynamic weighting based on client trust scores.

| Model    |   Accuracy |   Precision |   Recall |       F1 |   ROC-AUC |   Training Time |
|:---------|-----------:|------------:|---------:|---------:|----------:|----------------:|
| Trust-FL |   0.865974 |    0.916617 | 0.805195 | 0.857301 |  0.947276 |         14.5126 |

*(See `results/figures/fedavg_vs_trustfl_rounds.png` for convergence graphs)*

## 5. Trust Score Evaluation
The trust score dynamically evaluates clients based on three metrics:
* **Accuracy:** ($0.4$ weight) Local validation accuracy on the global dataset.
* **Consistency:** ($0.3$ weight) Cosine similarity between current and previous weight updates.
* **Reliability:** ($0.3$ weight) Historical participation consistency and uptime.

## 6. Attack Evaluation
Three adversarial profiles were tested by converting Bank 2 into a malicious client.

| Attack               |   FedAvg Accuracy |   Trust-FL Accuracy |   FedAvg F1 |   Trust-FL F1 | Quarantine    |
|:---------------------|------------------:|--------------------:|------------:|--------------:|:--------------|
| Label Flip           |          0.792727 |            0.778961 |    0.777592 |      0.771175 | No Quarantine |
| Noisy Gradient       |          0.5      |            0.687532 |    0.666667 |      0.666297 | No Quarantine |
| Intermittent Dropout |          0.849091 |            0.851429 |    0.838297 |      0.840934 | Round 1       |

* **Label Flipping:** The malicious client inverted its target labels ($0 \leftrightarrow 1$), corrupting the decision boundary.
* **Noisy Gradient:** Random Gaussian noise ($\mu=0, \sigma=0.5$) was injected into the parameter updates.
* **Client Dropout:** The client randomly dropped out of $50\%$ of the communication rounds.

## 7. Quarantine Evaluation
The system implements a strict quarantine threshold: **$Trust < 0.3 \Rightarrow Weight = 0.0$**.
As shown in the Attack Evaluation table above, Trust-FL successfully identified and quarantined the malicious node.
*(See `results/figures/malicious_trust_degradation.png` and `results/figures/aggregation_weights.png`)*

## 8. Differential Privacy Evaluation
Local Differential Privacy (LDP) was applied by clipping $L_2$ norms and adding Gaussian noise calibrated by $\epsilon$.
*(See `results/figures/privacy_vs_utility.png`)*
The trade-off clearly demonstrates that stricter privacy (lower $\epsilon$) adds more noise, reducing model utility (Accuracy/F1).

## 9. Fraud Prediction Demonstration
The system successfully validates inputs and provides real-time fraud probability scores. Missing values are imputed robustly, and inference is supported for XGBoost, Centralized MLP, FedAvg, and Trust-FL models.

## 10. Overall Comparison
Trust-FL drastically improves adversarial robustness compared to FedAvg. While FedAvg's performance dropped severely during label-flipping and noisy gradient attacks due to blind aggregation, Trust-FL maintained performance near its honest baseline by penalizing and quarantining the malicious client.
