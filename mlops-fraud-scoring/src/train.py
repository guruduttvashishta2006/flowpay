import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
ARTIFACTS_DIR = BASE_DIR / "artifacts"

NUMERIC_FEATURES = ["amount", "hour_of_day", "is_international", "velocity_24h", "is_new_recipient"]
CATEGORICAL_FEATURES = ["payment_method"]
PAYMENT_METHODS = ["CREDIT_CARD", "DEBIT_CARD", "UPI", "NET_BANKING", "WALLET"]


def generate_transaction_dataset(n_samples: int = 2500, seed: int = 42) -> pd.DataFrame:
    """Generate a reproducible payment transaction dataset for fraud risk modeling."""
    rng = np.random.default_rng(seed)

    amounts = np.round(rng.lognormal(mean=6.0, sigma=1.4, size=n_samples), 2)
    amounts = np.clip(amounts, 5.0, 60000.0)
    hours = rng.integers(0, 24, size=n_samples)
    methods = rng.choice(PAYMENT_METHODS, size=n_samples, p=[0.35, 0.20, 0.25, 0.12, 0.08])
    is_intl = rng.binomial(1, 0.22, size=n_samples)
    velocity = rng.poisson(lam=2.4, size=n_samples) + 1
    is_new_recipient = rng.binomial(1, 0.32, size=n_samples)

    # Underlying risk log-odds with clear, learnable fraud signals
    night_flag = ((hours <= 5) | (hours >= 23)).astype(float)
    amt_signal = np.log1p(amounts) / 3.0
    high_amt = (amounts > 2500).astype(float)
    high_vel = (velocity >= 4).astype(float)
    method_risk = np.where(np.isin(methods, ["CREDIT_CARD", "WALLET"]), 0.8, 0.0)

    logits = (
        -6.2
        + 0.75 * amt_signal
        + 1.65 * high_amt
        + 2.10 * is_intl
        + 1.85 * high_vel
        + 1.60 * is_new_recipient
        + 1.45 * night_flag
        + method_risk
        + rng.normal(0, 0.35, size=n_samples)
    )
    probs = 1.0 / (1.0 + np.exp(-logits))
    is_fraud = (rng.uniform(0, 1, size=n_samples) < probs).astype(int)

    return pd.DataFrame(
        {
            "amount": amounts,
            "hour_of_day": hours,
            "payment_method": methods,
            "is_international": is_intl,
            "velocity_24h": velocity,
            "is_new_recipient": is_new_recipient,
            "is_fraud": is_fraud,
        }
    )


def train_and_evaluate(min_roc_auc: float = 0.85, seed: int = 42) -> dict:
    """Train scikit-learn pipeline, enforce ROC-AUC quality gate, and persist artifacts."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    dataset_path = DATA_DIR / "transactions.csv"
    df = generate_transaction_dataset(n_samples=2500, seed=seed)
    df.to_csv(dataset_path, index=False)

    X = df[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
    y = df["is_fraud"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=seed, stratify=y
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), NUMERIC_FEATURES),
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        ]
    )

    pipeline = Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            (
                "classifier",
                GradientBoostingClassifier(
                    n_estimators=120,
                    learning_rate=0.08,
                    max_depth=3,
                    random_state=seed,
                ),
            ),
        ]
    )

    pipeline.fit(X_train, y_train)
    y_pred = pipeline.predict(X_test)
    y_prob = pipeline.predict_proba(X_test)[:, 1]

    roc_auc = float(roc_auc_score(y_test, y_prob))
    accuracy = float(accuracy_score(y_test, y_pred))
    precision = float(precision_score(y_test, y_pred, zero_division=0))
    recall = float(recall_score(y_test, y_pred, zero_division=0))
    f1 = float(f1_score(y_test, y_pred, zero_division=0))

    gate_passed = roc_auc >= min_roc_auc
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    model_version = f"fraud-gb-{timestamp}"

    metrics = {
        "model_version": model_version,
        "trained_at_utc": timestamp,
        "dataset_rows": int(len(df)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "fraud_rate_pct": round(float(y.mean() * 100.0), 2),
        "metrics": {
            "roc_auc": round(roc_auc, 4),
            "accuracy": round(accuracy, 4),
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1_score": round(f1, 4),
        },
        "quality_gate": {
            "metric": "roc_auc",
            "threshold": min_roc_auc,
            "passed": gate_passed,
        },
        "features": NUMERIC_FEATURES + CATEGORICAL_FEATURES,
    }

    if not gate_passed:
        raise RuntimeError(
            f"MLOps Quality Gate FAILED: ROC-AUC {roc_auc:.4f} is below threshold {min_roc_auc:.4f}"
        )

    model_path = ARTIFACTS_DIR / "fraud_model.joblib"
    metrics_path = ARTIFACTS_DIR / "metrics.json"
    joblib.dump(pipeline, model_path)
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    return metrics


def main() -> int:
    parser = argparse.ArgumentParser(description="Train FlowPay Fraud Scoring Model with Quality Gate")
    parser.add_argument("--min-roc-auc", type=float, default=0.85, help="Minimum ROC-AUC required to pass gate")
    args = parser.parse_args()

    try:
        result = train_and_evaluate(min_roc_auc=args.min_roc_auc)
        print(json.dumps(result, indent=2))
        print(f"[PASS] Model {result['model_version']} passed ROC-AUC gate ({result['metrics']['roc_auc']} >= {args.min_roc_auc})")
        return 0
    except Exception as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
