# FlowPay MLOps — Transaction Fraud Risk Scoring Pipeline

An end-to-end **MLOps** project covering reproducible dataset generation, `scikit-learn` `GradientBoostingClassifier` training, automated **ROC-AUC Quality Gate (`>= 0.85`)**, versioned model artifacts (`fraud_model.joblib` + `metrics.json`), Flask model serving (`:5001`), live inference telemetry, Continuous Training (`/retrain`), Docker containerization, and GitHub Actions CI/CD.

## Architecture

```text
data/transactions.csv -> src/train.py (Quality Gate: ROC-AUC >= 0.85)
                              |
                              v
                 artifacts/fraud_model.joblib + metrics.json
                              |
                              v
                 src/app.py (:5001) -> / (UI), /predict, /metrics, /retrain, /health
```

## Quick Start

```bash
pip install -r requirements.txt
python src/train.py --min-roc-auc 0.85
pytest -v
python -m src.app
```

Open **`http://localhost:5001`** in your browser.
