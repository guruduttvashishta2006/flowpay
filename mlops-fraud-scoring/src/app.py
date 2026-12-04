import json
import time
from pathlib import Path
from typing import Any, Dict, Tuple

import joblib
import pandas as pd
from flask import Flask, jsonify, render_template, request

from src.train import PAYMENT_METHODS, train_and_evaluate

BASE_DIR = Path(__file__).resolve().parent.parent
ARTIFACTS_DIR = BASE_DIR / "artifacts"
MODEL_PATH = ARTIFACTS_DIR / "fraud_model.joblib"
METRICS_PATH = ARTIFACTS_DIR / "metrics.json"

app = Flask(__name__, template_folder="templates")

_STATE: Dict[str, Any] = {
    "model": None,
    "metrics": {},
    "telemetry": {
        "total_predictions": 0,
        "low_risk_approved": 0,
        "medium_risk_review": 0,
        "high_risk_blocked": 0,
        "total_latency_ms": 0.0,
    },
}


def load_artifacts() -> bool:
    if MODEL_PATH.exists() and METRICS_PATH.exists():
        _STATE["model"] = joblib.load(MODEL_PATH)
        _STATE["metrics"] = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
        return True
    return False


def parse_and_validate(payload: Any) -> Tuple[pd.DataFrame | None, str | None]:
    if not isinstance(payload, dict):
        return None, "Request body must be a JSON object."

    try:
        amount = float(payload.get("amount", ""))
        hour_of_day = int(payload.get("hour_of_day", 12))
        velocity_24h = int(payload.get("velocity_24h", 1))
        is_international = int(bool(payload.get("is_international", False)))
        is_new_recipient = int(bool(payload.get("is_new_recipient", False)))
    except (TypeError, ValueError):
        return None, "Numeric fields (amount, hour_of_day, velocity_24h) must be valid numbers."

    if amount <= 0:
        return None, "amount must be greater than 0."
    if not (0 <= hour_of_day <= 23):
        return None, "hour_of_day must be between 0 and 23."
    if velocity_24h < 1:
        return None, "velocity_24h must be >= 1."

    payment_method = str(payload.get("payment_method", "CREDIT_CARD")).strip().upper()
    if payment_method not in PAYMENT_METHODS:
        return None, f"payment_method must be one of {PAYMENT_METHODS}."

    df = pd.DataFrame(
        [
            {
                "amount": amount,
                "hour_of_day": hour_of_day,
                "is_international": is_international,
                "velocity_24h": velocity_24h,
                "is_new_recipient": is_new_recipient,
                "payment_method": payment_method,
            }
        ]
    )
    return df, None


load_artifacts()


@app.route("/", methods=["GET"])
def home():
    if _STATE["model"] is None:
        load_artifacts()
    t = _STATE["telemetry"]
    avg_lat = round(t["total_latency_ms"] / t["total_predictions"], 2) if t["total_predictions"] else 0.0
    return render_template(
        "index.html",
        metrics=_STATE["metrics"],
        telemetry={**t, "avg_latency_ms": avg_lat},
        methods=PAYMENT_METHODS,
        model_loaded=_STATE["model"] is not None,
    )


@app.route("/health", methods=["GET"])
def health():
    if _STATE["model"] is None and not load_artifacts():
        return jsonify({"status": "DOWN", "error": "Model artifact not loaded"}), 503
    return jsonify(
        {
            "status": "UP",
            "service": "mlops-fraud-scoring",
            "model_version": _STATE["metrics"].get("model_version"),
        }
    ), 200


@app.route("/metrics", methods=["GET"])
def metrics():
    if _STATE["model"] is None:
        load_artifacts()
    t = _STATE["telemetry"]
    avg_lat = round(t["total_latency_ms"] / t["total_predictions"], 2) if t["total_predictions"] else 0.0
    return jsonify(
        {
            "model_metadata": _STATE["metrics"],
            "inference_telemetry": {**t, "avg_latency_ms": avg_lat},
        }
    ), 200


@app.route("/predict", methods=["POST"])
def predict():
    if _STATE["model"] is None and not load_artifacts():
        return jsonify({"error": "Model artifact unavailable. Run training pipeline first."}), 503

    payload = request.get_json(silent=True)
    features_df, err = parse_and_validate(payload)
    if err:
        return jsonify({"error": err}), 400

    start = time.perf_counter()
    prob = float(_STATE["model"].predict_proba(features_df)[0][1])
    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)

    if prob >= 0.65:
        risk_level = "HIGH"
        action = "BLOCK"
        _STATE["telemetry"]["high_risk_blocked"] += 1
    elif prob >= 0.30:
        risk_level = "MEDIUM"
        action = "REVIEW"
        _STATE["telemetry"]["medium_risk_review"] += 1
    else:
        risk_level = "LOW"
        action = "APPROVE"
        _STATE["telemetry"]["low_risk_approved"] += 1

    _STATE["telemetry"]["total_predictions"] += 1
    _STATE["telemetry"]["total_latency_ms"] += latency_ms

    return jsonify(
        {
            "fraud_probability": round(prob, 4),
            "risk_score_pct": round(prob * 100.0, 1),
            "risk_level": risk_level,
            "recommended_action": action,
            "model_version": _STATE["metrics"].get("model_version"),
            "latency_ms": latency_ms,
        }
    ), 200


@app.route("/retrain", methods=["POST"])
def retrain():
    try:
        new_metrics = train_and_evaluate(min_roc_auc=0.85)
        load_artifacts()
        return jsonify({"status": "RETRAINED", "metrics": new_metrics}), 200
    except Exception as exc:
        return jsonify({"status": "FAILED", "error": str(exc)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=False)
