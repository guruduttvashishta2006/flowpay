from unittest.mock import MagicMock, patch
import pytest
import requests

from app import app, call_payment_api


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def _mock_response(status_code=200, json_data=None):
    resp = MagicMock()
    resp.status_code = status_code
    resp.ok = 200 <= status_code < 300
    resp.content = b"{}" if json_data is not None else b""
    resp.json.return_value = json_data
    return resp


def test_gui_health_endpoint(client):
    res = client.get("/gui-health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["service"] == "python-gui"
    assert data["app"] == "FlowPay"


@patch("app.requests.request")
def test_dashboard_handles_backend_offline_gracefully(mock_req, client):
    mock_req.side_effect = requests.exceptions.ConnectionError("Connection refused")
    res = client.get("/")
    assert res.status_code == 200
    assert b"Payment API Unreachable" in res.data
    assert b"Unable to reach Payment Service" in res.data


@patch("app.requests.request")
def test_process_payment_success_and_redirect(mock_req, client):
    mock_req.return_value = _mock_response(
        201,
        {
            "transactionId": "TXN-99991111",
            "status": "SUCCESS",
            "authorizationCode": "AUTH-555123",
            "amount": 199.99,
        },
    )
    res = client.post(
        "/pay",
        data={
            "amount": "199.99",
            "currency": "USD",
            "paymentMethod": "CREDIT_CARD",
            "customerEmail": "buyer@example.com",
            "recipientName": "Cloud Vendor",
        },
        follow_redirects=False,
    )
    assert res.status_code == 302
    with client.session_transaction() as sess:
        assert sess["last_api_trace"]["status_code"] == 201


@patch("app.requests.request")
def test_process_payment_declined_402_handled_gracefully(mock_req, client):
    mock_req.return_value = _mock_response(
        402,
        {
            "transactionId": "TXN-88880000",
            "status": "FAILED",
            "failureReason": "Card issuer declined transaction: Insufficient Funds",
        },
    )
    data, err, code, _ = call_payment_api("POST", "/api/payments/process", payload={"amount": 100})
    assert code == 402
    assert "Insufficient Funds" in err
    assert data["transactionId"] == "TXN-88880000"


def test_invalid_numeric_amount_handled_without_api_call(client):
    res = client.post(
        "/pay",
        data={"amount": "not-a-number", "customerEmail": "a@b.com", "recipientName": "X"},
        follow_redirects=False,
    )
    assert res.status_code == 302


@patch("app.requests.request")
def test_fraud_risk_proxy_handles_offline_gracefully(mock_req, client):
    mock_req.side_effect = requests.exceptions.ConnectionError("Connection refused")
    res = client.get("/fraud-risk/")
    assert res.status_code == 503
    assert "MLOps Fraud Scoring service unreachable" in res.get_json()["error"]
