import pytest

from src.app import app
from src.train import train_and_evaluate


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def test_training_passes_quality_gate():
    metrics = train_and_evaluate(min_roc_auc=0.85)
    assert metrics["quality_gate"]["passed"] is True
    assert metrics["metrics"]["roc_auc"] >= 0.85


def test_training_fails_when_gate_unachievable():
    with pytest.raises(RuntimeError, match="Quality Gate FAILED"):
        train_and_evaluate(min_roc_auc=0.9999)


def test_health_and_metrics_endpoints(client):
    h_res = client.get("/health")
    assert h_res.status_code == 200
    assert h_res.get_json()["status"] == "UP"

    m_res = client.get("/metrics")
    assert m_res.status_code == 200
    assert "model_metadata" in m_res.get_json()


def test_predict_low_vs_high_risk_scoring(client):
    low_res = client.post(
        "/predict",
        json={
            "amount": 45.0,
            "hour_of_day": 14,
            "payment_method": "UPI",
            "is_international": False,
            "velocity_24h": 1,
            "is_new_recipient": False,
        },
    )
    assert low_res.status_code == 200
    low_data = low_res.get_json()
    assert low_data["risk_level"] == "LOW"
    assert low_data["recommended_action"] == "APPROVE"

    high_res = client.post(
        "/predict",
        json={
            "amount": 25000.0,
            "hour_of_day": 2,
            "payment_method": "CREDIT_CARD",
            "is_international": True,
            "velocity_24h": 8,
            "is_new_recipient": True,
        },
    )
    assert high_res.status_code == 200
    high_data = high_res.get_json()
    assert high_data["fraud_probability"] > low_data["fraud_probability"]
    assert high_data["risk_level"] in ("MEDIUM", "HIGH")


def test_predict_invalid_input_returns_400(client):
    res = client.post("/predict", json={"amount": -10, "payment_method": "INVALID"})
    assert res.status_code == 400
    assert "error" in res.get_json()
